"""Safety-gated assessment-based exercise matching (Feature 06)."""

from __future__ import annotations

from typing import Any, Dict, List
from sqlalchemy.orm import Session as DBSession

from src.database.models import ClinicalFindingRecord
from src.database.repositories import ExerciseRepository
from src.exercises.library import ensure_default_exercises


def suggest_exercises_for_session(db: DBSession, session_id: str) -> Dict[str, Any]:
    """Match clinician-reviewed session findings to candidate exercises.

    Never auto-prescribes; requires at least one clinician-reviewed finding.
    """
    ensure_default_exercises(db)
    findings = (
        db.query(ClinicalFindingRecord)
        .filter(ClinicalFindingRecord.session_id == session_id)
        .all()
    )
    reviewed = [
        f for f in findings
        if f.review_status in ("confirmed", "flagged_for_assessment")
    ]
    if not reviewed:
        return {
            "session_id": session_id,
            "requires_clinical_review": True,
            "safety_notice": (
                "No clinician-reviewed findings are available for this session. "
                "Review and confirm clinical findings before generating exercise suggestions."
            ),
            "suggestions": [],
        }

    exercises = ExerciseRepository(db).list_active()
    suggestions: List[Dict[str, Any]] = []
    seen_ex_ids = set()

    for f in reviewed:
        if f.severity_flag != "review_recommended" and f.review_status != "flagged_for_assessment":
            continue
        for ex in exercises:
            if ex.id in seen_ex_ids:
                continue
            keys = ex.relevant_finding_keys or []
            if f.finding_key in keys:
                seen_ex_ids.add(ex.id)
                suggestions.append({
                    "exercise": {
                        "id": ex.id,
                        "slug": ex.slug,
                        "name": ex.name,
                        "description": ex.description,
                        "target_body_area": ex.target_body_area,
                        "rehabilitation_objective": ex.rehabilitation_objective,
                        "difficulty_level": ex.difficulty_level,
                        "instructions": ex.instructions,
                        "demo_video_url": ex.demo_video_url,
                        "recommended_reps": ex.recommended_reps,
                        "recommended_sets": ex.recommended_sets,
                        "recommended_duration_s": ex.recommended_duration_s,
                        "contraindications": ex.contraindications or [],
                    },
                    "matched_finding_id": f.id,
                    "matched_finding_key": f.finding_key,
                    "matched_finding_title": f.title,
                    "rationale": f"Matched to clinician-reviewed finding '{f.title}' ({f.measurement_summary}).",
                    "contraindications": ex.contraindications or [],
                    "is_suggestion_only": True,
                })

    return {
        "session_id": session_id,
        "requires_clinical_review": False,
        "safety_notice": "Suggestions require clinician review, contraindication screening, and explicit approval before assignment.",
        "suggestions": suggestions,
    }
