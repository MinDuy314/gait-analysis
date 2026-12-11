from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

# Camera views supported by multi-view assessment (Feature 01).
CAMERA_VIEWS = ("front", "side", "rear")


def _normalize_views(views: Optional[List[str]]) -> Optional[List[str]]:
    if views is None:
        return None
    cleaned: List[str] = []
    for v in views:
        v_norm = (v or "").strip().lower()
        if v_norm not in CAMERA_VIEWS:
            raise PydanticCustomError(
                "camera_view", "Unsupported camera view. Allowed: front, side, rear"
            )
        if v_norm not in cleaned:
            cleaned.append(v_norm)
    if not cleaned:
        raise PydanticCustomError("camera_view", "At least one camera view must be selected")
    # Keep a stable clinical ordering regardless of selection order.
    return [v for v in CAMERA_VIEWS if v in cleaned]


class SubjectCreate(BaseModel):
    display_name: Optional[str] = None
    default_diagnosis: Optional[str] = None
    default_assistive_device: Optional[str] = None
    default_height_m: Optional[float] = Field(default=None, gt=0.3, lt=2.6)
    default_leg_length_m: Optional[float] = Field(default=None, gt=0.1, lt=1.6)


class SubjectUpdate(BaseModel):
    display_name: Optional[str] = None
    default_diagnosis: Optional[str] = None
    default_assistive_device: Optional[str] = None
    default_height_m: Optional[float] = Field(default=None, gt=0.3, lt=2.6)
    default_leg_length_m: Optional[float] = Field(default=None, gt=0.1, lt=1.6)


class SessionCreate(BaseModel):
    walking_speed_ms: Optional[float] = None
    walking_surface: Optional[str] = None
    slope_deg: Optional[float] = None
    walking_direction: Optional[str] = None
    footwear: Optional[str] = None
    camera_view: Optional[str] = None
    calibration_status: Optional[str] = None
    height_m: Optional[float] = Field(default=None, gt=0.3, lt=2.6)
    leg_length_m: Optional[float] = Field(default=None, gt=0.1, lt=1.6)
    mass_kg: Optional[float] = None
    diagnosis: Optional[str] = None
    assistive_device: Optional[str] = None
    clinical_concern: Optional[str] = None
    notes: Optional[str] = None
    assessment_mode: Optional[str] = None  # single_view | multi_view
    selected_views: Optional[List[str]] = None
    client_request_id: Optional[str] = None  # idempotency key; repeated submits return the same session

    @field_validator("selected_views")
    @classmethod
    def _validate_views(cls, v):
        return _normalize_views(v)

    @field_validator("assessment_mode")
    @classmethod
    def _validate_mode(cls, v):
        if v is not None and v not in ("single_view", "multi_view"):
            raise PydanticCustomError("assessment_mode", "assessment_mode must be 'single_view' or 'multi_view'")
        return v


class SessionViewsUpdate(BaseModel):
    selected_views: List[str]

    @field_validator("selected_views")
    @classmethod
    def _validate_views(cls, v):
        return _normalize_views(v)


class AnalysisRequest(BaseModel):
    recording_id: Optional[str] = None
    # When omitted, the recording's labelled camera view is used, falling back to "side".
    camera_view: Optional[str] = None
    pose_model: str = "yolo"  # yolo | mediapipe (mediapipe tracks heel and toe)

    @field_validator("pose_model")
    @classmethod
    def _validate_pose_model(cls, v):
        v = (v or "yolo").strip().lower()
        if v not in ("yolo", "mediapipe", "synthetic"):  # synthetic = test/demo generator
            raise PydanticCustomError("pose_model", "pose_model must be 'yolo' or 'mediapipe'")
        return v


class ReportRequest(BaseModel):
    report_type: str = "individual"  # "individual", "professional", or "clinical_actionable"
    title: Optional[str] = None
    clinician_notes: Optional[str] = None
    rehabilitation_priorities: Optional[list[str]] = None
    recommendations: Optional[str] = None
    use_llm: Optional[bool] = None


class ReportUpdateRequest(BaseModel):
    title: Optional[str] = None
    clinician_notes: Optional[str] = None
    rehabilitation_priorities: Optional[list[str]] = None
    recommendations: Optional[str] = None
    status: Optional[str] = None  # "draft" or "pending_review"


class AssessmentUpdateRequest(BaseModel):
    clinical_interpretation: Optional[str] = None
    clinical_notes: Optional[str] = None
    approval_status: Optional[str] = None  # "pending_review" or "approved"


class CompareSessionsRequest(BaseModel):
    session_id_1: str
    session_id_2: str


ALLOWED_OBSERVATION_PHASES = {
    "stance", "swing", "double_support", "initial_contact", "loading_response",
    "midstance", "terminal_stance", "pre_swing", "initial_swing", "midswing",
    "terminal_swing", "unspecified",
}
ALLOWED_OBSERVATION_LEGS = {"left", "right", "bilateral", "none"}


class ClinicalObservationCreate(BaseModel):
    timestamp_s: float = Field(..., ge=0.0)
    gait_phase: Optional[str] = None
    leg: Optional[str] = None
    observation_text: str = Field(..., min_length=1, max_length=2000)

    @field_validator("gait_phase")
    @classmethod
    def _validate_phase(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        val = v.strip().lower()
        if val not in ALLOWED_OBSERVATION_PHASES:
            raise ValueError(f"Unsupported gait_phase: {v}")
        return val

    @field_validator("leg")
    @classmethod
    def _validate_leg(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        val = v.strip().lower()
        if val not in ALLOWED_OBSERVATION_LEGS:
            raise ValueError(f"Unsupported leg: {v}")
        return val

    @field_validator("observation_text")
    @classmethod
    def _validate_text(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("observation_text cannot be blank")
        return s


class ClinicalObservationUpdate(BaseModel):
    timestamp_s: Optional[float] = Field(None, ge=0.0)
    gait_phase: Optional[str] = None
    leg: Optional[str] = None
    observation_text: Optional[str] = Field(None, min_length=1, max_length=2000)

    @field_validator("gait_phase")
    @classmethod
    def _validate_phase(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        val = v.strip().lower()
        if val not in ALLOWED_OBSERVATION_PHASES:
            raise ValueError(f"Unsupported gait_phase: {v}")
        return val

    @field_validator("leg")
    @classmethod
    def _validate_leg(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        val = v.strip().lower()
        if val not in ALLOWED_OBSERVATION_LEGS:
            raise ValueError(f"Unsupported leg: {v}")
        return val

    @field_validator("observation_text")
    @classmethod
    def _validate_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        if not s:
            raise ValueError("observation_text cannot be blank")
        return s


ALLOWED_FINDING_REVIEW_STATUSES = {
    "pending_review",
    "confirmed",
    "dismissed",
    "flagged_for_assessment",
}


class FindingReviewRequest(BaseModel):
    review_status: str
    clinician_interpretation: Optional[str] = Field(None, max_length=4000)
    clinician_notes: Optional[str] = Field(None, max_length=4000)

    @field_validator("review_status")
    @classmethod
    def _validate_review_status(cls, v: str) -> str:
        val = (v or "").strip().lower()
        if val not in ALLOWED_FINDING_REVIEW_STATUSES:
            raise ValueError(f"Unsupported review_status: {v}")
        return val


class ExerciseCreate(BaseModel):
    slug: str = Field(..., min_length=2, max_length=100)
    name: str = Field(..., min_length=2, max_length=200)
    description: str = Field(..., min_length=2, max_length=2000)
    target_body_area: str = Field(..., min_length=2, max_length=100)
    rehabilitation_objective: str = Field(..., min_length=2, max_length=1000)
    difficulty_level: str = "beginner"
    instructions: List[str] = Field(..., min_length=1)
    demo_video_url: Optional[str] = None
    recommended_reps: Optional[int] = Field(None, ge=1, le=500)
    recommended_sets: Optional[int] = Field(None, ge=1, le=50)
    recommended_duration_s: Optional[int] = Field(None, ge=1, le=7200)
    contraindications: Optional[List[str]] = None
    relevant_finding_keys: Optional[List[str]] = None

    @field_validator("difficulty_level")
    @classmethod
    def _validate_difficulty(cls, v: str) -> str:
        val = (v or "").strip().lower()
        if val not in {"beginner", "intermediate", "advanced"}:
            raise ValueError(f"Unsupported difficulty_level: {v}")
        return val


class ExerciseAssignmentCreate(BaseModel):
    exercise_id: str
    session_id: Optional[str] = None
    finding_id: Optional[str] = None
    sets: Optional[int] = Field(None, ge=1, le=50)
    reps: Optional[int] = Field(None, ge=1, le=500)
    duration_s: Optional[int] = Field(None, ge=1, le=7200)
    frequency_per_week: int = Field(3, ge=1, le=21)
    custom_instructions: Optional[str] = Field(None, max_length=2000)
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class ExerciseAssignmentUpdate(BaseModel):
    status: Optional[str] = None
    sets: Optional[int] = Field(None, ge=1, le=50)
    reps: Optional[int] = Field(None, ge=1, le=500)
    duration_s: Optional[int] = Field(None, ge=1, le=7200)
    frequency_per_week: Optional[int] = Field(None, ge=1, le=21)
    custom_instructions: Optional[str] = Field(None, max_length=2000)
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    discontinued_reason: Optional[str] = Field(None, max_length=500)

    @field_validator("status")
    @classmethod
    def _validate_status(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip().lower()
        if val not in {"active", "discontinued", "completed"}:
            raise ValueError(f"Unsupported assignment status: {v}")
        return val


class ExerciseCompletionCreate(BaseModel):
    completion_status: str
    actual_sets: Optional[int] = Field(None, ge=0, le=50)
    actual_reps: Optional[int] = Field(None, ge=0, le=500)
    patient_feedback: Optional[str] = Field(None, max_length=2000)
    pain_or_discomfort: bool = False

    @field_validator("completion_status")
    @classmethod
    def _validate_completion_status(cls, v: str) -> str:
        val = (v or "").strip().lower()
        if val not in {"completed", "partially_completed", "missed"}:
            raise ValueError(f"Unsupported completion_status: {v}")
        return val
