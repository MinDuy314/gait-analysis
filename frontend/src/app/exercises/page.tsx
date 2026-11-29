'use client'

import React, { useEffect, useState, Suspense } from 'react'
import { useSearchParams } from 'next/navigation'
import Link from 'next/link'
import { useAuth } from '@/context/AuthContext'
import { useLanguage } from '@/context/LanguageContext'
import { exercisesApi, subjectsApi } from '@/lib/api'
import type {
  Exercise,
  ExerciseAdherenceResponse,
  ExerciseAssignment,
  ExerciseSuggestionsResponse,
  Subject,
} from '@/types/api'
import {
  Activity,
  CheckCircle2,
  AlertTriangle,
  Plus,
  XCircle,
  ClipboardCheck,
  TrendingUp,
} from 'lucide-react'

function ExercisesContent() {
  const searchParams = useSearchParams()
  const initialSubjectId = searchParams.get('subject_id') || ''
  const initialSessionId = searchParams.get('session_id') || ''
  const { user } = useAuth()
  const { locale } = useLanguage()
  const isClinician = user?.role === 'professional' || user?.role === 'administrator'

  const [subjects, setSubjects] = useState<Subject[]>([])
  const [subjectId, setSubjectId] = useState(initialSubjectId)
  const [library, setLibrary] = useState<Exercise[]>([])
  const [areaFilter, setAreaFilter] = useState('')
  const [suggestions, setSuggestions] = useState<ExerciseSuggestionsResponse | null>(null)
  const [assignments, setAssignments] = useState<ExerciseAssignment[]>([])
  const [adherence, setAdherence] = useState<ExerciseAdherenceResponse | null>(null)
  const [loading, setLoading] = useState(true)

  // Clinician assign modal/form
  const [assigningEx, setAssigningEx] = useState<Exercise | null>(null)
  const [assignSets, setAssignSets] = useState(3)
  const [assignReps, setAssignReps] = useState(10)
  const [assignFreq, setAssignFreq] = useState(3)
  const [assignNotes, setAssignNotes] = useState('')

  // Patient log completion form
  const [loggingId, setLoggingId] = useState<string | null>(null)
  const [logStatus, setLogStatus] = useState<'completed' | 'partially_completed' | 'missed'>('completed')
  const [logReps, setLogReps] = useState(10)
  const [logPain, setLogPain] = useState(false)
  const [logFeedback, setLogFeedback] = useState('')

  useEffect(() => {
    Promise.all([
      subjectsApi.list(0, 100).catch(() => ({ items: [] as Subject[] })),
      exercisesApi.list().catch(() => [] as Exercise[]),
    ])
      .then(([subjRes, lib]) => {
        const list = subjRes.items || []
        setSubjects(list)
        if (!initialSubjectId && list.length > 0) {
          setSubjectId(list[0].id)
        }
        setLibrary(lib)
      })
      .finally(() => setLoading(false))
  }, [initialSubjectId])

  const loadSubjectData = async (sid: string) => {
    if (!sid) return
    const [assList, adh] = await Promise.all([
      exercisesApi.listAssignments(sid).catch(() => [] as ExerciseAssignment[]),
      exercisesApi.getAdherence(sid).catch(() => null),
    ])
    setAssignments(assList)
    setAdherence(adh)
    if (isClinician && initialSessionId) {
      exercisesApi.suggestionsForSession(initialSessionId).then(setSuggestions).catch(() => null)
    }
  }

  useEffect(() => {
    if (!subjectId) return
    let active = true
    Promise.all([
      exercisesApi.listAssignments(subjectId),
      exercisesApi.getAdherence(subjectId),
    ]).then(([asgns, adh]) => {
      if (!active) return
      setAssignments(asgns)
      setAdherence(adh)
    }).catch(() => null)

    if (isClinician && initialSessionId) {
      exercisesApi.suggestionsForSession(initialSessionId).then((sug) => {
        if (active) setSuggestions(sug)
      }).catch(() => null)
    }
    return () => {
      active = false
    }
  }, [subjectId, isClinician, initialSessionId])

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!subjectId || !assigningEx) return
    await exercisesApi.createAssignment(subjectId, {
      exercise_id: assigningEx.id,
      session_id: initialSessionId || undefined,
      sets: assignSets,
      reps: assignReps,
      frequency_per_week: assignFreq,
      custom_instructions: assignNotes || undefined,
    })
    setAssigningEx(null)
    await loadSubjectData(subjectId)
  }

  const handleDiscontinue = async (id: string) => {
    await exercisesApi.updateAssignment(id, {
      status: 'discontinued',
      discontinued_reason: 'Discontinued by clinician',
    })
    await loadSubjectData(subjectId)
  }

  const handleLogCompletion = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!loggingId) return
    await exercisesApi.logCompletion(loggingId, {
      completion_status: logStatus,
      actual_reps: logReps,
      pain_or_discomfort: logPain,
      patient_feedback: logFeedback || undefined,
    })
    setLoggingId(null)
    setLogFeedback('')
    setLogPain(false)
    await loadSubjectData(subjectId)
  }

  const filteredLibrary = areaFilter
    ? library.filter((ex) => ex.target_body_area === areaFilter)
    : library

  if (loading) {
    return <div className="p-16 text-center text-sm text-slate-400">Loading exercises...</div>
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Activity className="w-6 h-6 text-teal-600" />
            <span>{locale === 'vi' ? 'Bài tập Phục hồi Chức năng' : 'Rehabilitation Exercises & Adherence'}</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {isClinician
              ? 'Review assessment-based suggestions, approve customized assignments, and monitor adherence.'
              : 'View clinician-approved exercises, follow instructions, and log your completion.'}
          </p>
        </div>

        <div className="flex items-center gap-3">
          {subjects.length > 0 && (
            <select
              value={subjectId}
              onChange={(e) => setSubjectId(e.target.value)}
              className="px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs font-semibold"
            >
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.display_name || s.id.slice(0, 8)}
                </option>
              ))}
            </select>
          )}
          {subjectId && (
            <Link
              href={`/progress?subject_id=${subjectId}`}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-teal-700 hover:border-teal-500"
            >
              <TrendingUp className="w-3.5 h-3.5" />
              <span>View Gait Progress</span>
            </Link>
          )}
        </div>
      </div>

      {/* Adherence Summary */}
      {adherence && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <ClipboardCheck className="w-4 h-4 text-teal-600" />
              <span>Adherence Overview</span>
            </h2>
            <span className="text-xs text-slate-500">{adherence.disclaimer}</span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Active</div>
              <div className="text-lg font-bold text-slate-900">{adherence.active_assignments}</div>
            </div>
            <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
              <div className="text-emerald-700">Completed</div>
              <div className="text-lg font-bold text-emerald-800">{adherence.completed_count}</div>
            </div>
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200">
              <div className="text-amber-700">Partial</div>
              <div className="text-lg font-bold text-amber-800">{adherence.partially_completed_count}</div>
            </div>
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200">
              <div className="text-rose-700">Missed</div>
              <div className="text-lg font-bold text-rose-800">{adherence.missed_count}</div>
            </div>
            <div className="p-3 rounded-xl bg-teal-50 border border-teal-200">
              <div className="text-teal-700">Completion Rate</div>
              <div className="text-lg font-bold text-teal-900">
                {adherence.completion_rate_pct !== null ? `${adherence.completion_rate_pct}%` : 'N/A'}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Clinician: Session Suggestions */}
      {isClinician && suggestions && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-3">
          <h2 className="text-sm font-bold text-slate-900">Assessment-Based Exercise Suggestions</h2>
          <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2">
            {suggestions.safety_notice}
          </p>
          {suggestions.suggestions.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {suggestions.suggestions.map((sg) => (
                <div key={sg.exercise.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 space-y-2 text-xs">
                  <div className="flex items-start justify-between gap-2">
                    <div className="font-bold text-slate-900">{sg.exercise.name}</div>
                    <button
                      type="button"
                      onClick={() => {
                        setAssigningEx(sg.exercise)
                        setAssignSets(sg.exercise.recommended_sets || 3)
                        setAssignReps(sg.exercise.recommended_reps || 10)
                      }}
                      className="px-2.5 py-1 rounded-lg bg-teal-600 text-white font-semibold text-[11px]"
                    >
                      Review & Assign
                    </button>
                  </div>
                  <p className="text-slate-600">{sg.rationale}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Assigned Exercises */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-4">
        <h2 className="text-sm font-bold text-slate-900">
          {isClinician ? 'Assigned Exercises' : 'My Assigned Exercises'} ({assignments.length})
        </h2>
        {assignments.length === 0 ? (
          <p className="text-xs text-slate-400 italic">No exercises assigned yet.</p>
        ) : (
          <div className="space-y-3">
            {assignments.map((a) => (
              <div key={a.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-bold text-slate-900 text-sm">{a.exercise?.name || 'Exercise'}</div>
                    <div className="text-[11px] text-slate-500">
                      Approved by {a.approved_by_name || 'Clinician'} · {a.sets || '—'} sets × {a.reps || '—'} reps · {a.frequency_per_week}x/week ·{' '}
                      <span className="uppercase font-semibold">{a.status}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {a.status === 'active' && (
                      <button
                        type="button"
                        onClick={() => {
                          setLoggingId(a.id)
                          setLogReps(a.reps || 10)
                        }}
                        className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-semibold"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5 inline mr-1" />
                        Log Completion
                      </button>
                    )}
                    {isClinician && a.status === 'active' && (
                      <button
                        type="button"
                        onClick={() => handleDiscontinue(a.id)}
                        className="px-2.5 py-1.5 rounded-lg border border-rose-200 text-rose-700 hover:bg-rose-50 font-semibold"
                      >
                        <XCircle className="w-3.5 h-3.5 inline mr-1" />
                        Discontinue
                      </button>
                    )}
                  </div>
                </div>

                {a.exercise?.instructions && a.exercise.instructions.length > 0 && (
                  <ol className="list-decimal list-inside text-slate-600 space-y-0.5 pl-1">
                    {a.exercise.instructions.map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ol>
                )}

                {a.exercise?.contraindications && a.exercise.contraindications.length > 0 && (
                  <div className="text-[11px] text-amber-800 flex items-center gap-1">
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                    <span>Precautions: {a.exercise.contraindications.join('; ')}</span>
                  </div>
                )}

                {loggingId === a.id && (
                  <form onSubmit={handleLogCompletion} className="p-3 bg-white rounded-xl border border-slate-200 space-y-2 mt-2">
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                      <select
                        value={logStatus}
                        onChange={(e) => setLogStatus(e.target.value as 'completed' | 'partially_completed' | 'missed')}
                        className="px-2.5 py-1.5 rounded-lg border border-slate-300"
                      >
                        <option value="completed">Completed</option>
                        <option value="partially_completed">Partially Completed</option>
                        <option value="missed">Missed</option>
                      </select>
                      <input
                        type="number"
                        min={0}
                        value={logReps}
                        onChange={(e) => setLogReps(Number(e.target.value))}
                        placeholder="Actual reps"
                        className="px-2.5 py-1.5 rounded-lg border border-slate-300"
                      />
                      <label className="flex items-center gap-2 px-2">
                        <input
                          type="checkbox"
                          checked={logPain}
                          onChange={(e) => setLogPain(e.target.checked)}
                        />
                        <span>Pain or discomfort</span>
                      </label>
                    </div>
                    <input
                      type="text"
                      value={logFeedback}
                      onChange={(e) => setLogFeedback(e.target.value)}
                      placeholder="Optional feedback..."
                      className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300"
                    />
                    <div className="flex justify-end gap-2">
                      <button type="button" onClick={() => setLoggingId(null)} className="px-3 py-1 rounded border border-slate-300">
                        Cancel
                      </button>
                      <button type="submit" className="px-3 py-1 rounded bg-teal-600 text-white font-semibold">
                        Save Log
                      </button>
                    </div>
                  </form>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Clinician: Exercise Library Browser */}
      {isClinician && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-900">Exercise Library ({filteredLibrary.length})</h2>
            <select
              value={areaFilter}
              onChange={(e) => setAreaFilter(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs"
            >
              <option value="">All Body Areas</option>
              <option value="ankle_calf">Ankle & Calf</option>
              <option value="knee">Knee</option>
              <option value="hip_pelvis">Hip & Pelvis</option>
              <option value="balance_symmetry">Balance & Symmetry</option>
              <option value="endurance_gait">Endurance & Gait</option>
            </select>
          </div>

          {assigningEx && (
            <form onSubmit={handleAssign} className="p-4 rounded-xl bg-teal-50/50 border border-teal-200 space-y-3 text-xs">
              <div className="font-bold text-teal-900">Assign & Approve: {assigningEx.name}</div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <label className="space-y-1">
                  <span className="font-semibold">Sets</span>
                  <input type="number" min={1} value={assignSets} onChange={(e) => setAssignSets(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300 bg-white" />
                </label>
                <label className="space-y-1">
                  <span className="font-semibold">Reps</span>
                  <input type="number" min={1} value={assignReps} onChange={(e) => setAssignReps(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300 bg-white" />
                </label>
                <label className="space-y-1">
                  <span className="font-semibold">Days / week</span>
                  <input type="number" min={1} max={21} value={assignFreq} onChange={(e) => setAssignFreq(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300 bg-white" />
                </label>
              </div>
              <input
                type="text"
                value={assignNotes}
                onChange={(e) => setAssignNotes(e.target.value)}
                placeholder="Custom clinician instructions..."
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 bg-white"
              />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setAssigningEx(null)} className="px-3 py-1.5 rounded border border-slate-300 bg-white">
                  Cancel
                </button>
                <button type="submit" className="px-3 py-1.5 rounded bg-teal-600 text-white font-semibold">
                  Approve & Assign
                </button>
              </div>
            </form>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {filteredLibrary.map((ex) => (
              <div key={ex.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2 text-xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-bold text-slate-900">{ex.name}</div>
                    <div className="text-[11px] text-slate-500 capitalize">
                      {ex.target_body_area.replace(/_/g, ' ')} · {ex.difficulty_level}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setAssigningEx(ex)
                      setAssignSets(ex.recommended_sets || 3)
                      setAssignReps(ex.recommended_reps || 10)
                    }}
                    className="px-2.5 py-1 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-semibold text-[11px] inline-flex items-center gap-1"
                  >
                    <Plus className="w-3 h-3" /> Assign
                  </button>
                </div>
                <p className="text-slate-600">{ex.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default function ExercisesPage() {
  return (
    <Suspense fallback={<div className="p-16 text-center text-sm text-slate-400">Loading...</div>}>
      <ExercisesContent />
    </Suspense>
  )
}
