from typing import Any, Dict, Generic, List, Optional, TypeVar
from pydantic import BaseModel, ConfigDict
from datetime import datetime

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    skip: int
    limit: int


class SubjectResponse(BaseModel):
    id: str
    display_name: Optional[str] = None
    default_diagnosis: Optional[str] = None
    default_assistive_device: Optional[str] = None
    default_height_m: Optional[float] = None
    default_leg_length_m: Optional[float] = None
    created_at: datetime
    model_config = {"from_attributes": True}


class SessionResponse(BaseModel):
    id: str
    subject_id: str
    camera_view: Optional[str] = None
    walking_speed_ms: Optional[float] = None
    walking_surface: Optional[str] = None
    height_m: Optional[float] = None
    leg_length_m: Optional[float] = None
    mass_kg: Optional[float] = None
    diagnosis: Optional[str] = None
    assistive_device: Optional[str] = None
    clinical_concern: Optional[str] = None
    session_status: Optional[str] = "active"
    summary: Optional[str] = None
    notes: Optional[str] = None
    assessment_mode: Optional[str] = None
    selected_views: Optional[List[str]] = None
    created_at: datetime
    model_config = {"from_attributes": True}


class RecordingResponse(BaseModel):
    id: str
    session_id: str
    server_filename: str
    file_size_bytes: Optional[int] = None
    validation_status: str
    annotated_video_path: Optional[str] = None
    annotation_status: Optional[str] = None
    quality_status: Optional[str] = None
    measurement_confidence: Optional[float] = None
    analysis_warnings: Optional[List[str]] = None
    original_filename: Optional[str] = None
    validation_message: Optional[str] = None
    duration_seconds: Optional[float] = None
    fps: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    camera_view: Optional[str] = None
    recording_source: Optional[str] = None
    recorded_at: Optional[datetime] = None
    recording_metadata: Optional[dict] = None
    is_superseded: Optional[bool] = False
    superseded_at: Optional[datetime] = None
    superseded_by_id: Optional[str] = None
    created_at: datetime
    model_config = {"from_attributes": True}


class JobResponse(BaseModel):
    id: str
    session_id: str
    subject_id: str
    recording_id: Optional[str] = None
    status: str
    current_stage: Optional[str] = None
    progress_pct: float = 0.0
    processed_frames: int = 0
    total_frames: int = 0
    error_message: Optional[str] = None
    retry_count: int = 0
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    model_config = {"from_attributes": True}


class ReportResponse(BaseModel):
    id: str
    report_type: str
    title: Optional[str] = None
    subject_id: str
    session_id: str
    assessment_id: Optional[str] = None
    status: str
    clinician_notes: Optional[str] = None
    rehabilitation_priorities: Optional[List[str]] = None
    recommendations: Optional[str] = None
    report_data: Optional[dict] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    revision_history: Optional[List[dict]] = None
    generated_at: datetime
    updated_at: Optional[datetime] = None
    model_config = {"from_attributes": True}


class ClinicalObservationResponse(BaseModel):
    id: str
    session_id: str
    recording_id: str
    subject_id: str
    timestamp_s: float
    gait_phase: Optional[str] = None
    leg: Optional[str] = None
    observation_text: str
    clinician_id: str
    clinician_name: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ClinicalFindingResponse(BaseModel):
    id: str
    session_id: str
    subject_id: str
    recording_id: Optional[str] = None
    finding_key: str
    category: str
    title: str
    severity_flag: str
    measurement_value: Optional[float] = None
    measurement_unit: Optional[str] = None
    measurement_summary: str
    reference_range: Optional[str] = None
    reference_source: Optional[str] = None
    applicable_population: Optional[str] = None
    formula: Optional[str] = None
    gait_phase: Optional[str] = None
    confidence: Optional[float] = None
    data_quality: str
    suggested_review_area: Optional[str] = None
    system_interpretation: str
    clinician_interpretation: Optional[str] = None
    clinician_notes: Optional[str] = None
    review_status: str
    reviewed_by: Optional[str] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    review_history: Optional[List[Dict[str, Any]]] = None
    provenance: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
