"""Interactive video annotation, original video streaming, overlay data, and clinical observations (Feature 03)."""

import csv
import io
import json
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from src.api.auth.dependencies import get_current_user, require_role, verify_subject_access
from src.api.dependencies import get_db
from src.api.schemas.api_responses import ClinicalObservationResponse
from src.api.schemas.requests import ClinicalObservationCreate, ClinicalObservationUpdate
from src.core.config import AppConfig
from src.core.logging import get_logger
from src.database.models import GaitCycleAnalysisRecord, User
from src.database.repositories import (
    ClinicalObservationRepository,
    RecordingRepository,
    SessionRepository,
    SubjectRepository,
)
from src.visualization.overlay_data import build_overlay_payload

logger = get_logger(__name__)
router = APIRouter(tags=["video-annotations"])

_MEDIA_TYPES = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".avi": "video/x-msvideo",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
}


def _check_recording_access(recording_id: str, db: Session, current_user: User):
    rec = RecordingRepository(db).get(recording_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Recording not found")
    sess = SessionRepository(db).get(rec.session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    subj = SubjectRepository(db).get(sess.subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(subj, current_user)
    return rec, sess, subj


def _resolve_under_data(path_str: str) -> Path:
    resolved = Path(path_str).resolve()
    storage_root = (AppConfig().project_root / "data").resolve()
    try:
        resolved.relative_to(storage_root)
    except ValueError:
        raise HTTPException(status_code=403, detail="File path is outside allowed storage root")
    return resolved


@router.get("/api/v1/recordings/{recording_id}/original-video")
def get_original_video(
    recording_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Stream the original unmodified recording file."""
    rec, _, _ = _check_recording_access(recording_id, db, current_user)
    if not rec.file_path:
        raise HTTPException(status_code=404, detail="Original video path not recorded")
    orig_path = _resolve_under_data(rec.file_path)
    if not orig_path.exists():
        raise HTTPException(status_code=404, detail="Original video file not found on disk")
    media_type = _MEDIA_TYPES.get(orig_path.suffix.lower(), rec.mime_type or "video/mp4")
    filename = rec.original_filename or orig_path.name
    return FileResponse(path=str(orig_path), media_type=media_type, filename=filename)


@router.get("/api/v1/recordings/{recording_id}/overlay-data")
def get_overlay_data(
    recording_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return per-frame pose/angle/phase overlay JSON (or graceful fallback for legacy recordings)."""
    rec, sess, _ = _check_recording_access(recording_id, db, current_user)
    if rec.overlay_data_path:
        ov_path = _resolve_under_data(rec.overlay_data_path)
        if ov_path.exists():
            try:
                return json.loads(ov_path.read_text(encoding="utf-8"))
            except Exception as exc:
                logger.warning("Failed to read overlay JSON %s: %s", ov_path, exc)

    gca_row = (
        db.query(GaitCycleAnalysisRecord)
        .filter(GaitCycleAnalysisRecord.recording_id == recording_id)
        .order_by(GaitCycleAnalysisRecord.updated_at.desc())
        .first()
    )
    gca_data = dict(gca_row.analysis_data) if gca_row and gca_row.analysis_data else None
    return build_overlay_payload(
        recording_id=recording_id,
        session_id=sess.id,
        poses=[],
        gait_cycle_analysis=gca_data,
        camera_view=rec.camera_view or sess.camera_view or "side",
        fps=rec.fps,
        width=rec.width,
        height=rec.height,
        duration_s=rec.duration_seconds,
    )


@router.get("/api/v1/recordings/{recording_id}/observations", response_model=List[ClinicalObservationResponse])
def list_observations(
    recording_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_recording_access(recording_id, db, current_user)
    return ClinicalObservationRepository(db).list_for_recording(recording_id)


@router.post("/api/v1/recordings/{recording_id}/observations", response_model=ClinicalObservationResponse, status_code=201)
def create_observation(
    recording_id: str,
    payload: ClinicalObservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("professional", "administrator")),
):
    rec, sess, _ = _check_recording_access(recording_id, db, current_user)
    return ClinicalObservationRepository(db).create(
        session_id=sess.id,
        recording_id=rec.id,
        subject_id=sess.subject_id,
        timestamp_s=payload.timestamp_s,
        gait_phase=payload.gait_phase,
        leg=payload.leg,
        observation_text=payload.observation_text,
        clinician_id=current_user.id,
        clinician_name=current_user.username,
    )


@router.patch("/api/v1/observations/{observation_id}", response_model=ClinicalObservationResponse)
def update_observation(
    observation_id: str,
    payload: ClinicalObservationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("professional", "administrator")),
):
    repo = ClinicalObservationRepository(db)
    obs = repo.get(observation_id)
    if not obs:
        raise HTTPException(status_code=404, detail="Observation not found")
    _check_recording_access(obs.recording_id, db, current_user)
    if current_user.role != "administrator" and obs.clinician_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the creating clinician or an administrator can edit this observation")
    updates = payload.model_dump(exclude_unset=True)
    return repo.update(obs, **updates)


@router.delete("/api/v1/observations/{observation_id}", status_code=204)
def delete_observation(
    observation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("professional", "administrator")),
):
    repo = ClinicalObservationRepository(db)
    obs = repo.get(observation_id)
    if not obs:
        raise HTTPException(status_code=404, detail="Observation not found")
    _check_recording_access(obs.recording_id, db, current_user)
    if current_user.role != "administrator" and obs.clinician_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the creating clinician or an administrator can delete this observation")
    repo.soft_delete(obs, deleted_by=current_user.id)
    return Response(status_code=204)


@router.get("/api/v1/recordings/{recording_id}/observations/export")
def export_observations(
    recording_id: str,
    format: str = Query("csv", pattern="^(csv|json)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_recording_access(recording_id, db, current_user)
    items = ClinicalObservationRepository(db).list_for_recording(recording_id)
    rows = [
        {
            "id": o.id,
            "session_id": o.session_id,
            "recording_id": o.recording_id,
            "timestamp_s": round(float(o.timestamp_s), 3),
            "gait_phase": o.gait_phase or "",
            "leg": o.leg or "",
            "observation_text": o.observation_text,
            "clinician_id": o.clinician_id,
            "clinician_name": o.clinician_name or "",
            "created_at": o.created_at.isoformat() if o.created_at else "",
        }
        for o in items
    ]
    if format == "json":
        return Response(
            content=json.dumps(rows, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="observations_{recording_id}.json"'},
        )
    buf = io.StringIO()
    fields = ["id", "session_id", "recording_id", "timestamp_s", "gait_phase", "leg", "observation_text", "clinician_id", "clinician_name", "created_at"]
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="observations_{recording_id}.csv"'},
    )
