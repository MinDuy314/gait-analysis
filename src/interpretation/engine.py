"""Orchestrator for the 3-layer Clinical Interpretation Engine (Feature 04)."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from sqlalchemy.orm import Session as DBSession

from src.database.models import AssessmentRecord, GaitCycleAnalysisRecord, Session as SessionModel
from src.interpretation.calculation_engine import compute_clinical_indicators
from src.interpretation.explanation_layer import generate_grounded_explanation
from src.interpretation.rules_engine import evaluate_clinical_rules

ENGINE_VERSION = "1.0.0"


def build_session_interpretations(
    db: DBSession,
    session_id: str,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Run Layers A -> B -> C for an assessment session and return (summary, findings_payloads)."""
    sess = db.query(SessionModel).filter(SessionModel.id == session_id, SessionModel.is_deleted == False).first()
    if not sess:
        return {}, []

    assessments = (
        db.query(AssessmentRecord)
        .filter(AssessmentRecord.session_id == session_id)
        .order_by(AssessmentRecord.created_at.desc())
        .all()
    )
    gait_cycles = (
        db.query(GaitCycleAnalysisRecord)
        .filter(GaitCycleAnalysisRecord.session_id == session_id)
        .order_by(GaitCycleAnalysisRecord.updated_at.desc())
        .all()
    )

    prev_sess = (
        db.query(SessionModel)
        .filter(
            SessionModel.subject_id == sess.subject_id,
            SessionModel.id != session_id,
            SessionModel.is_deleted == False,
            SessionModel.created_at < sess.created_at,
        )
        .order_by(SessionModel.created_at.desc())
        .first()
    )
    prev_assessments = (
        db.query(AssessmentRecord)
        .filter(AssessmentRecord.session_id == prev_sess.id)
        .all()
        if prev_sess
        else []
    )

    indicators = compute_clinical_indicators(
        assessments=assessments,
        gait_cycle_records=gait_cycles,
        session=sess,
        prev_assessments=prev_assessments,
        prev_session=prev_sess,
    )
    rule_findings = evaluate_clinical_rules(indicators)

    payloads: List[Dict[str, Any]] = []
    for rf in rule_findings:
        exp = generate_grounded_explanation(rf)
        rf["system_interpretation"] = exp["system_interpretation"]
        rf["provenance"] = {
            **(rf.get("provenance") or {}),
            "engine_version": ENGINE_VERSION,
            "explanation_mode": exp["explanation_mode"],
        }
        payloads.append(rf)

    summary = {
        "engine_version": ENGINE_VERSION,
        "total_indicators": len(indicators),
        "available_indicators": sum(1 for i in indicators.values() if i.value is not None),
    }
    return summary, payloads
