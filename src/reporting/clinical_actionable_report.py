"""Clinically actionable 5-section gait report with deterministic math and optional local Ollama polish."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

from src.assessment.assessment_schema import GaitAssessment
from src.reporting.report_schema import GaitReport, ReportType

logger = logging.getLogger(__name__)


def _symmetry_index(left: Optional[float], right: Optional[float]) -> Optional[float]:
    """Compute Robinson Symmetry Index (%) = |L - R| / (0.5 * (L + R)) * 100."""
    if left is None or right is None:
        return None
    denom = 0.5 * (abs(left) + abs(right))
    if denom <= 1e-6:
        return 0.0
    return round(abs(left - right) / denom * 100.0, 1)


def _mobility_tier(speed_ms: Optional[float]) -> str:
    if speed_ms is None:
        return "Undetermined (gait speed unavailable)"
    if speed_ms < 0.4:
        return f"Household ambulator ({speed_ms:.2f} m/s < 0.40 m/s)"
    if speed_ms < 0.8:
        return f"Limited community ambulator ({speed_ms:.2f} m/s; 0.40–0.80 m/s, elevated fall-risk zone)"
    if speed_ms < 1.2:
        return f"Community ambulator ({speed_ms:.2f} m/s; 0.80–1.20 m/s)"
    return f"Full community ambulator ({speed_ms:.2f} m/s >= 1.20 m/s)"


def _polish_with_ollama(
    deterministic_md: str,
    structured_data: Dict[str, Any],
    model: Optional[str] = None,
    base_url: Optional[str] = None,
) -> tuple[str, str]:
    """Optionally polish narrative via local Ollama; fall back deterministically if offline."""
    ollama_url = (base_url or os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
    ollama_model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

    prompt = (
        "You are a clinical gait biomechanics assistant. Rewrite the draft report below to be "
        "concise, objective, and scannable for a physical therapist.\n"
        "STRICT RULES:\n"
        "1. Keep the exact 5 markdown section headings.\n"
        "2. Do NOT alter, round differently, or invent ANY numbers, units, or patient facts.\n"
        "3. Explicitly preserve every missing-metric statement.\n"
        "4. Return only markdown.\n\n"
        f"COMPUTED_DATA_JSON:\n{json.dumps(structured_data, indent=2)}\n\n"
        f"DRAFT_REPORT:\n{deterministic_md}"
    )

    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                f"{ollama_url}/api/generate",
                json={"model": ollama_model, "prompt": prompt, "stream": False},
            )
            resp.raise_for_status()
            payload = resp.json()
            text = (payload.get("response") or "").strip()
            if text and "## Executive Clinical Snapshot" in text:
                return text, f"applied ({ollama_model})"
            return deterministic_md, "fallback_invalid_format"
    except Exception as exc:
        logger.info("Ollama unavailable or failed (%s); using deterministic report.", exc)
        return deterministic_md, "fallback_deterministic"


def generate_clinical_actionable_report(
    assessment: GaitAssessment,
    *,
    diagnosis: Optional[str] = None,
    assistive_device: Optional[str] = None,
    height_m: Optional[float] = None,
    leg_length_m: Optional[float] = None,
    clinical_concern: Optional[str] = None,
    walking_speed_ms: Optional[float] = None,
    gait_cycle_summary: Optional[Dict[str, Any]] = None,
    longitudinal: Optional[Dict[str, Any]] = None,
    use_llm: Optional[bool] = None,
    ollama_model: Optional[str] = None,
    ollama_url: Optional[str] = None,
) -> GaitReport:
    """Build the 5-section clinically actionable report from video-derived metrics."""
    feats: Dict[str, Any] = {
        fi.feature_name: fi.value
        for fi in (assessment.feature_interpretations or [])
        if fi.value is not None
    }
    if height_m is None:
        height_m = assessment.context.height_m
    if walking_speed_ms is None:
        walking_speed_ms = assessment.context.walking_speed_ms

    # Resolve primary gait speed (prefer measured session speed, else video-estimated)
    est_speed = feats.get("estimated_gait_speed_ms")
    speed_ms = walking_speed_ms if walking_speed_ms is not None else est_speed
    speed_source = (
        "session_walking_speed_ms"
        if walking_speed_ms is not None
        else ("height_scaled_video_estimate" if est_speed is not None else "missing")
    )

    # Extract bilateral metrics
    l_step = feats.get("left_step_length_m")
    r_step = feats.get("right_step_length_m")
    l_knee = feats.get("left_knee_flexion_extension_rom")
    r_knee = feats.get("right_knee_flexion_extension_rom")
    l_ank = feats.get("left_ankle_dorsiflexion_rom")
    r_ank = feats.get("right_ankle_dorsiflexion_rom")
    l_clear = feats.get("left_toe_clearance_proxy_norm")
    r_clear = feats.get("right_toe_clearance_proxy_norm")

    trunk_lean_deg = feats.get("trunk_lateral_lean_deg")
    pelvic_obliq_deg = feats.get("pelvic_obliquity_deg")
    cadence = feats.get("cadence_steps_per_min") or feats.get("cadence")

    # Gait cycle bilateral stance/swing
    l_stance = l_swing = r_stance = r_swing = None
    if isinstance(gait_cycle_summary, dict):
        left_gc = gait_cycle_summary.get("left") or {}
        right_gc = gait_cycle_summary.get("right") or {}
        l_stance = left_gc.get("stance_pct")
        l_swing = left_gc.get("swing_pct")
        r_stance = right_gc.get("stance_pct")
        r_swing = right_gc.get("swing_pct")

    # Symmetry indices
    si_step = _symmetry_index(l_step, r_step)
    si_knee = _symmetry_index(l_knee, r_knee)
    si_stance = _symmetry_index(l_stance, r_stance)
    si_clear = _symmetry_index(l_clear, r_clear)

    # Stance-to-swing ratios (functional baseline ~ 60/40 = 1.50)
    l_ratio = round(l_stance / l_swing, 2) if (l_stance is not None and l_swing and l_swing > 0) else None
    r_ratio = round(r_stance / r_swing, 2) if (r_stance is not None and r_swing and r_swing > 0) else None

    # Normalized step lengths
    step_norm_height = feats.get("step_length_normalized_height")
    step_norm_leg = feats.get("step_length_normalized_leg")
    if step_norm_height is None and height_m and (l_step is not None or r_step is not None):
        vals = [v for v in (l_step, r_step) if v is not None]
        step_norm_height = round(sum(vals) / len(vals) / height_m, 3)
    if step_norm_leg is None and leg_length_m and (l_step is not None or r_step is not None):
        vals = [v for v in (l_step, r_step) if v is not None]
        step_norm_leg = round(sum(vals) / len(vals) / leg_length_m, 3)

    # Identify dominant asymmetry
    si_candidates = {
        "step length": si_step,
        "knee flexion ROM": si_knee,
        "stance %": si_stance,
        "toe-clearance proxy": si_clear,
    }
    available_si = {k: v for k, v in si_candidates.items() if v is not None}
    if available_si:
        dom_metric = max(available_si, key=lambda k: available_si[k])
        dom_val = available_si[dom_metric]
        dominant_asym_text = f"{dom_metric} (SI = {dom_val}%)"
    else:
        dominant_asym_text = "Undetermined (insufficient bilateral cycle metrics)"

    # Fall-risk flags
    fall_flags: List[str] = []
    if speed_ms is not None and speed_ms < 0.8:
        fall_flags.append(f"Slow gait speed ({speed_ms:.2f} m/s < 0.80 m/s community threshold)")
    if si_step is not None and si_step > 10.0:
        fall_flags.append(f"Elevated step-length asymmetry (SI = {si_step}% > 10%)")
    if si_clear is not None and si_clear > 15.0:
        fall_flags.append(f"Asymmetric swing toe-clearance proxy (SI = {si_clear}%)")
    if trunk_lean_deg is not None and trunk_lean_deg > 6.0:
        fall_flags.append(f"Elevated lateral trunk lean ({trunk_lean_deg:.1f}°)")
    if pelvic_obliq_deg is not None and pelvic_obliq_deg > 5.0:
        fall_flags.append(f"Elevated pelvic obliquity/drop ({pelvic_obliq_deg:.1f}°)")
    if not fall_flags:
        fall_flags.append("No high-risk threshold triggered among available video metrics (interpret with missing-data caveats)")

    # Impairment vs. compensation analysis
    impairments: List[str] = []
    compensations: List[str] = []
    if l_knee is not None and r_knee is not None and min(l_knee, r_knee) < 45.0:
        affected = "left" if l_knee < r_knee else "right"
        impairments.append(
            f"Reduced {affected} sagittal knee flexion ROM ({min(l_knee, r_knee):.1f}° vs. ~55–65° functional swing norm), limiting passive foot clearance."
        )
    if l_ank is not None and r_ank is not None and min(l_ank, r_ank) < 15.0:
        affected = "left" if l_ank < r_ank else "right"
        impairments.append(
            f"Restricted {affected} ankle dorsiflexion ROM ({min(l_ank, r_ank):.1f}°), elevating swing-phase tripping risk."
        )
    if l_clear is not None and r_clear is not None and min(l_clear, r_clear) < 0.12:
        affected = "left" if l_clear < r_clear else "right"
        impairments.append(
            f"Low {affected} ankle swing-lift clearance proxy ({min(l_clear, r_clear):.3f} shank ratio)."
        )
    if not impairments:
        impairments.append(
            "No severe sagittal knee/ankle ROM deficit detected in available cycles; verify clinical concern against missing metrics."
        )

    if trunk_lean_deg is not None and trunk_lean_deg > 5.0:
        compensations.append(
            f"Lateral trunk lean ({trunk_lean_deg:.1f}°) likely acts as a protective compensation (unloading weak hip abductors or aiding swing-limb clearance). **Do not cue upright trunk correction prematurely** before strengthening hip abductors or restoring swing clearance."
        )
    if pelvic_obliq_deg is not None and pelvic_obliq_deg > 4.0:
        compensations.append(
            f"Pelvic obliquity/drop ({pelvic_obliq_deg:.1f}°) suggests hip-hiking clearance strategy or stance-side gluteus medius weakness; preserve stability before cuing pelvic leveling."
        )
    if si_stance is not None and si_stance > 8.0 and l_stance is not None and r_stance is not None:
        longer_stance = "left" if l_stance > r_stance else "right"
        compensations.append(
            f"Prolonged {longer_stance} stance ({max(l_stance, r_stance):.1f}% vs. {min(l_stance, r_stance):.1f}%) reflects protective offloading of the contralateral limb."
        )
    if not compensations:
        compensations.append(
            "Coronal compensations (trunk lean / pelvic drop) were either within normal limits or require a front/rear-view recording to evaluate."
        )

    # Fatigue / cognitive load
    fatigue_notes: List[str] = []
    if isinstance(longitudinal, dict) and longitudinal.get("trend_summary"):
        fatigue_notes.append(f"Longitudinal comparison available: {longitudinal['trend_summary']}")
    fatigue_notes.append(
        "Dual-task cognitive load and multi-minute intra-session fatigue (>10% degradation check) are **missing/not applicable** (single-task video clip without dual-task speed or timed endurance segments)."
    )

    # Actionable PT priorities (2-3)
    priorities: List[str] = []
    if (l_clear is not None and min(l_clear, r_clear or l_clear) < 0.12) or (
        l_knee is not None and min(l_knee, r_knee or l_knee) < 45.0
    ):
        priorities.append(
            "**Swing-phase clearance & knee/ankle mobility**: Target active ankle dorsiflexion and knee flexion initiation in pre-swing/initial swing to reduce tripping risk."
        )
    if (trunk_lean_deg is not None and trunk_lean_deg > 5.0) or (
        pelvic_obliq_deg is not None and pelvic_obliq_deg > 4.0
    ):
        priorities.append(
            "**Stance-limb frontal stability**: Progressive hip abductor (gluteus medius) and single-leg stance control before cueing reduction of trunk lean."
        )
    if speed_ms is not None and speed_ms < 0.8:
        priorities.append(
            "**Gait speed & step-length progression**: Task-specific stepping practice aiming to increase step length symmetry and safely progress toward >= 0.80 m/s community threshold."
        )
    if len(priorities) < 2:
        priorities.append(
            "**Bilateral symmetry & cadence pacing**: Auditory/visual cueing to normalize stance-to-swing ratio (~1.50) and bilateral step symmetry."
        )
    if not pelvic_obliq_deg or not trunk_lean_deg or speed_ms is None:
        priorities.append(
            "**Capture missing views/calibration**: Add front/rear view and ensure full-body framing with `height_m` so coronal compensations and gait speed are quantified."
        )
    priorities = priorities[:3]

    # Missing key metrics audit
    missing_metrics: List[str] = []
    if speed_ms is None:
        missing_metrics.append("gait_speed_ms (requires height_m + full-body side-view framing or session walking_speed_ms)")
    if l_step is None or r_step is None:
        missing_metrics.append("left/right step_length_m")
    if height_m is None:
        missing_metrics.append("height_m (needed for height-normalized step length)")
    if leg_length_m is None:
        missing_metrics.append("leg_length_m (needed for leg-length-normalized step length)")
    if trunk_lean_deg is None:
        missing_metrics.append("trunk_lateral_lean_deg (requires front/rear view)")
    if pelvic_obliq_deg is None:
        missing_metrics.append("pelvic_obliquity_deg (requires front/rear view)")
    missing_metrics.append("step_width_m (not yet extracted from monocular 2D video)")
    missing_metrics.append("dual_task_speed_ms & TUG_time_s (clinical tests not present in video pipeline)")

    # Build Markdown
    ctx_lines = [
        f"- **Diagnosis / Condition:** {diagnosis or 'Not specified'}",
        f"- **Assistive Device:** {assistive_device or 'Not specified'}",
        f"- **Height / Leg Length:** {f'{height_m:.2f} m' if height_m else 'Missing'} / {f'{leg_length_m:.2f} m' if leg_length_m else 'Missing'}",
        f"- **Specific Clinical Concern:** {clinical_concern or 'Not specified'}",
    ]

    indices_lines = [
        f"- **Cadence:** {f'{cadence:.1f} steps/min' if cadence is not None else 'Missing'}",
        f"- **Estimated Gait Speed:** {f'{speed_ms:.2f} m/s ({speed_source})' if speed_ms is not None else 'Missing'}",
        f"- **Step Length (L / R):** {f'{l_step:.3f} m' if l_step is not None else 'Missing'} / {f'{r_step:.3f} m' if r_step is not None else 'Missing'} | **Symmetry Index:** {f'{si_step}%' if si_step is not None else 'Missing'}",
        f"- **Normalized Step Length:** Height ratio = {step_norm_height if step_norm_height is not None else 'Missing'} (norm ~0.40–0.45) | Leg ratio = {step_norm_leg if step_norm_leg is not None else 'Missing'} (norm ~0.75–0.85)",
        f"- **Knee Flexion ROM (L / R):** {f'{l_knee:.1f}°' if l_knee is not None else 'Missing'} / {f'{r_knee:.1f}°' if r_knee is not None else 'Missing'} | **SI:** {f'{si_knee}%' if si_knee is not None else 'Missing'}",
        f"- **Stance-to-Swing Ratio (L / R):** {l_ratio if l_ratio is not None else 'Missing'} / {r_ratio if r_ratio is not None else 'Missing'} (functional baseline ~1.50 for 60:40) | **Stance SI:** {f'{si_stance}%' if si_stance is not None else 'Missing'}",
        f"- **Toe-Clearance Proxy (L / R):** {f'{l_clear:.3f}' if l_clear is not None else 'Missing'} / {f'{r_clear:.3f}' if r_clear is not None else 'Missing'} | **SI:** {f'{si_clear}%' if si_clear is not None else 'Missing'}",
        f"- **Coronal Compensations:** Lateral trunk lean = {f'{trunk_lean_deg:.1f}°' if trunk_lean_deg is not None else 'Missing'} | Pelvic obliquity = {f'{pelvic_obliq_deg:.1f}°' if pelvic_obliq_deg is not None else 'Missing'}",
    ]

    md_parts = [
        "# Clinically Actionable Gait Report",
        "",
        "## Patient & Baseline Context",
        *ctx_lines,
        "",
        "## Executive Clinical Snapshot",
        f"- **Mobility Tier:** {_mobility_tier(speed_ms)}",
        f"- **Dominant Asymmetry:** {dominant_asym_text}",
        f"- **Primary Fall-Risk Flags:** {'; '.join(fall_flags)}",
        "",
        "## Calculated Indices & Normalization",
        *indices_lines,
        "",
        "## Primary Impairment vs. Compensation Analysis",
        *[f"- **Potential Root Impairment:** {item}" for item in impairments],
        *[f"- **Likely Compensation:** {item}" for item in compensations],
        "",
        "## Fatigue & Cognitive Load Impact",
        *[f"- {note}" for note in fatigue_notes],
        "",
        "## Actionable Focus Areas for Next PT Session",
        *[f"- {p}" for p in priorities],
        "",
        "## Missing Key Metrics (Not Invented)",
        *[f"- {m}" for m in missing_metrics],
        "",
        "> **Clinical & Scientific Disclaimer:** Monocular video metrics are 2D estimates, not calibrated 3D laboratory motion capture or a medical diagnosis.",
    ]
    deterministic_md = "\n".join(md_parts)

    structured_data = {
        "context": {
            "diagnosis": diagnosis,
            "assistive_device": assistive_device,
            "height_m": height_m,
            "leg_length_m": leg_length_m,
            "clinical_concern": clinical_concern,
        },
        "mobility_tier": _mobility_tier(speed_ms),
        "dominant_asymmetry": dominant_asym_text,
        "fall_risk_flags": fall_flags,
        "indices": {
            "cadence_steps_per_min": cadence,
            "gait_speed_ms": speed_ms,
            "speed_source": speed_source,
            "left_step_length_m": l_step,
            "right_step_length_m": r_step,
            "step_length_si_pct": si_step,
            "step_length_normalized_height": step_norm_height,
            "step_length_normalized_leg": step_norm_leg,
            "left_knee_rom_deg": l_knee,
            "right_knee_rom_deg": r_knee,
            "knee_rom_si_pct": si_knee,
            "left_stance_swing_ratio": l_ratio,
            "right_stance_swing_ratio": r_ratio,
            "stance_si_pct": si_stance,
            "left_toe_clearance_proxy": l_clear,
            "right_toe_clearance_proxy": r_clear,
            "toe_clearance_si_pct": si_clear,
            "trunk_lateral_lean_deg": trunk_lean_deg,
            "pelvic_obliquity_deg": pelvic_obliq_deg,
        },
        "impairments": impairments,
        "compensations": compensations,
        "fatigue_and_cognitive_load": fatigue_notes,
        "actionable_focus_areas": priorities,
        "missing_metrics": missing_metrics,
    }

    should_use_llm = (
        use_llm
        if use_llm is not None
        else os.getenv("OLLAMA_ENABLED", "false").strip().lower() in ("1", "true", "yes")
    )
    if should_use_llm:
        final_md, llm_status = _polish_with_ollama(
            deterministic_md, structured_data, model=ollama_model, base_url=ollama_url
        )
    else:
        final_md, llm_status = deterministic_md, "disabled"

    structured_data["llm_polish_status"] = llm_status

    return GaitReport(
        report_id=f"rep_actionable_{assessment.context.session_id}",
        report_type=ReportType.clinical_actionable,
        subject_id=assessment.context.subject_id,
        session_id=assessment.context.session_id,
        assessment_id=assessment.assessment_id,
        content_md=final_md,
        report_data=structured_data,
        limitations=list(assessment.global_limitations or []),
        provenance={
            "llm_polish_status": llm_status,
            "speed_source": speed_source,
        },
    )
