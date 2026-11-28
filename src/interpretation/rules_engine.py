"""Layer B: Clinical Rules Engine with documented reference ranges."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from src.interpretation.calculation_engine import CalculatedIndicator

# (low, high, range_str, source, population, review_area)
REFERENCE_SPECS: Dict[str, Tuple[Optional[float], Optional[float], str, str, str, str]] = {
    "cadence_spm": (
        100.0, 125.0, "100-125 steps/min",
        "Perry & Burnfield (2010); Whittle (2014)",
        "Healthy adults, self-selected overground walking",
        "Step frequency, pacing, and endurance",
    ),
    "walking_speed_ms": (
        1.1, 1.5, "1.1-1.5 m/s",
        "Bohannon & Williams Andrews (2011)",
        "Healthy adults, comfortable walking speed",
        "Overall mobility and functional walking capacity",
    ),
    "left_right_stance_time_diff_s": (
        0.0, 0.05, "<= 0.05 s",
        "Clinical temporal symmetry threshold",
        "Adults without unilateral weight-bearing asymmetry",
        "Weight-bearing symmetry and limb loading",
    ),
    "left_right_swing_time_diff_s": (
        0.0, 0.05, "<= 0.05 s",
        "Clinical temporal symmetry threshold",
        "Adults without unilateral swing-phase asymmetry",
        "Swing clearance and limb advancement",
    ),
    "temporal_gait_asymmetry_pct": (
        0.0, 5.0, "< 5.0 %",
        "Patterson et al. (2010)",
        "Adult gait temporal symmetry index",
        "Bilateral stance symmetry and compensatory patterns",
    ),
    "stance_pct_bilateral": (
        58.0, 64.0, "58-64 %",
        "Perry & Burnfield (2010)",
        "Healthy adults, normal walking speed",
        "Stance-to-swing phase balance",
    ),
    "double_support_pct": (
        18.0, 26.0, "18-26 %",
        "Perry & Burnfield (2010)",
        "Healthy adults, normal walking speed",
        "Dynamic balance and stability during weight transfer",
    ),
    "knee_flexion_rom_deg": (
        55.0, 68.0, "55-68 deg",
        "Perry & Burnfield (2010)",
        "Healthy adults, sagittal-plane swing/stance",
        "Knee joint mobility and swing-phase clearance",
    ),
    "gait_cycle_variability_cv_pct": (
        0.0, 4.0, "<= 4.0 %",
        "Hausdorff (2007)",
        "Healthy adults, stride-to-stride temporal variability",
        "Gait rhythmicity and fall-risk screening",
    ),
}


def evaluate_clinical_rules(indicators: Dict[str, CalculatedIndicator]) -> List[Dict[str, Any]]:
    """Evaluate each calculated indicator against documented reference ranges."""
    findings: List[Dict[str, Any]] = []
    for key, ind in indicators.items():
        spec = REFERENCE_SPECS.get(key)
        ref_range = spec[2] if spec else None
        ref_source = spec[3] if spec else "Session-to-session / observational comparison"
        ref_pop = spec[4] if spec else "Individual longitudinal context"
        review_area = spec[5] if spec else "Clinician contextual review"

        if ind.value is None or ind.data_quality == "unavailable":
            findings.append({
                "finding_key": key,
                "category": ind.category,
                "title": f"{ind.label} — Unavailable",
                "severity_flag": "unavailable",
                "measurement_value": None,
                "measurement_unit": ind.unit,
                "measurement_summary": ind.unavailability_reason or f"{ind.label} could not be measured from available data.",
                "reference_range": ref_range,
                "reference_source": ref_source,
                "applicable_population": ref_pop,
                "formula": ind.formula,
                "gait_phase": ind.gait_phase,
                "confidence": ind.confidence,
                "data_quality": "unavailable",
                "suggested_review_area": review_area,
                "provenance": {"source_recording_id": ind.source_recording_id, "details": ind.details},
            })
            continue

        val_str = f"{ind.value} {ind.unit}".strip()
        if ind.data_quality == "low_confidence":
            severity = "low_confidence"
            title = f"{ind.label} — Low Confidence Estimate"
        elif spec is not None:
            low, high = spec[0], spec[1]
            out_of_range = (low is not None and ind.value < low) or (high is not None and ind.value > high)
            if out_of_range:
                severity = "review_recommended"
                title = f"{ind.label} Outside Reference Range"
            else:
                severity = "within_reference"
                title = f"{ind.label} Within Reference Range"
        else:
            severity = "within_reference"
            title = f"{ind.label} Recorded"

        findings.append({
            "finding_key": key,
            "category": ind.category,
            "title": title,
            "severity_flag": severity,
            "measurement_value": ind.value,
            "measurement_unit": ind.unit,
            "measurement_summary": f"{ind.label}: {val_str}",
            "reference_range": ref_range,
            "reference_source": ref_source,
            "applicable_population": ref_pop,
            "formula": ind.formula,
            "gait_phase": ind.gait_phase,
            "confidence": ind.confidence,
            "data_quality": ind.data_quality,
            "suggested_review_area": review_area,
            "provenance": {"source_recording_id": ind.source_recording_id, "details": ind.details},
        })
    return findings
