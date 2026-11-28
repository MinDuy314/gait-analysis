"""Clinical Interpretation Engine API routes (Feature 04)."""

from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.auth.dependencies import get_current_user, require_role, verify_subject_access
from src.api.dependencies import get_db
from src.api.schemas.api_responses import ClinicalFindingResponse
from src.api.schemas.requests import FindingReviewRequest
from src.database.models import User
from src.database.repositories import ClinicalFindingRepository, SessionRepository, SubjectRepository
from src.interpretation.engine import ENGINE_VERSION, build_session_interpretations

router = APIRouter(tags=["interpretations"])


def _check_session(session_id: str, db: Session, current_user: User):
    sess = SessionRepository(db).get(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    subj = SubjectRepository(db).get(sess.subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(subj, current_user)
    return sess, subj


def _serialize_findings(records: list, is_patient: bool) -> List[dict]:
    out = []
    for r in records:
        if is_patient and r.review_status != "confirmed":
            continue
        item = ClinicalFindingResponse.model_validate(r).model_dump(mode="json")
        if is_patient:
            item["clinician_notes"] = None
            item["review_history"] = None
        out.append(item)
    return out


def _build_response(session_id: str, records: list, is_patient: bool) -> dict:
    findings = _serialize_findings(records, is_patient)
    grouped: Dict[str, List[dict]] = {}
    for f in findings:
        grouped.setdefault(f["category"], []).append(f)

    summary = {
        "total": len(findings),
        "confirmed": sum(1 for f in findings if f["review_status"] == "confirmed"),
        "pending_review": sum(1 for f in findings if f["review_status"] == "pending_review"),
        "dismissed": sum(1 for f in findings if f["review_status"] == "dismissed"),
        "flagged_for_assessment": sum(1 for f in findings if f["review_status"] == "flagged_for_assessment"),
        "review_recommended": sum(1 for f in findings if f["severity_flag"] == "review_recommended"),
        "unavailable": sum(1 for f in findings if f["severity_flag"] == "unavailable"),
    }
    return {
        "session_id": session_id,
        "engine_version": ENGINE_VERSION,
        "summary": summary,
        "findings": findings,
        "grouped": grouped,
    }


@router.get("/api/v1/sessions/{session_id}/interpretations")
def get_session_interpretations(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sess, _ = _check_session(session_id, db, current_user)
    repo = ClinicalFindingRepository(db)
    records = repo.list_for_session(session_id)
    if not records:
        _, payloads = build_session_interpretations(db, session_id)
        if payloads:
            records = repo.upsert_system_findings(session_id, sess.subject_id, payloads)
    return _build_response(session_id, records, is_patient=(current_user.role == "individual"))


@router.post("/api/v1/sessions/{session_id}/interpretations/generate")
def generate_session_interpretations(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("professional", "administrator")),
):
    sess, _ = _check_session(session_id, db, current_user)
    repo = ClinicalFindingRepository(db)
    _, payloads = build_session_interpretations(db, session_id)
    records = repo.upsert_system_findings(session_id, sess.subject_id, payloads)
    return _build_response(session_id, records, is_patient=False)


@router.patch("/api/v1/findings/{finding_id}/review", response_model=ClinicalFindingResponse)
def review_finding(
    finding_id: str,
    payload: FindingReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("professional", "administrator")),
):
    repo = ClinicalFindingRepository(db)
    finding = repo.get(finding_id)
    if not finding:
        raise HTTPException(status_code=404, detail="Clinical finding not found")
    _check_session(finding.session_id, db, current_user)
    return repo.apply_review(
        finding=finding,
        review_status=payload.review_status,
        reviewer_id=current_user.id,
        reviewer_name=current_user.username,
        clinician_interpretation=payload.clinician_interpretation,
        clinician_notes=payload.clinician_notes,
    )
