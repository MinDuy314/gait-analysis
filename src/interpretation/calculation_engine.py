"""Layer A: Transparent Calculation Engine for clinical gait indicators."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class CalculatedIndicator:
    key: str
    category: str
    label: str
    value: Optional[float]
    unit: str
    formula: str
    confidence: Optional[float]
    data_quality: str  # good | low_confidence | unavailable
    source_recording_id: Optional[str] = None
    gait_phase: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    unavailability_reason: Optional[str] = None


def symmetry_index_pct(left: Optional[float], right: Optional[float]) -> Optional[float]:
    """Robinson Symmetry Index: |L - R| / (0.5 * (L + R)) * 100."""
    if left is None or right is None:
        return None
    denom = 0.5 * (left + right)
    if denom <= 0:
        return None
    return round(abs(left - right) / denom * 100.0, 2)


def _extract_feature_map(assessments: List[Any]) -> Dict[str, Dict[str, Any]]:
    """Collect feature_name -> {value, confidence, recording_id} from AssessmentRecords."""
    out: Dict[str, Dict[str, Any]] = {}
    for ass in assessments or []:
        data = getattr(ass, "assessment_data", None) or {}
        rec_id = getattr(ass, "recording_id", None)
        for fi in data.get("feature_interpretations") or []:
            name = fi.get("feature_name")
            val = fi.get("value")
            if not name or val is None:
                continue
            conf = fi.get("confidence")
            prev = out.get(name)
            if prev is None or (conf or 0.0) > (prev.get("confidence") or 0.0):
                out[name] = {"value": float(val), "confidence": conf, "recording_id": rec_id}
    return out


def _extract_cycle_summary(gait_cycle_records: List[Any]) -> Dict[str, Any]:
    """Pick the best analysed side-view GaitCycleAnalysisRecord and extract metrics."""
    for rec in gait_cycle_records or []:
        if getattr(rec, "status", None) == "analysed":
            data = getattr(rec, "analysis_data", None) or {}
            phase_metrics = {
                (m.get("name"), m.get("side")): m
                for m in (data.get("phase_metrics") or [])
            }
            valid_cycles = [c for c in (data.get("cycles") or []) if c.get("status") == "valid"]
            return {
                "recording_id": getattr(rec, "recording_id", None),
                "cadence": data.get("cadence"),
                "phase_metrics": phase_metrics,
                "valid_cycles": valid_cycles,
            }
    return {"recording_id": None, "cadence": None, "phase_metrics": {}, "valid_cycles": []}


def _quality(value: Optional[float], confidence: Optional[float]) -> str:
    if value is None:
        return "unavailable"
    if confidence is not None and confidence < 0.5:
        return "low_confidence"
    return "good"


def compute_clinical_indicators(
    assessments: List[Any],
    gait_cycle_records: List[Any],
    session: Any,
    prev_assessments: Optional[List[Any]] = None,
    prev_session: Any = None,
) -> Dict[str, CalculatedIndicator]:
    """Compute verified numerical gait indicators from session data only."""
    fmap = _extract_feature_map(assessments)
    prev_fmap = _extract_feature_map(prev_assessments or [])
    cyc = _extract_cycle_summary(gait_cycle_records)
    pm = cyc["phase_metrics"]
    cyc_rec_id = cyc["recording_id"]

    indicators: Dict[str, CalculatedIndicator] = {}

    # 1. Cadence & cadence change
    cad_entry = fmap.get("cadence") or fmap.get("cadence_steps_per_min")
    cad_val = cad_entry["value"] if cad_entry else None
    cad_conf = cad_entry["confidence"] if cad_entry else None
    if cad_val is None and cyc["cadence"] and cyc["cadence"].get("value") is not None:
        cad_val = float(cyc["cadence"]["value"])
        cad_conf = cyc["cadence"].get("confidence")
    indicators["cadence_spm"] = CalculatedIndicator(
        key="cadence_spm",
        category="walking_performance",
        label="Cadence",
        value=round(cad_val, 1) if cad_val is not None else None,
        unit="steps/min",
        formula="steps / walking_duration_min (from valid gait cycles or pose frequency)",
        confidence=cad_conf,
        data_quality=_quality(cad_val, cad_conf),
        source_recording_id=(cad_entry or {}).get("recording_id") or cyc_rec_id,
        unavailability_reason=None if cad_val is not None else "No valid cadence measurement available",
    )

    prev_cad = (prev_fmap.get("cadence") or prev_fmap.get("cadence_steps_per_min") or {}).get("value")
    cad_delta = round(cad_val - prev_cad, 1) if (cad_val is not None and prev_cad is not None) else None
    indicators["cadence_change_spm"] = CalculatedIndicator(
        key="cadence_change_spm",
        category="walking_performance",
        label="Cadence Change vs Previous Session",
        value=cad_delta,
        unit="steps/min",
        formula="current_cadence - previous_session_cadence",
        confidence=cad_conf if cad_delta is not None else None,
        data_quality=_quality(cad_delta, cad_conf) if cad_delta is not None else "unavailable",
        source_recording_id=indicators["cadence_spm"].source_recording_id,
        unavailability_reason=None if cad_delta is not None else "No prior comparable session cadence available",
    )

    # 2. Walking speed & change
    ws_val = getattr(session, "walking_speed_ms", None)
    if ws_val is None and "walking_speed" in fmap:
        ws_val = fmap["walking_speed"]["value"]
    ws_conf = 0.85 if getattr(session, "walking_speed_ms", None) is not None else (fmap.get("walking_speed") or {}).get("confidence")
    indicators["walking_speed_ms"] = CalculatedIndicator(
        key="walking_speed_ms",
        category="walking_performance",
        label="Walking Speed",
        value=round(float(ws_val), 2) if ws_val is not None else None,
        unit="m/s",
        formula="session-recorded walking speed or calibrated spatial velocity",
        confidence=ws_conf if ws_val is not None else None,
        data_quality=_quality(ws_val, ws_conf),
        unavailability_reason=None if ws_val is not None else "Walking speed not recorded and camera is uncalibrated",
    )

    prev_ws = getattr(prev_session, "walking_speed_ms", None) if prev_session else None
    ws_delta = round(float(ws_val) - float(prev_ws), 2) if (ws_val is not None and prev_ws is not None) else None
    indicators["walking_speed_change_ms"] = CalculatedIndicator(
        key="walking_speed_change_ms",
        category="walking_performance",
        label="Walking Speed Change vs Previous Session",
        value=ws_delta,
        unit="m/s",
        formula="current_walking_speed - previous_session_walking_speed",
        confidence=ws_conf if ws_delta is not None else None,
        data_quality=_quality(ws_delta, ws_conf) if ws_delta is not None else "unavailable",
        unavailability_reason=None if ws_delta is not None else "No prior session walking speed available",
    )

    # 3. Left-right stance time & swing time differences + temporal asymmetry
    l_stance = (pm.get(("stance_duration_s", "left")) or {}).get("value")
    r_stance = (pm.get(("stance_duration_s", "right")) or {}).get("value")
    stance_diff = round(abs(l_stance - r_stance), 3) if (l_stance is not None and r_stance is not None) else None
    stance_conf = min(
        (pm.get(("stance_duration_s", "left")) or {}).get("confidence") or 0.7,
        (pm.get(("stance_duration_s", "right")) or {}).get("confidence") or 0.7,
    ) if stance_diff is not None else None
    indicators["left_right_stance_time_diff_s"] = CalculatedIndicator(
        key="left_right_stance_time_diff_s",
        category="gait_symmetry",
        label="Left-Right Stance Time Difference",
        value=stance_diff,
        unit="s",
        formula="|left_stance_duration_s - right_stance_duration_s|",
        confidence=stance_conf,
        data_quality=_quality(stance_diff, stance_conf),
        source_recording_id=cyc_rec_id,
        gait_phase="stance",
        details={"left_s": l_stance, "right_s": r_stance},
        unavailability_reason=None if stance_diff is not None else "Bilateral stance durations unavailable",
    )

    l_swing = (pm.get(("swing_duration_s", "left")) or {}).get("value")
    r_swing = (pm.get(("swing_duration_s", "right")) or {}).get("value")
    swing_diff = round(abs(l_swing - r_swing), 3) if (l_swing is not None and r_swing is not None) else None
    indicators["left_right_swing_time_diff_s"] = CalculatedIndicator(
        key="left_right_swing_time_diff_s",
        category="gait_symmetry",
        label="Left-Right Swing Time Difference",
        value=swing_diff,
        unit="s",
        formula="|left_swing_duration_s - right_swing_duration_s|",
        confidence=stance_conf if swing_diff is not None else None,
        data_quality=_quality(swing_diff, stance_conf),
        source_recording_id=cyc_rec_id,
        gait_phase="swing",
        details={"left_s": l_swing, "right_s": r_swing},
        unavailability_reason=None if swing_diff is not None else "Bilateral swing durations unavailable",
    )

    si_val = symmetry_index_pct(l_stance, r_stance)
    indicators["temporal_gait_asymmetry_pct"] = CalculatedIndicator(
        key="temporal_gait_asymmetry_pct",
        category="gait_symmetry",
        label="Temporal Gait Asymmetry (Symmetry Index)",
        value=si_val,
        unit="%",
        formula="|L_stance - R_stance| / (0.5 * (L_stance + R_stance)) * 100",
        confidence=stance_conf if si_val is not None else None,
        data_quality=_quality(si_val, stance_conf),
        source_recording_id=cyc_rec_id,
        gait_phase="stance",
        unavailability_reason=None if si_val is not None else "Requires bilateral stance durations from valid cycles",
    )

    # 4. Left-right step length difference (requires calibrated spatial measurements)
    l_step = (fmap.get("left_step_length") or {}).get("value")
    r_step = (fmap.get("right_step_length") or {}).get("value")
    step_diff = round(abs(l_step - r_step), 3) if (l_step is not None and r_step is not None and getattr(session, "calibration_status", None) == "calibrated") else None
    indicators["left_right_step_length_diff"] = CalculatedIndicator(
        key="left_right_step_length_diff",
        category="gait_symmetry",
        label="Left-Right Step Length Difference",
        value=step_diff,
        unit="m",
        formula="|left_step_length_m - right_step_length_m|",
        confidence=0.7 if step_diff is not None else None,
        data_quality="good" if step_diff is not None else "unavailable",
        unavailability_reason=None if step_diff is not None else "Requires calibrated camera and bilateral step-length measurements",
    )

    # 5. Gait cycle & temporal: Stance % & Double Support %
    l_spct = (pm.get(("stance_pct", "left")) or {}).get("value")
    r_spct = (pm.get(("stance_pct", "right")) or {}).get("value")
    spct_vals = [v for v in (l_spct, r_spct) if v is not None]
    mean_spct = round(sum(spct_vals) / len(spct_vals), 1) if spct_vals else None
    indicators["stance_pct_bilateral"] = CalculatedIndicator(
        key="stance_pct_bilateral",
        category="gait_cycle_temporal",
        label="Stance Phase Percentage",
        value=mean_spct,
        unit="%",
        formula="mean(left_stance_pct, right_stance_pct) across valid cycles",
        confidence=stance_conf if mean_spct is not None else None,
        data_quality=_quality(mean_spct, stance_conf),
        source_recording_id=cyc_rec_id,
        gait_phase="stance",
        details={"left_pct": l_spct, "right_pct": r_spct},
        unavailability_reason=None if mean_spct is not None else "No valid gait cycles available for stance %",
    )

    ds_entry = pm.get(("double_support_pct", None)) or pm.get(("double_support_pct", "bilateral"))
    ds_val = ds_entry.get("value") if ds_entry else None
    ds_conf = ds_entry.get("confidence") if ds_entry else None
    indicators["double_support_pct"] = CalculatedIndicator(
        key="double_support_pct",
        category="gait_cycle_temporal",
        label="Double Support Percentage",
        value=round(float(ds_val), 1) if ds_val is not None else None,
        unit="%",
        formula="(initial_double_support + terminal_double_support) / cycle_duration * 100",
        confidence=ds_conf,
        data_quality=_quality(ds_val, ds_conf),
        source_recording_id=cyc_rec_id,
        gait_phase="double_support",
        unavailability_reason=None if ds_val is not None else "Insufficient bilateral contact confidence for double-support estimation",
    )

    # 6. Joint mobility: Knee flexion ROM & L-R difference
    l_knee = (fmap.get("left_knee_flexion_extension_rom") or {}).get("value")
    r_knee = (fmap.get("right_knee_flexion_extension_rom") or {}).get("value")
    knee_vals = [v for v in (l_knee, r_knee) if v is not None]
    mean_knee = round(sum(knee_vals) / len(knee_vals), 1) if knee_vals else (fmap.get("knee_flexion_rom") or {}).get("value")
    knee_conf = (fmap.get("left_knee_flexion_extension_rom") or fmap.get("right_knee_flexion_extension_rom") or fmap.get("knee_flexion_rom") or {}).get("confidence")
    indicators["knee_flexion_rom_deg"] = CalculatedIndicator(
        key="knee_flexion_rom_deg",
        category="joint_mobility",
        label="Knee Flexion Range of Motion (2D Sagittal)",
        value=round(float(mean_knee), 1) if mean_knee is not None else None,
        unit="deg",
        formula="max(knee_flexion) - min(knee_flexion) in sagittal side view",
        confidence=knee_conf,
        data_quality=_quality(mean_knee, knee_conf),
        details={"left_deg": l_knee, "right_deg": r_knee},
        unavailability_reason=None if mean_knee is not None else "Requires side-view recording with visible leg landmarks",
    )

    # 7. Postural stability: Trunk lateral displacement
    trunk_entry = fmap.get("trunk_lateral_displacement_px")
    trunk_val = trunk_entry["value"] if trunk_entry else None
    trunk_conf = trunk_entry["confidence"] if trunk_entry else None
    indicators["trunk_lateral_displacement_px"] = CalculatedIndicator(
        key="trunk_lateral_displacement_px",
        category="postural_stability",
        label="Trunk Lateral Displacement",
        value=round(float(trunk_val), 1) if trunk_val is not None else None,
        unit="px",
        formula="peak-to-peak horizontal shoulder-midpoint sway in front/rear view",
        confidence=trunk_conf,
        data_quality=_quality(trunk_val, trunk_conf),
        source_recording_id=(trunk_entry or {}).get("recording_id"),
        unavailability_reason=None if trunk_val is not None else "Requires front or rear view recording",
    )

    # 8. Gait consistency: Cycle duration CV %
    durations = [float(c["duration_s"]) for c in cyc["valid_cycles"] if c.get("duration_s") and c["duration_s"] > 0]
    cv_val = None
    if len(durations) >= 2:
        mean_d = sum(durations) / len(durations)
        var_d = sum((d - mean_d) ** 2 for d in durations) / (len(durations) - 1)
        sd_d = var_d ** 0.5
        if mean_d > 0:
            cv_val = round((sd_d / mean_d) * 100.0, 2)
    indicators["gait_cycle_variability_cv_pct"] = CalculatedIndicator(
        key="gait_cycle_variability_cv_pct",
        category="gait_consistency",
        label="Gait Cycle Duration Variability (CV)",
        value=cv_val,
        unit="%",
        formula="SD(valid_cycle_durations) / mean(valid_cycle_durations) * 100",
        confidence=0.8 if cv_val is not None else None,
        data_quality=_quality(cv_val, 0.8 if cv_val is not None else None),
        source_recording_id=cyc_rec_id,
        details={"n_valid_cycles": len(durations)},
        unavailability_reason=None if cv_val is not None else "Requires at least 2 valid gait cycles",
    )

    return indicators
