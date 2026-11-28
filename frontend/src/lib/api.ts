import api from '@/lib/api-client'
import type {
  TokenResponse, User, Subject, Session, Recording,
  Job, Assessment, Report, Paginated, AnalysisRequest, LongitudinalProgress,
  CameraView, RecordingUploadMetadata, MultiViewAssessment, GaitCycleAnalysisResponse,
  OverlayDataResponse, ClinicalObservation, ClinicalObservationCreate, ClinicalObservationUpdate,
  SessionInterpretationsResponse, ClinicalFinding, FindingReviewPayload, SessionComparisonResponse,
  Exercise, ExerciseSuggestionsResponse, ExerciseAssignment, ExerciseAdherenceResponse
} from '@/types/api'

// ─── Auth ─────────────────────────────────────────────────────────────────
export const authApi = {
  register: (body: { username: string; email?: string; password: string; role: string }) =>
    api.post<TokenResponse>('/api/v1/auth/register', body).then(r => r.data),
  login: (username: string, password: string) =>
    api.post<TokenResponse>('/api/v1/auth/login', { username, password }).then(r => r.data),
  me: () => api.get<User>('/api/v1/auth/me').then(r => r.data),
  logout: () => api.post('/api/v1/auth/logout').then(r => r.data),
}

// ─── Subjects ─────────────────────────────────────────────────────────────
export const subjectsApi = {
  list: (skip = 0, limit = 50) =>
    api.get<Paginated<Subject>>('/api/v1/subjects', { params: { skip, limit } }).then(r => r.data),
  get: (id: string) => api.get<Subject>(`/api/v1/subjects/${id}`).then(r => r.data),
  create: (display_name?: string) =>
    api.post<Subject>('/api/v1/subjects', { display_name }).then(r => r.data),
  update: (id: string, display_name: string) =>
    api.patch<Subject>(`/api/v1/subjects/${id}`, { display_name }).then(r => r.data),
  delete: (id: string) => api.delete(`/api/v1/subjects/${id}`),
}

// ─── Sessions ─────────────────────────────────────────────────────────────
export const sessionsApi = {
  list: (subject_id: string, skip = 0, limit = 50) =>
    api.get<Paginated<Session>>(`/api/v1/subjects/${subject_id}/sessions`, { params: { skip, limit } }).then(r => r.data),
  get: (id: string) => api.get<Session>(`/api/v1/sessions/${id}`).then(r => r.data),
  create: (subject_id: string, body: Partial<Session> & { client_request_id?: string }) =>
    api.post<Session>(`/api/v1/subjects/${subject_id}/sessions`, body).then(r => r.data),
  updateViews: (id: string, selected_views: CameraView[]) =>
    api.patch<Session>(`/api/v1/sessions/${id}/views`, { selected_views }).then(r => r.data),
  multiview: (id: string) =>
    api.get<MultiViewAssessment>(`/api/v1/sessions/${id}/multiview`).then(r => r.data),
}

// ─── Recordings ───────────────────────────────────────────────────────────
export const recordingsApi = {
  list: (session_id: string) =>
    api.get<Recording[] | Paginated<Recording>>(`/api/v1/sessions/${session_id}/recordings`).then((r) =>
      Array.isArray(r.data) ? r.data : (r.data?.items || [])
    ),
  get: (id: string) => api.get<Recording>(`/api/v1/recordings/${id}`).then(r => r.data),
  upload: (
    session_id: string,
    file: File,
    onProgress?: (pct: number) => void,
    metadata?: RecordingUploadMetadata
  ) => {
    const form = new FormData()
    form.append('file', file)
    if (metadata?.camera_view) form.append('camera_view', metadata.camera_view)
    if (metadata?.recording_source) form.append('recording_source', metadata.recording_source)
    if (metadata?.recorded_at) form.append('recorded_at', metadata.recorded_at)
    if (metadata?.recording_metadata) form.append('recording_metadata', JSON.stringify(metadata.recording_metadata))
    return api.post<Recording>(`/api/v1/sessions/${session_id}/recordings`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        if (onProgress && e.total) onProgress(Math.round((e.loaded * 100) / e.total))
      },
    }).then(r => r.data)
  },
  annotatedVideoUrl: (id: string) => `${process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000'}/api/v1/recordings/${id}/annotated-video`,
  originalVideoUrl: (id: string) => `${process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000'}/api/v1/recordings/${id}/original-video`,
  getOverlayData: (id: string) =>
    api.get<OverlayDataResponse>(`/api/v1/recordings/${id}/overlay-data`).then(r => r.data),
}

// ─── Analysis ─────────────────────────────────────────────────────────────
export const analysisApi = {
  submit: (session_id: string, body: AnalysisRequest) =>
    api.post<Job>(`/api/v1/sessions/${session_id}/analysis`, body).then(r => r.data),
}

// ─── Jobs ─────────────────────────────────────────────────────────────────
export const jobsApi = {
  get: (id: string) => api.get<Job>(`/api/v1/jobs/${id}`).then(r => r.data),
  getBySession: (sessionId: string, recordingId?: string) =>
    api.get<Job>(`/api/v1/sessions/${sessionId}/job`, { params: recordingId ? { recording_id: recordingId } : undefined }).then(r => r.data),
  retry: (id: string) => api.post<Job>(`/api/v1/jobs/${id}/retry`).then(r => r.data),
  cancel: (id: string) => api.post(`/api/v1/jobs/${id}/cancel`).then(r => r.data),
}

// ─── Assessments ──────────────────────────────────────────────────────────
export const assessmentsApi = {
  get: (session_id: string, recording_id?: string) =>
    api.get<Assessment>(`/api/v1/sessions/${session_id}/assessment`, {
      params: recording_id ? { recording_id } : undefined,
    }).then(r => r.data),
}

// ─── Gait-cycle analysis ──────────────────────────────────────────────────
export const gaitCyclesApi = {
  getForRecording: (recording_id: string) =>
    api.get<GaitCycleAnalysisResponse>(`/api/v1/recordings/${recording_id}/gait-cycles`).then(r => r.data),
}

// ─── Reports ──────────────────────────────────────────────────────────────
export const reportsApi = {
  list: (subject_id?: string) =>
    api.get<Report[]>('/api/v1/reports', { params: subject_id ? { subject_id } : undefined }).then(r => r.data),
  listForSession: (session_id: string) =>
    api.get<Report[]>(`/api/v1/sessions/${session_id}/reports`).then(r => r.data),
  generate: (
    session_id: string,
    report_type: 'individual' | 'professional',
    extra?: { title?: string; clinician_notes?: string; rehabilitation_priorities?: string[]; recommendations?: string }
  ) =>
    api.post<Report>(`/api/v1/sessions/${session_id}/reports`, { report_type, ...extra }).then(r => r.data),
  get: (id: string) => api.get<Report>(`/api/v1/reports/${id}`).then(r => r.data),
  update: (
    id: string,
    body: { title?: string; clinician_notes?: string; rehabilitation_priorities?: string[]; recommendations?: string; status?: 'draft' | 'pending_review' }
  ) => api.patch<Report>(`/api/v1/reports/${id}`, body).then(r => r.data),
  approve: (id: string) => api.post<Report>(`/api/v1/reports/${id}/approve`).then(r => r.data),
  publish: (id: string) => api.post<Report>(`/api/v1/reports/${id}/publish`).then(r => r.data),
  download: (id: string, format: 'md' | 'html' = 'md') =>
    api.get(`/api/v1/reports/${id}/download`, {
      params: { format },
      responseType: 'blob',
    }),
  downloadUrl: (id: string, format: 'md' | 'html' = 'md') => `${process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000'}/api/v1/reports/${id}/download?format=${format}`,
}

// ─── Progress ─────────────────────────────────────────────────────────────
export const progressApi = {
  get: (subject_id: string) =>
    api.get(`/api/v1/subjects/${subject_id}/progress`).then(r => r.data),
  longitudinal: (subject_id: string, params?: { start_date?: string; end_date?: string }) =>
    api.get<LongitudinalProgress>(`/api/v1/subjects/${subject_id}/longitudinal`, { params }).then(r => r.data),
  compareSessions: (subject_id: string, session_id_1: string, session_id_2: string) =>
    api.post<SessionComparisonResponse>(`/api/v1/subjects/${subject_id}/compare-sessions`, { session_id_1, session_id_2 }).then(r => r.data),
}


// ─── Clinical Observations (Feature 03) ───────────────────────────────────
export const observationsApi = {
  list: (recording_id: string) =>
    api.get<ClinicalObservation[]>(`/api/v1/recordings/${recording_id}/observations`).then(r => r.data),
  create: (recording_id: string, body: ClinicalObservationCreate) =>
    api.post<ClinicalObservation>(`/api/v1/recordings/${recording_id}/observations`, body).then(r => r.data),
  update: (observation_id: string, body: ClinicalObservationUpdate) =>
    api.patch<ClinicalObservation>(`/api/v1/observations/${observation_id}`, body).then(r => r.data),
  delete: (observation_id: string) =>
    api.delete(`/api/v1/observations/${observation_id}`),
  export: (recording_id: string, format: 'csv' | 'json' = 'csv') =>
    api.get(`/api/v1/recordings/${recording_id}/observations/export`, {
      params: { format },
      responseType: 'blob',
    }),
}


// ─── Clinical Interpretations (Feature 04) ────────────────────────────────
export const interpretationsApi = {
  getForSession: (session_id: string) =>
    api.get<SessionInterpretationsResponse>(`/api/v1/sessions/${session_id}/interpretations`).then(r => r.data),
  generate: (session_id: string) =>
    api.post<SessionInterpretationsResponse>(`/api/v1/sessions/${session_id}/interpretations/generate`).then(r => r.data),
  review: (finding_id: string, body: FindingReviewPayload) =>
    api.patch<ClinicalFinding>(`/api/v1/findings/${finding_id}/review`, body).then(r => r.data),
}


// ─── Exercises & Adherence (Feature 06) ───────────────────────────────────
export const exercisesApi = {
  list: (params?: { target_body_area?: string; difficulty_level?: string }) =>
    api.get<Exercise[]>('/api/v1/exercises', { params }).then(r => r.data),
  suggestionsForSession: (session_id: string) =>
    api.get<ExerciseSuggestionsResponse>(`/api/v1/sessions/${session_id}/exercise-suggestions`).then(r => r.data),
  listAssignments: (subject_id: string) =>
    api.get<ExerciseAssignment[]>(`/api/v1/subjects/${subject_id}/exercise-assignments`).then(r => r.data),
  createAssignment: (subject_id: string, body: {
    exercise_id: string
    session_id?: string
    finding_id?: string
    sets?: number
    reps?: number
    duration_s?: number
    frequency_per_week?: number
    custom_instructions?: string
    start_date?: string
    end_date?: string
  }) => api.post<ExerciseAssignment>(`/api/v1/subjects/${subject_id}/exercise-assignments`, body).then(r => r.data),
  updateAssignment: (assignment_id: string, body: {
    status?: string
    sets?: number
    reps?: number
    frequency_per_week?: number
    custom_instructions?: string
    discontinued_reason?: string
  }) => api.patch<ExerciseAssignment>(`/api/v1/exercise-assignments/${assignment_id}`, body).then(r => r.data),
  logCompletion: (assignment_id: string, body: {
    completion_status: 'completed' | 'partially_completed' | 'missed'
    actual_sets?: number
    actual_reps?: number
    patient_feedback?: string
    pain_or_discomfort?: boolean
  }) => api.post(`/api/v1/exercise-assignments/${assignment_id}/completions`, body).then(r => r.data),
  getAdherence: (subject_id: string) =>
    api.get<ExerciseAdherenceResponse>(`/api/v1/subjects/${subject_id}/exercise-adherence`).then(r => r.data),
}
