"""Exercise library, clinician-approved assignments, and patient adherence API routes (Feature 06)."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.auth.dependencies import get_current_user, require_role, verify_subject_access
from src.api.dependencies import get_db
from src.api.schemas.requests import (
    ExerciseAssignmentCreate,
    ExerciseAssignmentUpdate,
    ExerciseCompletionCreate,
    ExerciseCreate,
)
from src.database.models import User
from src.database.repositories import (
    ExerciseAssignmentRepository,
    ExerciseCompletionRepository,
    ExerciseRepository,
    SessionRepository,
    SubjectRepository,
)
from src.exercises.library import ensure_default_exercises
from src.exercises.matcher import suggest_exercises_for_session

router = APIRouter(tags=["exercises"])


def _serialize_exercise(ex) -> dict:
    return {
        "id": ex.id,
        "slug": ex.slug,
        "name": ex.name,
        "description": ex.description,
        "target_body_area": ex.target_body_area,
        "rehabilitation_objective": ex.rehabilitation_objective,
        "difficulty_level": ex.difficulty_level,
        "instructions": ex.instructions or [],
        "demo_video_url": ex.demo_video_url,
        "recommended_reps": ex.recommended_reps,
        "recommended_sets": ex.recommended_sets,
        "recommended_duration_s": ex.recommended_duration_s,
        "contraindications": ex.contraindications or [],
        "relevant_finding_keys": ex.relevant_finding_keys or [],
    }


def _serialize_assignment(a, ex, completions: list) -> dict:
    return {
        "id": a.id,
        "subject_id": a.subject_id,
        "session_id": a.session_id,
        "finding_id": a.finding_id,
        "exercise_id": a.exercise_id,
        "exercise": _serialize_exercise(ex) if ex else None,
        "status": a.status,
        "sets": a.sets,
        "reps": a.reps,
        "duration_s": a.duration_s,
        "frequency_per_week": a.frequency_per_week,
        "custom_instructions": a.custom_instructions,
        "start_date": a.start_date,
        "end_date": a.end_date,
        "approved_by": a.approved_by,
        "approved_by_name": a.approved_by_name,
        "approved_at": a.approved_at.isoformat() if a.approved_at else None,
        "discontinued_at": a.discontinued_at.isoformat() if a.discontinued_at else None,
        "discontinued_reason": a.discontinued_reason,
        "completion_counts": {
            "completed": sum(1 for c in completions if c.completion_status == "completed"),
            "partially_completed": sum(1 for c in completions if c.completion_status == "partially_completed"),
            "missed": sum(1 for c in completions if c.completion_status == "missed"),
        },
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


@router.get("/api/v1/exercises")
def list_exercises(
    target_body_area: Optional[str] = None,
    difficulty_level: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_default_exercises(db)
    items = ExerciseRepository(db).list_active(
        target_body_area=target_body_area,
        difficulty_level=difficulty_level,
    )
    return [_serialize_exercise(ex) for ex in items]


@router.post("/api/v1/exercises", status_code=201)
def create_exercise(
    payload: ExerciseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("professional", "administrator")),
):
    repo = ExerciseRepository(db)
    if repo.get_by_slug(payload.slug):
        raise HTTPException(status_code=400, detail=f"Exercise with slug '{payload.slug}' already exists")
    ex = repo.create(**payload.model_dump())
    return _serialize_exercise(ex)


@router.get("/api/v1/sessions/{session_id}/exercise-suggestions")
def get_exercise_suggestions(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("professional", "administrator")),
):
    sess = SessionRepository(db).get(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    subj = SubjectRepository(db).get(sess.subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(subj, current_user)
    return suggest_exercises_for_session(db, session_id)


@router.get("/api/v1/subjects/{subject_id}/exercise-assignments")
def list_assignments(
    subject_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subj = SubjectRepository(db).get(subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(subj, current_user)

    assignments = ExerciseAssignmentRepository(db).list_for_subject(subject_id)
    ex_repo = ExerciseRepository(db)
    comp_repo = ExerciseCompletionRepository(db)
    return [
        _serialize_assignment(a, ex_repo.get(a.exercise_id), comp_repo.list_for_assignment(a.id))
        for a in assignments
    ]


@router.post("/api/v1/subjects/{subject_id}/exercise-assignments", status_code=201)
def create_assignment(
    subject_id: str,
    payload: ExerciseAssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("professional", "administrator")),
):
    subj = SubjectRepository(db).get(subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(subj, current_user)

    ex = ExerciseRepository(db).get(payload.exercise_id)
    if not ex:
        raise HTTPException(status_code=404, detail="Exercise not found")

    a = ExerciseAssignmentRepository(db).create(
        subject_id=subject_id,
        session_id=payload.session_id,
        finding_id=payload.finding_id,
        exercise_id=ex.id,
        sets=payload.sets if payload.sets is not None else ex.recommended_sets,
        reps=payload.reps if payload.reps is not None else ex.recommended_reps,
        duration_s=payload.duration_s if payload.duration_s is not None else ex.recommended_duration_s,
        frequency_per_week=payload.frequency_per_week,
        custom_instructions=payload.custom_instructions,
        start_date=payload.start_date,
        end_date=payload.end_date,
        approved_by=current_user.id,
        approved_by_name=current_user.username,
        approved_at=datetime.utcnow(),
    )
    return _serialize_assignment(a, ex, [])


@router.patch("/api/v1/exercise-assignments/{assignment_id}")
def update_assignment(
    assignment_id: str,
    payload: ExerciseAssignmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("professional", "administrator")),
):
    repo = ExerciseAssignmentRepository(db)
    a = repo.get(assignment_id)
    if not a:
        raise HTTPException(status_code=404, detail="Exercise assignment not found")
    subj = SubjectRepository(db).get(a.subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(subj, current_user)

    updates = payload.model_dump(exclude_unset=True)
    if updates.get("status") == "discontinued" and a.discontinued_at is None:
        updates["discontinued_at"] = datetime.utcnow()
    a = repo.update(a, **updates)
    ex = ExerciseRepository(db).get(a.exercise_id)
    comps = ExerciseCompletionRepository(db).list_for_assignment(a.id)
    return _serialize_assignment(a, ex, comps)


@router.post("/api/v1/exercise-assignments/{assignment_id}/completions", status_code=201)
def log_completion(
    assignment_id: str,
    payload: ExerciseCompletionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    a = ExerciseAssignmentRepository(db).get(assignment_id)
    if not a:
        raise HTTPException(status_code=404, detail="Exercise assignment not found")
    subj = SubjectRepository(db).get(a.subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(subj, current_user)

    c = ExerciseCompletionRepository(db).create(
        assignment_id=a.id,
        exercise_id=a.exercise_id,
        subject_id=a.subject_id,
        completion_status=payload.completion_status,
        actual_sets=payload.actual_sets,
        actual_reps=payload.actual_reps,
        patient_feedback=payload.patient_feedback,
        pain_or_discomfort=payload.pain_or_discomfort,
        recorded_by=current_user.id,
    )
    return {
        "id": c.id,
        "assignment_id": c.assignment_id,
        "exercise_id": c.exercise_id,
        "subject_id": c.subject_id,
        "completion_status": c.completion_status,
        "completed_at": c.completed_at.isoformat() if c.completed_at else None,
        "actual_sets": c.actual_sets,
        "actual_reps": c.actual_reps,
        "patient_feedback": c.patient_feedback,
        "pain_or_discomfort": c.pain_or_discomfort,
    }


@router.get("/api/v1/subjects/{subject_id}/exercise-adherence")
def get_exercise_adherence(
    subject_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subj = SubjectRepository(db).get(subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(subj, current_user)

    assignments = ExerciseAssignmentRepository(db).list_for_subject(subject_id)
    completions = ExerciseCompletionRepository(db).list_for_subject(subject_id)
    ex_repo = ExerciseRepository(db)

    completed_cnt = sum(1 for c in completions if c.completion_status == "completed")
    partial_cnt = sum(1 for c in completions if c.completion_status == "partially_completed")
    missed_cnt = sum(1 for c in completions if c.completion_status == "missed")
    total_logs = len(completions)
    rate_pct = round(((completed_cnt + 0.5 * partial_cnt) / total_logs) * 100.0, 1) if total_logs > 0 else None

    history = [
        {
            "id": c.id,
            "assignment_id": c.assignment_id,
            "exercise_id": c.exercise_id,
            "exercise_name": getattr(ex_repo.get(c.exercise_id), "name", None),
            "completion_status": c.completion_status,
            "completed_at": c.completed_at.isoformat() if c.completed_at else None,
            "actual_sets": c.actual_sets,
            "actual_reps": c.actual_reps,
            "patient_feedback": c.patient_feedback,
            "pain_or_discomfort": c.pain_or_discomfort,
        }
        for c in completions
    ]

    return {
        "subject_id": subject_id,
        "total_assignments": len(assignments),
        "active_assignments": sum(1 for a in assignments if a.status == "active"),
        "completed_count": completed_cnt,
        "partially_completed_count": partial_cnt,
        "missed_count": missed_cnt,
        "completion_rate_pct": rate_pct,
        "pain_alerts_count": sum(1 for c in completions if c.pain_or_discomfort),
        "disclaimer": "Self-reported completion records do not verify exercise form or execution quality.",
        "history": history,
    }
