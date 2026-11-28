"""Layer C: Grounded AI Explanation Layer (never invents measurements or diagnoses)."""

from __future__ import annotations

from typing import Any, Dict


def generate_grounded_explanation(rule_finding: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a clinician-readable, strictly grounded observation from a verified rule finding."""
    val = rule_finding.get("measurement_value")
    unit = rule_finding.get("measurement_unit") or ""
    sev = rule_finding.get("severity_flag")
    ref_range = rule_finding.get("reference_range")
    ref_source = rule_finding.get("reference_source")
    review_area = rule_finding.get("suggested_review_area") or "clinical context"

    if sev == "unavailable" or val is None:
        text = (
            f"{rule_finding.get('measurement_summary')} "
            f"Missing data is not interpreted as normal. "
            f"Suggested review: {review_area}."
        )
    elif sev == "low_confidence":
        text = (
            f"Estimated {rule_finding.get('measurement_summary')} has low measurement confidence. "
            f"Treat as an unvalidated 2D estimate rather than a definitive finding. "
            f"Suggested review: {review_area}."
        )
    elif sev == "review_recommended":
        ref_part = f" compared with reference {ref_range} ({ref_source})" if ref_range else ""
        text = (
            f"Measured {rule_finding.get('measurement_summary')} falls outside the reference range{ref_part}. "
            f"This is an observational finding for clinician review (not a diagnosis); "
            f"consider {review_area} in clinical context."
        )
    else:
        ref_part = f" within reference {ref_range} ({ref_source})" if ref_range else ""
        text = (
            f"Measured {rule_finding.get('measurement_summary')} is{ref_part}. "
            f"Observation for clinician review alongside overall gait presentation."
        )

    return {
        "system_interpretation": text,
        "explanation_mode": "deterministic_grounded",
        "grounded_values": [val] if val is not None else [],
    }
