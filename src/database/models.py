import uuid
from datetime import datetime
from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, JSON
)
from sqlalchemy.orm import relationship
from src.database.database import Base


def _uuid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=_uuid)
    username = Column(String, unique=True, nullable=False, index=True)
    email = Column(String, unique=True, nullable=True)
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="individual")  # individual, professional, administrator
    organization_id = Column(String, nullable=True, default="default_org")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Subject(Base):
    __tablename__ = "subjects"
    id = Column(String, primary_key=True, default=_uuid)
    display_name = Column(String, nullable=True)
    default_diagnosis = Column(String, nullable=True)
    default_assistive_device = Column(String, nullable=True)
    default_height_m = Column(Float, nullable=True)
    default_leg_length_m = Column(Float, nullable=True)
    owner_id = Column(String, ForeignKey("users.id"), nullable=True)
    organization_id = Column(String, nullable=True, default="default_org")
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    sessions = relationship("Session", back_populates="subject")


class Session(Base):
    __tablename__ = "sessions"
    id = Column(String, primary_key=True, default=_uuid)
    subject_id = Column(String, ForeignKey("subjects.id"), nullable=False, index=True)
    walking_speed_ms = Column(Float, nullable=True)
    walking_surface = Column(String, nullable=True)
    slope_deg = Column(Float, nullable=True)
    walking_direction = Column(String, nullable=True)
    footwear = Column(String, nullable=True)
    camera_view = Column(String, nullable=True)
    calibration_status = Column(String, nullable=True)
    height_m = Column(Float, nullable=True)
    leg_length_m = Column(Float, nullable=True)
    mass_kg = Column(Float, nullable=True)
    diagnosis = Column(String, nullable=True)
    assistive_device = Column(String, nullable=True)
    clinical_concern = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    session_status = Column(String, nullable=True, default="active")
    summary = Column(Text, nullable=True)
    # Multi-view assessment (Feature 01). Null for legacy single-view sessions.
    assessment_mode = Column(String, nullable=True)  # single_view | multi_view
    selected_views = Column(JSON, nullable=True)  # e.g. ["front", "side", "rear"]
    client_request_id = Column(String, nullable=True, index=True)  # idempotency key for session creation
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    subject = relationship("Subject", back_populates="sessions")
    recordings = relationship("Recording", back_populates="session")
    jobs = relationship("AnalysisJob", back_populates="session")


class Recording(Base):
    __tablename__ = "recordings"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, index=True)
    original_filename = Column(String, nullable=True)
    server_filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_size_bytes = Column(Integer, nullable=True)
    mime_type = Column(String, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    fps = Column(Float, nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    validation_status = Column(String, default="pending")
    validation_message = Column(Text, nullable=True)
    annotated_video_path = Column(String, nullable=True)
    annotation_status = Column(String, nullable=True, default="pending")
    overlay_data_path = Column(String, nullable=True)
    quality_status = Column(String, nullable=True)  # valid, low_confidence, invalid, unavailable, pending
    measurement_confidence = Column(Float, nullable=True)
    analysis_warnings = Column(JSON, nullable=True)
    # Multi-view assessment (Feature 01). Null camera_view = legacy single-view upload.
    camera_view = Column(String, nullable=True)  # front | side | rear
    recording_source = Column(String, nullable=True, default="upload")  # upload | webcam
    recorded_at = Column(DateTime, nullable=True)  # client capture timestamp (UTC)
    recording_metadata = Column(JSON, nullable=True)  # client-reported capture metadata (not measurements)
    is_superseded = Column(Boolean, default=False)  # True once replaced by a retake of the same view
    superseded_at = Column(DateTime, nullable=True)
    superseded_by_id = Column(String, nullable=True)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    session = relationship("Session", back_populates="recordings")


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, index=True)
    recording_id = Column(String, ForeignKey("recordings.id"), nullable=True)
    subject_id = Column(String, nullable=False)
    status = Column(String, default="queued")  # queued, running, completed, partially_completed, failed, cancelled
    current_stage = Column(String, nullable=True)
    progress_pct = Column(Float, default=0.0)
    processed_frames = Column(Integer, default=0)
    total_frames = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    pose_model = Column(String, nullable=True)
    pose_model_version = Column(String, nullable=True)
    config_version = Column(String, nullable=True)
    processing_device = Column(String, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    result_data = Column(JSON, nullable=True)
    session = relationship("Session", back_populates="jobs")


class AssessmentRecord(Base):
    __tablename__ = "assessments"
    id = Column(String, primary_key=True, default=_uuid)
    subject_id = Column(String, nullable=False, index=True)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, index=True)
    recording_id = Column(String, ForeignKey("recordings.id"), nullable=True)
    job_id = Column(String, ForeignKey("analysis_jobs.id"), nullable=True)
    clinician_id = Column(String, nullable=True)
    assessment_data = Column(JSON, nullable=False)
    overall_status = Column(String, nullable=True)
    pose_model = Column(String, nullable=True)
    rule_version = Column(String, nullable=True)
    clinical_interpretation = Column(Text, nullable=True)
    clinical_notes = Column(Text, nullable=True)
    approval_status = Column(String, nullable=True, default="pending_review")  # pending_review, approved
    approved_by = Column(String, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class GaitCycleAnalysisRecord(Base):
    """Per-recording gait-cycle analysis (Feature 02). Estimated values from 2D video."""
    __tablename__ = "gait_cycle_analyses"
    id = Column(String, primary_key=True, default=_uuid)
    subject_id = Column(String, nullable=False, index=True)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, index=True)
    recording_id = Column(String, ForeignKey("recordings.id"), nullable=True, index=True)
    job_id = Column(String, ForeignKey("analysis_jobs.id"), nullable=True)
    camera_view = Column(String, nullable=True)
    status = Column(String, nullable=False)  # analysed | insufficient_data | not_supported_view
    method_version = Column(String, nullable=False)
    analysis_data = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class BaselineRecord(Base):
    __tablename__ = "baselines"
    id = Column(String, primary_key=True, default=_uuid)
    subject_id = Column(String, nullable=False, index=True)
    version = Column(Integer, default=1)
    is_current = Column(Boolean, default=True)
    baseline_data = Column(JSON, nullable=False)
    n_sessions = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class ProgressRecord(Base):
    __tablename__ = "progress_records"
    id = Column(String, primary_key=True, default=_uuid)
    subject_id = Column(String, nullable=False, index=True)
    current_session_id = Column(String, nullable=False)
    comparison_type = Column(String, nullable=False)
    comparison_session_id = Column(String, nullable=True)
    baseline_id = Column(String, nullable=True)
    progress_data = Column(JSON, nullable=False)
    overall_category = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReportRecord(Base):
    __tablename__ = "reports"
    id = Column(String, primary_key=True, default=_uuid)
    subject_id = Column(String, nullable=False, index=True)
    session_id = Column(String, nullable=False, index=True)
    report_type = Column(String, nullable=False)  # individual, professional
    title = Column(String, nullable=True)
    assessment_id = Column(String, nullable=True)
    file_path = Column(String, nullable=True)
    status = Column(String, default="draft")  # draft, pending_review, approved, published (legacy: generated)
    clinician_notes = Column(Text, nullable=True)
    rehabilitation_priorities = Column(JSON, nullable=True)
    recommendations = Column(Text, nullable=True)
    report_data = Column(JSON, nullable=True)
    approved_by = Column(String, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    published_at = Column(DateTime, nullable=True)
    revision_history = Column(JSON, nullable=True)
    generated_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted = Column(Boolean, default=False)
    provenance = Column(JSON, nullable=True)


class DeletionLog(Base):
    __tablename__ = "deletion_logs"
    id = Column(String, primary_key=True, default=_uuid)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)
    deleted_by = Column(String, nullable=True)
    reason = Column(String, nullable=True)
    deleted_at = Column(DateTime, default=datetime.utcnow)


class ClinicalObservation(Base):
    """Timestamped clinician observation linked to a recording & session (Feature 03)."""
    __tablename__ = "clinical_observations"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, index=True)
    recording_id = Column(String, ForeignKey("recordings.id"), nullable=False, index=True)
    subject_id = Column(String, nullable=False, index=True)
    timestamp_s = Column(Float, nullable=False)
    gait_phase = Column(String, nullable=True)
    leg = Column(String, nullable=True)
    observation_text = Column(Text, nullable=False)
    clinician_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    clinician_name = Column(String, nullable=True)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ClinicalFindingRecord(Base):
    """Structured clinical interpretation finding with clinician review audit trail (Feature 04)."""
    __tablename__ = "clinical_findings"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, index=True)
    subject_id = Column(String, nullable=False, index=True)
    recording_id = Column(String, ForeignKey("recordings.id"), nullable=True, index=True)
    finding_key = Column(String, nullable=False, index=True)
    category = Column(String, nullable=False)
    title = Column(String, nullable=False)
    severity_flag = Column(String, nullable=False)  # within_reference | review_recommended | low_confidence | unavailable
    measurement_value = Column(Float, nullable=True)
    measurement_unit = Column(String, nullable=True)
    measurement_summary = Column(Text, nullable=False)
    reference_range = Column(String, nullable=True)
    reference_source = Column(String, nullable=True)
    applicable_population = Column(String, nullable=True)
    formula = Column(Text, nullable=True)
    gait_phase = Column(String, nullable=True)
    confidence = Column(Float, nullable=True)
    data_quality = Column(String, nullable=False)  # good | low_confidence | unavailable
    suggested_review_area = Column(Text, nullable=True)
    system_interpretation = Column(Text, nullable=False)
    clinician_interpretation = Column(Text, nullable=True)
    clinician_notes = Column(Text, nullable=True)
    review_status = Column(String, default="pending_review")  # pending_review | confirmed | dismissed | flagged_for_assessment
    reviewed_by = Column(String, nullable=True)
    reviewed_by_name = Column(String, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    review_history = Column(JSON, nullable=True)
    provenance = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Exercise(Base):
    """Structured rehabilitation exercise in the library (Feature 06)."""
    __tablename__ = "exercises"
    id = Column(String, primary_key=True, default=_uuid)
    slug = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    target_body_area = Column(String, nullable=False)
    rehabilitation_objective = Column(Text, nullable=False)
    difficulty_level = Column(String, default="beginner")  # beginner | intermediate | advanced
    instructions = Column(JSON, nullable=False)
    demo_video_url = Column(String, nullable=True)
    recommended_reps = Column(Integer, nullable=True)
    recommended_sets = Column(Integer, nullable=True)
    recommended_duration_s = Column(Integer, nullable=True)
    contraindications = Column(JSON, nullable=True)
    relevant_finding_keys = Column(JSON, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ExerciseAssignment(Base):
    """Clinician-approved exercise assignment for a patient (Feature 06)."""
    __tablename__ = "exercise_assignments"
    id = Column(String, primary_key=True, default=_uuid)
    subject_id = Column(String, ForeignKey("subjects.id"), nullable=False, index=True)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=True, index=True)
    finding_id = Column(String, ForeignKey("clinical_findings.id"), nullable=True)
    exercise_id = Column(String, ForeignKey("exercises.id"), nullable=False, index=True)
    status = Column(String, default="active")  # active | discontinued | completed
    sets = Column(Integer, nullable=True)
    reps = Column(Integer, nullable=True)
    duration_s = Column(Integer, nullable=True)
    frequency_per_week = Column(Integer, default=3)
    custom_instructions = Column(Text, nullable=True)
    start_date = Column(String, nullable=True)
    end_date = Column(String, nullable=True)
    approved_by = Column(String, ForeignKey("users.id"), nullable=False)
    approved_by_name = Column(String, nullable=True)
    approved_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    discontinued_at = Column(DateTime, nullable=True)
    discontinued_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ExerciseCompletion(Base):
    """Patient adherence / completion log (Feature 06)."""
    __tablename__ = "exercise_completions"
    id = Column(String, primary_key=True, default=_uuid)
    assignment_id = Column(String, ForeignKey("exercise_assignments.id"), nullable=False, index=True)
    exercise_id = Column(String, ForeignKey("exercises.id"), nullable=False, index=True)
    subject_id = Column(String, ForeignKey("subjects.id"), nullable=False, index=True)
    completion_status = Column(String, nullable=False)  # completed | partially_completed | missed
    completed_at = Column(DateTime, default=datetime.utcnow)
    actual_sets = Column(Integer, nullable=True)
    actual_reps = Column(Integer, nullable=True)
    patient_feedback = Column(Text, nullable=True)
    pain_or_discomfort = Column(Boolean, default=False)
    recorded_by = Column(String, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
