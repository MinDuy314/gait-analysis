import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session as DBSession
from src.database.models import (
    User, Subject, Session, Recording, AnalysisJob,
    AssessmentRecord, BaselineRecord, ProgressRecord, ReportRecord, DeletionLog,
    ClinicalObservation, ClinicalFindingRecord,
    Exercise, ExerciseAssignment, ExerciseCompletion,
)


class SubjectRepository:
    def __init__(self, db: DBSession):
        self.db = db

    def create(self, owner_id: Optional[str] = None, display_name: Optional[str] = None) -> Subject:
        s = Subject(id=str(uuid.uuid4()), owner_id=owner_id, display_name=display_name)
        self.db.add(s)
        self.db.commit()
        self.db.refresh(s)
        return s

    def get(self, subject_id: str) -> Optional[Subject]:
        return self.db.query(Subject).filter(Subject.id == subject_id, Subject.is_deleted == False).first()

    def list_all(self, skip: int = 0, limit: int = 50) -> List[Subject]:
        return self.db.query(Subject).filter(Subject.is_deleted == False).offset(skip).limit(limit).all()

    def soft_delete(self, subject_id: str, deleted_by: Optional[str] = None) -> bool:
        s = self.get(subject_id)
        if not s:
            return False
        s.is_deleted = True
        s.updated_at = datetime.utcnow()
        log = DeletionLog(entity_type="subject", entity_id=subject_id, deleted_by=deleted_by)
        self.db.add(log)
        self.db.commit()
        return True


class SessionRepository:
    def __init__(self, db: DBSession):
        self.db = db

    def create(self, subject_id: str, **kwargs) -> Session:
        s = Session(id=str(uuid.uuid4()), subject_id=subject_id, **kwargs)
        self.db.add(s)
        self.db.commit()
        self.db.refresh(s)
        return s

    def get(self, session_id: str) -> Optional[Session]:
        return self.db.query(Session).filter(Session.id == session_id, Session.is_deleted == False).first()

    def list_for_subject(self, subject_id: str, skip: int = 0, limit: int = 50) -> List[Session]:
        return (
            self.db.query(Session)
            .filter(Session.subject_id == subject_id, Session.is_deleted == False)
            .offset(skip).limit(limit).all()
        )

    def get_by_client_request_id(self, subject_id: str, client_request_id: str) -> Optional[Session]:
        """Return an existing session created with the same idempotency key (prevents duplicates)."""
        return (
            self.db.query(Session)
            .filter(
                Session.subject_id == subject_id,
                Session.client_request_id == client_request_id,
                Session.is_deleted == False,
            )
            .first()
        )


class RecordingRepository:
    def __init__(self, db: DBSession):
        self.db = db

    def create(self, session_id: str, server_filename: str, file_path: str, **kwargs) -> Recording:
        r = Recording(id=str(uuid.uuid4()), session_id=session_id, server_filename=server_filename, file_path=file_path, **kwargs)
        self.db.add(r)
        self.db.commit()
        self.db.refresh(r)
        return r

    def get(self, recording_id: str) -> Optional[Recording]:
        return self.db.query(Recording).filter(Recording.id == recording_id, Recording.is_deleted == False).first()

    def list_for_session(self, session_id: str, include_superseded: bool = True) -> List[Recording]:
        q = self.db.query(Recording).filter(Recording.session_id == session_id, Recording.is_deleted == False)
        if not include_superseded:
            q = q.filter(or_(Recording.is_superseded == False, Recording.is_superseded.is_(None)))
        return q.order_by(Recording.created_at.asc()).all()

    def supersede_previous_for_view(self, session_id: str, camera_view: str, new_recording_id: str) -> int:
        """Mark earlier active recordings of the same view as superseded by a retake.

        Originals are never deleted or modified on disk; they remain retrievable for audit.
        Returns the number of recordings superseded.
        """
        previous = (
            self.db.query(Recording)
            .filter(
                Recording.session_id == session_id,
                Recording.camera_view == camera_view,
                Recording.id != new_recording_id,
                Recording.is_deleted == False,
                or_(Recording.is_superseded == False, Recording.is_superseded.is_(None)),
            )
            .all()
        )
        now = datetime.utcnow()
        for r in previous:
            r.is_superseded = True
            r.superseded_at = now
            r.superseded_by_id = new_recording_id
        if previous:
            self.db.commit()
        return len(previous)

    def update_validation(
        self,
        recording_id: str,
        status: str,
        message: Optional[str] = None,
        duration_seconds: Optional[float] = None,
        fps: Optional[float] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
    ) -> bool:
        """Persist video validation status and extracted metadata."""
        r = self.get(recording_id)
        if not r:
            return False
        r.validation_status = status
        if message is not None:
            r.validation_message = message
        if duration_seconds is not None:
            r.duration_seconds = duration_seconds
        if fps is not None:
            r.fps = fps
        if width is not None:
            r.width = width
        if height is not None:
            r.height = height
        self.db.commit()
        return True

    def update_annotation(
        self,
        recording_id: str,
        annotated_video_path: Optional[str],
        annotation_status: str,
    ) -> bool:
        """Persist annotation result. Returns True if the recording was found."""
        r = self.get(recording_id)
        if not r:
            return False
        r.annotated_video_path = annotated_video_path
        r.annotation_status = annotation_status
        self.db.commit()
        return True

    def update_overlay_data(
        self,
        recording_id: str,
        overlay_data_path: Optional[str],
    ) -> bool:
        """Persist per-frame overlay JSON path. Returns True if the recording was found."""
        r = self.get(recording_id)
        if not r:
            return False
        r.overlay_data_path = overlay_data_path
        self.db.commit()
        return True
        self.db.commit()
        return True


class JobRepository:
    def __init__(self, db: DBSession):
        self.db = db

    def create(self, session_id: str, subject_id: str, recording_id: Optional[str] = None, **kwargs) -> AnalysisJob:
        j = AnalysisJob(id=str(uuid.uuid4()), session_id=session_id, subject_id=subject_id, recording_id=recording_id, **kwargs)
        self.db.add(j)
        self.db.commit()
        self.db.refresh(j)
        return j

    def get(self, job_id: str) -> Optional[AnalysisJob]:
        return self.db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()

    def get_latest_for_session(self, session_id: str, recording_id: Optional[str] = None) -> Optional[AnalysisJob]:
        q = self.db.query(AnalysisJob).filter(AnalysisJob.session_id == session_id)
        if recording_id:
            q = q.filter(AnalysisJob.recording_id == recording_id)
        return q.order_by(AnalysisJob.created_at.desc()).first()

    def update_status(
        self,
        job_id: str,
        status: str,
        stage: Optional[str] = None,
        progress: Optional[float] = None,
        error: Optional[str] = None,
        result: Optional[Dict] = None,
        processed_frames: Optional[int] = None,
        total_frames: Optional[int] = None,
    ):
        j = self.get(job_id)
        if not j:
            return
        j.status = status
        if stage:
            j.current_stage = stage
        if progress is not None:
            j.progress_pct = progress
        if processed_frames is not None:
            j.processed_frames = processed_frames
        if total_frames is not None:
            j.total_frames = total_frames
        if error:
            j.error_message = error
        elif status == "queued":
            j.error_message = None
            j.completed_at = None
        if result is not None:
            j.result_data = result
        if status == "running" and not j.started_at:
            j.started_at = datetime.utcnow()
        if status in ("completed", "failed", "cancelled", "partially_completed"):
            j.completed_at = datetime.utcnow()
        self.db.commit()


class ClinicalObservationRepository:
    def __init__(self, db: DBSession):
        self.db = db

    def create(
        self,
        session_id: str,
        recording_id: str,
        subject_id: str,
        timestamp_s: float,
        observation_text: str,
        clinician_id: str,
        clinician_name: Optional[str] = None,
        gait_phase: Optional[str] = None,
        leg: Optional[str] = None,
    ) -> ClinicalObservation:
        obs = ClinicalObservation(
            id=str(uuid.uuid4()),
            session_id=session_id,
            recording_id=recording_id,
            subject_id=subject_id,
            timestamp_s=float(timestamp_s),
            gait_phase=gait_phase,
            leg=leg,
            observation_text=observation_text,
            clinician_id=clinician_id,
            clinician_name=clinician_name,
        )
        self.db.add(obs)
        self.db.commit()
        self.db.refresh(obs)
        return obs

    def get(self, observation_id: str) -> Optional[ClinicalObservation]:
        return (
            self.db.query(ClinicalObservation)
            .filter(ClinicalObservation.id == observation_id, ClinicalObservation.is_deleted == False)
            .first()
        )

    def list_for_recording(self, recording_id: str) -> List[ClinicalObservation]:
        return (
            self.db.query(ClinicalObservation)
            .filter(ClinicalObservation.recording_id == recording_id, ClinicalObservation.is_deleted == False)
            .order_by(ClinicalObservation.timestamp_s.asc(), ClinicalObservation.created_at.asc())
            .all()
        )

    def list_for_session(self, session_id: str) -> List[ClinicalObservation]:
        return (
            self.db.query(ClinicalObservation)
            .filter(ClinicalObservation.session_id == session_id, ClinicalObservation.is_deleted == False)
            .order_by(ClinicalObservation.timestamp_s.asc(), ClinicalObservation.created_at.asc())
            .all()
        )

    def update(self, obs: ClinicalObservation, **fields) -> ClinicalObservation:
        for k, v in fields.items():
            if hasattr(obs, k):
                setattr(obs, k, v)
        obs.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(obs)
        return obs

    def soft_delete(self, obs: ClinicalObservation, deleted_by: Optional[str] = None) -> bool:
        obs.is_deleted = True
        obs.updated_at = datetime.utcnow()
        self.db.add(DeletionLog(entity_type="clinical_observation", entity_id=obs.id, deleted_by=deleted_by))
        self.db.commit()
        return True


class ClinicalFindingRepository:
    def __init__(self, db: DBSession):
        self.db = db

    def list_for_session(self, session_id: str) -> List[ClinicalFindingRecord]:
        return (
            self.db.query(ClinicalFindingRecord)
            .filter(ClinicalFindingRecord.session_id == session_id)
            .order_by(ClinicalFindingRecord.created_at.asc())
            .all()
        )

    def get(self, finding_id: str) -> Optional[ClinicalFindingRecord]:
        return self.db.query(ClinicalFindingRecord).filter(ClinicalFindingRecord.id == finding_id).first()

    def upsert_system_findings(
        self,
        session_id: str,
        subject_id: str,
        findings_payloads: List[Dict[str, Any]],
    ) -> List[ClinicalFindingRecord]:
        existing = {
            f.finding_key: f
            for f in self.list_for_session(session_id)
        }
        results: List[ClinicalFindingRecord] = []
        now = datetime.utcnow()
        for p in findings_payloads:
            key = p["finding_key"]
            rec = existing.get(key)
            if rec is not None:
                # Update system-calculated fields while preserving clinician review & audit trail
                for field in (
                    "recording_id", "category", "title", "severity_flag",
                    "measurement_value", "measurement_unit", "measurement_summary",
                    "reference_range", "reference_source", "applicable_population",
                    "formula", "gait_phase", "confidence", "data_quality",
                    "suggested_review_area", "system_interpretation", "provenance",
                ):
                    if field in p:
                        setattr(rec, field, p[field])
                rec.updated_at = now
                results.append(rec)
            else:
                rec = ClinicalFindingRecord(
                    id=str(uuid.uuid4()),
                    session_id=session_id,
                    subject_id=subject_id,
                    review_status="pending_review",
                    review_history=[],
                    **p,
                )
                self.db.add(rec)
                results.append(rec)
        self.db.commit()
        for r in results:
            self.db.refresh(r)
        return results

    def apply_review(
        self,
        finding: ClinicalFindingRecord,
        review_status: str,
        reviewer_id: str,
        reviewer_name: Optional[str] = None,
        clinician_interpretation: Optional[str] = None,
        clinician_notes: Optional[str] = None,
    ) -> ClinicalFindingRecord:
        now = datetime.utcnow()
        history = list(finding.review_history or [])
        history.append({
            "action": review_status,
            "reviewer_id": reviewer_id,
            "reviewer_name": reviewer_name,
            "clinician_interpretation": clinician_interpretation,
            "clinician_notes": clinician_notes,
            "timestamp": now.isoformat(),
        })
        finding.review_status = review_status
        if clinician_interpretation is not None:
            finding.clinician_interpretation = clinician_interpretation
        if clinician_notes is not None:
            finding.clinician_notes = clinician_notes
        finding.reviewed_by = reviewer_id
        finding.reviewed_by_name = reviewer_name
        finding.reviewed_at = now
        finding.review_history = history
        finding.updated_at = now
        self.db.commit()
        self.db.refresh(finding)
        return finding


class ExerciseRepository:
    def __init__(self, db: DBSession):
        self.db = db

    def list_active(
        self,
        target_body_area: Optional[str] = None,
        difficulty_level: Optional[str] = None,
    ) -> List[Exercise]:
        q = self.db.query(Exercise).filter(Exercise.is_active == True)
        if target_body_area:
            q = q.filter(Exercise.target_body_area == target_body_area)
        if difficulty_level:
            q = q.filter(Exercise.difficulty_level == difficulty_level)
        return q.order_by(Exercise.name.asc()).all()

    def get(self, exercise_id: str) -> Optional[Exercise]:
        return self.db.query(Exercise).filter(Exercise.id == exercise_id).first()

    def get_by_slug(self, slug: str) -> Optional[Exercise]:
        return self.db.query(Exercise).filter(Exercise.slug == slug).first()

    def create(self, **kwargs) -> Exercise:
        ex = Exercise(id=str(uuid.uuid4()), **kwargs)
        self.db.add(ex)
        self.db.commit()
        self.db.refresh(ex)
        return ex


class ExerciseAssignmentRepository:
    def __init__(self, db: DBSession):
        self.db = db

    def create(self, **kwargs) -> ExerciseAssignment:
        a = ExerciseAssignment(id=str(uuid.uuid4()), **kwargs)
        self.db.add(a)
        self.db.commit()
        self.db.refresh(a)
        return a

    def get(self, assignment_id: str) -> Optional[ExerciseAssignment]:
        return self.db.query(ExerciseAssignment).filter(ExerciseAssignment.id == assignment_id).first()

    def list_for_subject(self, subject_id: str) -> List[ExerciseAssignment]:
        return (
            self.db.query(ExerciseAssignment)
            .filter(ExerciseAssignment.subject_id == subject_id)
            .order_by(ExerciseAssignment.created_at.desc())
            .all()
        )

    def update(self, assignment: ExerciseAssignment, **fields) -> ExerciseAssignment:
        for k, v in fields.items():
            if hasattr(assignment, k):
                setattr(assignment, k, v)
        assignment.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(assignment)
        return assignment


class ExerciseCompletionRepository:
    def __init__(self, db: DBSession):
        self.db = db

    def create(self, **kwargs) -> ExerciseCompletion:
        c = ExerciseCompletion(id=str(uuid.uuid4()), **kwargs)
        self.db.add(c)
        self.db.commit()
        self.db.refresh(c)
        return c

    def list_for_subject(self, subject_id: str) -> List[ExerciseCompletion]:
        return (
            self.db.query(ExerciseCompletion)
            .filter(ExerciseCompletion.subject_id == subject_id)
            .order_by(ExerciseCompletion.completed_at.desc())
            .all()
        )

    def list_for_assignment(self, assignment_id: str) -> List[ExerciseCompletion]:
        return (
            self.db.query(ExerciseCompletion)
            .filter(ExerciseCompletion.assignment_id == assignment_id)
            .order_by(ExerciseCompletion.completed_at.desc())
            .all()
        )
