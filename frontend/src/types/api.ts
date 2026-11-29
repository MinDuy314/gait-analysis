// API types matching backend schemas exactly

export interface User {
  id: string
  username: string
  email?: string
  role: 'individual' | 'professional' | 'administrator'
  is_active: boolean
  created_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
  user_id: string
  username: string
  role: string
}

export interface Subject {
  id: string
  display_name?: string
  created_at: string
}

export interface Session {
  id: string
  subject_id: string
  camera_view?: string
  walking_speed_ms?: number
  walking_surface?: string
  height_m?: number
  mass_kg?: number
  created_at: string
  notes?: string
  slope_deg?: number
  walking_direction?: string
  footwear?: string
  calibration_status?: string
  session_status?: string
  assessment_mode?: 'single_view' | 'multi_view' | null
  selected_views?: CameraView[] | null
}

export type CameraView = 'front' | 'side' | 'rear'

export interface Recording {
  id: string
  session_id: string
  server_filename: string
  file_size_bytes?: number
  validation_status: 'pending' | 'passed' | 'failed'
  annotated_video_path?: string
  annotation_status?: 'pending' | 'running' | 'completed' | 'failed'
  original_filename?: string | null
  duration_seconds?: number | null
  camera_view?: CameraView | null
  recording_source?: 'upload' | 'webcam' | null
  recorded_at?: string | null
  recording_metadata?: Record<string, unknown> | null
  is_superseded?: boolean
  superseded_by_id?: string | null
  created_at: string
}

export interface RecordingUploadMetadata {
  camera_view?: CameraView
  recording_source?: 'upload' | 'webcam'
  recorded_at?: string
  recording_metadata?: Record<string, unknown>
}

export type MultiViewViewStatus = 'missing' | 'recorded' | 'processing' | 'analysed' | 'failed'

export interface MultiViewMeasurement {
  feature_name: string
  category?: string | null
  value: number | null
  unit: string
  status: string
  confidence: number | null
}

export interface MultiViewView {
  camera_view: CameraView
  selected: boolean
  status: MultiViewViewStatus
  retake_count: number
  recording: {
    id: string
    recording_source?: string | null
    original_filename?: string | null
    recorded_at?: string | null
    created_at?: string | null
    duration_seconds?: number | null
    validation_status?: string | null
    validation_message?: string | null
    quality_status?: string | null
    measurement_confidence?: number | null
    recording_metadata?: Record<string, unknown> | null
  } | null
  job: {
    id: string
    status: JobStatus
    current_stage?: string | null
    progress_pct: number
    error_message?: string | null
  } | null
  assessment: {
    assessment_id: string
    overall_status?: string | null
    analysed_camera_view?: string | null
    view_mismatch: boolean
    measurements: MultiViewMeasurement[]
    limitations: string[]
  } | null
  gait_cycle_status?: 'analysed' | 'insufficient_data' | 'not_supported_view' | null
}

export interface CombinedMeasurement {
  feature_name: string
  unit: string
  status: 'combined' | 'conflicting' | 'insufficient_data'
  value: number | null
  source_view: CameraView | null
  source_recording_id: string | null
  confidence: number | null
  eligible_views: CameraView[]
  agreement?: 'consistent' | 'single_source'
  note?: string
  per_view: { camera_view: CameraView; value: number | null; status: string; confidence: number | null }[]
}

export interface MultiViewAssessment {
  session_id: string
  subject_id: string
  subject_display_name?: string | null
  session_created_at?: string | null
  session_status?: string | null
  assessment_mode: 'single_view' | 'multi_view'
  selected_views: CameraView[]
  recording_status: 'not_applicable' | 'not_started' | 'incomplete' | 'complete'
  missing_views: CameraView[]
  views: MultiViewView[]
  unlabelled_recordings: { id: string; original_filename?: string | null }[]
  combined: {
    status: 'not_available' | 'processing' | 'partial' | 'complete'
    analysed_views: CameraView[]
    measurements: CombinedMeasurement[]
    not_combined: { feature_name: string; unit: string; reason: string }[]
    method: string
    is_3d_reconstruction: boolean
    limitations: string[]
  }
}

export type JobStatus = 'queued' | 'running' | 'completed' | 'partially_completed' | 'failed' | 'cancelled'

export interface Job {
  id: string
  session_id: string
  subject_id: string
  recording_id?: string
  status: JobStatus
  current_stage?: string
  progress_pct: number
  processed_frames?: number
  total_frames?: number
  error_message?: string
  retry_count: number
  created_at: string
  started_at?: string
  completed_at?: string
}

export interface FeatureInterpretation {
  feature_name: string
  category?: string
  value?: number | null
  unit: string
  status: 'supported' | 'limited_evidence' | 'insufficient_data' | 'not_assessable'
  rule_name?: string
  interpretation_text: string
  evidence_sources: string[]
  confidence: number
  limitations: string[]
}

export interface Assessment {
  assessment_id: string
  session_id: string
  overall_status: string
  data: {
    feature_interpretations: FeatureInterpretation[]
    grouped_measurements?: Record<string, FeatureInterpretation[]>
    reference_comparisons?: unknown[]
    bilateral_results?: unknown[]
    global_limitations?: string[]
  }
  created_at: string
}

export type ReportWorkflowStatus = 'draft' | 'pending_review' | 'approved' | 'published' | 'generated'

export interface ReportRevision {
  timestamp: string
  actor: string
  action: string
  status: string
}

export interface Report {
  id: string
  report_type: 'individual' | 'professional' | string
  title?: string | null
  subject_id: string
  session_id: string
  assessment_id?: string | null
  status: ReportWorkflowStatus
  clinician_notes?: string | null
  rehabilitation_priorities?: string[] | null
  recommendations?: string | null
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  report_data?: Record<string, any> | null
  approved_by?: string | null
  approved_at?: string | null
  published_at?: string | null
  revision_history?: ReportRevision[] | null
  generated_at: string
  updated_at?: string | null
}

export type ReliabilityStatus = 'valid' | 'low_confidence' | 'invalid' | 'unavailable' | 'pending'
export type TrendStatus = 'improved' | 'unchanged' | 'declined' | 'insufficient_data'

export interface MetricSeriesPoint {
  session_id: string
  date: string
  record_type: 'session' | 'clinical_assessment'
  value: number | null
  status: ReliabilityStatus
  confidence?: number | null
  reason?: string | null
  is_baseline: boolean
  is_latest: boolean
}

export interface MetricSummary {
  metric: string
  label: string
  unit: string
  baseline_value: number | null
  baseline_date: string | null
  latest_value: number | null
  latest_date: string | null
  previous_value: number | null
  absolute_change: number | null
  percentage_change: number | null
  change_vs_previous: number | null
  percentage_change_vs_previous: number | null
  trend: TrendStatus
  trend_explanation: string
  valid_count: number
  excluded_count: number
  series: MetricSeriesPoint[]
}

export interface TimelineMetricValue {
  value: number | null
  unit: string
  status: ReliabilityStatus
  confidence?: number | null
  reason?: string | null
}

export interface TimelineItem {
  index: number
  session_id: string
  assessment_id?: string | null
  approval_status?: string | null
  record_type: 'session' | 'clinical_assessment'
  date: string
  camera_view?: string | null
  calibration_status?: string | null
  analysis_status: string
  quality_status: ReliabilityStatus
  recording_count: number
  recording_ids: string[]
  notes?: string | null
  walking_speed: TimelineMetricValue
  cadence: TimelineMetricValue
}

export interface LongitudinalProgress {
  subject_id: string
  subject_name?: string | null
  total_sessions: number
  valid_sessions_count: number
  unavailable_or_unreliable_count: number
  quality_counts: Record<ReliabilityStatus, number>
  period_start: string | null
  period_end: string | null
  walking_speed: MetricSummary
  cadence: MetricSummary
  metrics?: Record<string, MetricSummary>
  progress_observations?: {
    improving: Array<{ metric: string; label: string; unit: string; baseline_value: number | null; latest_value: number | null; absolute_change: number | null; percentage_change: number | null; trend_explanation: string }>
    deteriorating: Array<{ metric: string; label: string; unit: string; baseline_value: number | null; latest_value: number | null; absolute_change: number | null; percentage_change: number | null; trend_explanation: string }>
    no_meaningful_change: Array<{ metric: string; label: string; unit: string; baseline_value: number | null; latest_value: number | null; absolute_change: number | null; percentage_change: number | null; trend_explanation: string }>
    insufficient_data: Array<{ metric: string; label: string; unit: string; baseline_value: number | null; latest_value: number | null; absolute_change: number | null; percentage_change: number | null; trend_explanation: string }>
  }
  methodology_changes?: string[]
  timeline: TimelineItem[]
}

export interface SessionComparisonResponse {
  subject_id: string
  session_1: string
  session_2: string
  comparability: string
  comparability_limitations: string[]
  measurement_changes: Array<{
    feature_name: string
    category?: string | null
    unit: string
    session_1_value: number
    session_2_value: number
    delta: number
    percent_change: number | null
  }>
  gait_phase_comparison?: Array<{
    metric: string
    side?: string | null
    unit: string
    session_1_value: number
    session_2_value: number
    delta: number
    percent_change: number | null
  }>
  clinical_findings_comparison?: Array<{
    finding_key: string
    title: string
    session_1_severity: string
    session_2_severity: string
    session_1_review_status?: string | null
    session_2_review_status?: string | null
    changed: boolean
  }>
  session_1_recordings?: Array<{ id: string; camera_view?: string | null }>
  session_2_recordings?: Array<{ id: string; camera_view?: string | null }>
}

export interface Paginated<T> {
  items: T[]
  total: number
  skip: number
  limit: number
}

export type PoseModel = 'yolo' | 'mediapipe'

export interface AnalysisRequest {
  recording_id?: string
  camera_view?: CameraView
  pose_model: PoseModel
}

// ─── Gait-cycle analysis (Feature 02) ────────────────────────────────────
export interface GaitCycleEvent {
  event_type: 'initial_contact' | 'toe_off'
  side: 'left' | 'right'
  frame_index: number
  timestamp_s: number
  confidence: number
  low_confidence: boolean
  landmark: string
}

export interface GaitSubPhase {
  name: string
  start_pct: number | null
  end_pct: number | null
  duration_s: number | null
  available: boolean
  reason?: string | null
}

export interface GaitCycleRecord {
  cycle_id: string
  side: 'left' | 'right'
  status: 'valid' | 'low_confidence' | 'incomplete' | 'implausible'
  included_in_aggregate: boolean
  reasons: string[]
  start_s: number
  end_s: number | null
  duration_s: number | null
  toe_off_s: number | null
  stance_s: number | null
  swing_s: number | null
  stance_pct: number | null
  swing_pct: number | null
  double_support_s: number | null
  double_support_pct: number | null
  min_event_confidence: number | null
  subphases: GaitSubPhase[]
}

export interface GaitMetricSummary {
  name: string
  unit: string
  side: 'left' | 'right' | null
  value: number | null
  sd: number | null
  n_cycles: number
  status: 'estimated' | 'low_confidence' | 'unavailable'
  measurement_type: string
  note?: string | null
}

export interface GaitCycleAnalysisData {
  method_version: string
  method: string
  status: 'analysed' | 'insufficient_data' | 'not_supported_view'
  camera_view: string
  walking_direction?: string | null
  direction_source?: string | null
  fps?: number | null
  duration_s?: number | null
  landmarks_used: Record<string, string>
  events: GaitCycleEvent[]
  cycles: GaitCycleRecord[]
  phase_metrics: GaitMetricSummary[]
  cadence: GaitMetricSummary | null
  subphase_summary: Record<'left' | 'right', GaitSubPhase[]>
  counts: Record<string, number>
  warnings: string[]
  thresholds: Record<string, number>
}

export interface GaitCycleAnalysisResponse {
  id: string
  session_id: string
  recording_id: string | null
  camera_view: string | null
  recording_camera_view?: string | null
  status: GaitCycleAnalysisData['status']
  method_version: string
  created_at: string
  updated_at?: string | null
  analysis: GaitCycleAnalysisData
}


// ─── Feature 03: Interactive Annotated Video & Observations ─────────────────
export interface OverlayJointAngles {
  hip: number | null
  knee: number | null
  ankle: number | null
}

export interface OverlayFrame {
  frame_index: number
  timestamp_s: number
  pose_quality: 'good' | 'low_confidence' | 'missing' | string
  landmarks: Record<string, [number, number, number]>
  angles: {
    left: OverlayJointAngles
    right: OverlayJointAngles
  }
  phases: {
    left: 'stance' | 'swing' | 'unavailable' | string
    right: 'stance' | 'swing' | 'unavailable' | string
    left_subphase: string | null
    right_subphase: string | null
  }
}

export interface OverlayTimeline {
  status: string
  events: Array<{
    event_type: string
    side: 'left' | 'right'
    frame_index: number
    timestamp_s: number
    confidence: number
    low_confidence?: boolean
  }>
  cycles: Array<{
    cycle_index: number
    side: 'left' | 'right'
    status: string
    ic_time_s: number
    to_time_s: number | null
    next_ic_time_s: number
    stance_pct: number | null
    swing_pct: number | null
  }>
  phase_metrics: Array<{
    name: string
    side?: string | null
    value: number | null
    unit: string
  }>
  warnings: string[]
}

export interface OverlayDataResponse {
  schema_version: string
  is_estimated: boolean
  has_frame_poses: boolean
  recording_id: string
  session_id: string
  camera_view: string
  fps: number | null
  width: number | null
  height: number | null
  duration_s: number | null
  pose_model?: string | null
  pose_model_version?: string | null
  angle_conventions: Record<string, string>
  frames: OverlayFrame[]
  timeline: OverlayTimeline
}

export interface ClinicalObservation {
  id: string
  session_id: string
  recording_id: string
  subject_id: string
  timestamp_s: number
  gait_phase?: string | null
  leg?: string | null
  observation_text: string
  clinician_id: string
  clinician_name?: string | null
  created_at: string
  updated_at?: string | null
}

export interface ClinicalObservationCreate {
  timestamp_s: number
  gait_phase?: string | null
  leg?: string | null
  observation_text: string
}

export interface ClinicalObservationUpdate {
  timestamp_s?: number
  gait_phase?: string | null
  leg?: string | null
  observation_text?: string
}


// ─── Feature 04: Clinical Interpretation Engine ───────────────────────────
export interface ClinicalFinding {
  id: string
  session_id: string
  subject_id: string
  recording_id?: string | null
  finding_key: string
  category: string
  title: string
  severity_flag: 'within_reference' | 'review_recommended' | 'low_confidence' | 'unavailable' | string
  measurement_value?: number | null
  measurement_unit?: string | null
  measurement_summary: string
  reference_range?: string | null
  reference_source?: string | null
  applicable_population?: string | null
  formula?: string | null
  gait_phase?: string | null
  confidence?: number | null
  data_quality: 'good' | 'low_confidence' | 'unavailable' | string
  suggested_review_area?: string | null
  system_interpretation: string
  clinician_interpretation?: string | null
  clinician_notes?: string | null
  review_status: 'pending_review' | 'confirmed' | 'dismissed' | 'flagged_for_assessment' | string
  reviewed_by?: string | null
  reviewed_by_name?: string | null
  reviewed_at?: string | null
  review_history?: Array<{
    action: string
    reviewer_id: string
    reviewer_name?: string | null
    clinician_interpretation?: string | null
    clinician_notes?: string | null
    timestamp: string
  }> | null
  provenance?: Record<string, unknown> | null
  created_at: string
  updated_at?: string | null
}

export interface FindingReviewPayload {
  review_status: 'pending_review' | 'confirmed' | 'dismissed' | 'flagged_for_assessment'
  clinician_interpretation?: string | null
  clinician_notes?: string | null
}

export interface SessionInterpretationsResponse {
  session_id: string
  engine_version: string
  summary: {
    total: number
    confirmed: number
    pending_review: number
    dismissed: number
    flagged_for_assessment: number
    review_recommended: number
    unavailable: number
  }
  findings: ClinicalFinding[]
  grouped: Record<string, ClinicalFinding[]>
}


// ─── Feature 06: Exercise Recommendations & Adherence ─────────────────────
export interface Exercise {
  id: string
  slug: string
  name: string
  description: string
  target_body_area: string
  rehabilitation_objective: string
  difficulty_level: 'beginner' | 'intermediate' | 'advanced' | string
  instructions: string[]
  demo_video_url?: string | null
  recommended_reps?: number | null
  recommended_sets?: number | null
  recommended_duration_s?: number | null
  contraindications: string[]
  relevant_finding_keys: string[]
}

export interface ExerciseSuggestion {
  exercise: Exercise
  matched_finding_id: string
  matched_finding_key: string
  matched_finding_title: string
  rationale: string
  contraindications: string[]
  is_suggestion_only: boolean
}

export interface ExerciseSuggestionsResponse {
  session_id: string
  requires_clinical_review: boolean
  safety_notice: string
  suggestions: ExerciseSuggestion[]
}

export interface ExerciseAssignment {
  id: string
  subject_id: string
  session_id?: string | null
  finding_id?: string | null
  exercise_id: string
  exercise?: Exercise | null
  status: 'active' | 'discontinued' | 'completed' | string
  sets?: number | null
  reps?: number | null
  duration_s?: number | null
  frequency_per_week: number
  custom_instructions?: string | null
  start_date?: string | null
  end_date?: string | null
  approved_by: string
  approved_by_name?: string | null
  approved_at: string
  discontinued_at?: string | null
  discontinued_reason?: string | null
  completion_counts: {
    completed: number
    partially_completed: number
    missed: number
  }
  created_at?: string | null
}

export interface ExerciseAdherenceResponse {
  subject_id: string
  total_assignments: number
  active_assignments: number
  completed_count: number
  partially_completed_count: number
  missed_count: number
  completion_rate_pct: number | null
  pain_alerts_count: number
  disclaimer: string
  history: Array<{
    id: string
    assignment_id: string
    exercise_id: string
    exercise_name?: string | null
    completion_status: 'completed' | 'partially_completed' | 'missed' | string
    completed_at?: string | null
    actual_sets?: number | null
    actual_reps?: number | null
    patient_feedback?: string | null
    pain_or_discomfort: boolean
  }>
}
