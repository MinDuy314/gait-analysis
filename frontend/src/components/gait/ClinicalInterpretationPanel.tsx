'use client'

import React, { useEffect, useState } from 'react'
import { interpretationsApi } from '@/lib/api'
import type { ClinicalFinding, SessionInterpretationsResponse } from '@/types/api'
import {
  CheckCircle2,
  AlertTriangle,
  HelpCircle,
  RefreshCw,
  Edit3,
  Flag,
  XCircle,
  ShieldCheck,
  ChevronDown,
  ChevronUp,
} from 'lucide-react'

interface Props {
  sessionId: string
  isClinician: boolean
  isVi?: boolean
}

const CATEGORY_LABELS: Record<string, { en: string; vi: string }> = {
  walking_performance: { en: 'Walking Performance', vi: 'Hiệu suất Đi bộ' },
  gait_symmetry: { en: 'Gait Symmetry', vi: 'Đối xứng Dáng đi' },
  gait_cycle_temporal: { en: 'Gait Cycle & Temporal Parameters', vi: 'Chu kỳ & Thông số Thời gian' },
  joint_mobility: { en: 'Joint Mobility', vi: 'Biên độ Khớp' },
  postural_stability: { en: 'Postural Stability', vi: 'Ổn định Tư thế' },
  gait_consistency: { en: 'Gait Consistency', vi: 'Tính ổn định Chu kỳ' },
}

export default function ClinicalInterpretationPanel({
  sessionId,
  isClinician,
  isVi = false,
}: Props) {
  const [data, setData] = useState<SessionInterpretationsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [regenerating, setRegenerating] = useState(false)
  const [expanded, setExpanded] = useState<Record<string, boolean>>({})
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editInterp, setEditInterp] = useState('')
  const [editNotes, setEditNotes] = useState('')

  useEffect(() => {
    let active = true
    interpretationsApi.getForSession(sessionId)
      .then((res) => {
        if (active) setData(res)
      })
      .catch(() => {
        if (active) setData(null)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [sessionId])

  const handleRegenerate = async () => {
    setRegenerating(true)
    try {
      const res = await interpretationsApi.generate(sessionId)
      setData(res)
    } finally {
      setRegenerating(false)
    }
  }

  const handleReview = async (
    finding: ClinicalFinding,
    status: 'confirmed' | 'dismissed' | 'flagged_for_assessment',
    customInterp?: string,
    customNotes?: string,
  ) => {
    const updated = await interpretationsApi.review(finding.id, {
      review_status: status,
      clinician_interpretation: customInterp,
      clinician_notes: customNotes,
    })
    setData((prev) => {
      if (!prev) return prev
      const findings = prev.findings.map((f) => (f.id === updated.id ? updated : f))
      const grouped: Record<string, ClinicalFinding[]> = {}
      for (const f of findings) {
        if (!grouped[f.category]) grouped[f.category] = []
        grouped[f.category].push(f)
      }
      return { ...prev, findings, grouped }
    })
    setEditingId(null)
  }

  const severityBadge = (sev: string) => {
    switch (sev) {
      case 'within_reference':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="w-3 h-3" />
            {isVi ? 'Trong ngưỡng tham chiếu' : 'Within Reference'}
          </span>
        )
      case 'review_recommended':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-200">
            <AlertTriangle className="w-3 h-3" />
            {isVi ? 'Cần bác sĩ xem xét' : 'Review Recommended'}
          </span>
        )
      case 'low_confidence':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-orange-50 text-orange-800 border border-orange-200">
            <AlertTriangle className="w-3 h-3" />
            {isVi ? 'Độ tin cậy thấp' : 'Low Confidence'}
          </span>
        )
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-600 border border-slate-200">
            <HelpCircle className="w-3 h-3" />
            {isVi ? 'Không khả dụng' : 'Unavailable'}
          </span>
        )
    }
  }

  if (loading) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200 p-6 text-xs text-slate-500">
        {isVi ? 'Đang tải diễn giải lâm sàng...' : 'Loading clinical interpretations...'}
      </div>
    )
  }

  if (!data) return null

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-teal-600" />
            <span>{isVi ? 'Diễn giải Lâm sàng (Hỗ trợ Quyết định)' : 'Clinical Interpretation Engine (Decision Support)'}</span>
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            {isVi
              ? 'Kết quả tính toán minh bạch dựa trên chỉ số đã đo. Không thay thế chẩn đoán của bác sĩ.'
              : 'Transparent calculation-grounded observations for clinician review — not an autonomous diagnosis.'}
          </p>
        </div>
        {isClinician && (
          <button
            type="button"
            onClick={handleRegenerate}
            disabled={regenerating}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 hover:border-teal-500 text-xs font-semibold text-slate-700 transition disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${regenerating ? 'animate-spin' : ''}`} />
            <span>{isVi ? 'Tính lại diễn giải' : 'Regenerate Findings'}</span>
          </button>
        )}
      </div>

      {data.findings.length === 0 ? (
        <div className="p-6 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-500 text-center">
          {isClinician
            ? isVi ? 'Chưa có diễn giải nào.' : 'No clinical findings generated for this session yet.'
            : isVi ? 'Các nhận xét lâm sàng đang chờ bác sĩ xem xét và xác nhận.' : 'Clinical findings are awaiting clinician review.'}
        </div>
      ) : (
        <div className="space-y-5">
          {Object.entries(data.grouped).map(([catKey, items]) => (
            <div key={catKey} className="space-y-2.5">
              <h3 className="text-xs font-bold text-teal-800 uppercase tracking-wider">
                {isVi ? CATEGORY_LABELS[catKey]?.vi || catKey : CATEGORY_LABELS[catKey]?.en || catKey}
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {items.map((f) => {
                  const isExp = !!expanded[f.id]
                  const isEditing = editingId === f.id
                  return (
                    <div key={f.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2.5 text-xs">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="font-bold text-slate-900">{f.title}</div>
                          <div className="text-[11px] text-slate-500 font-mono mt-0.5">{f.measurement_summary}</div>
                        </div>
                        {severityBadge(f.severity_flag)}
                      </div>

                      <p className="text-slate-700 leading-relaxed">
                        {f.clinician_interpretation || f.system_interpretation}
                      </p>

                      {f.reference_range && (
                        <div className="text-[11px] text-slate-500">
                          <span className="font-semibold">Ref:</span> {f.reference_range}{' '}
                          {f.reference_source ? `(${f.reference_source})` : ''}
                        </div>
                      )}

                      <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-slate-200/80">
                        <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                          Status: {f.review_status.replace(/_/g, ' ')}
                        </span>
                        <button
                          type="button"
                          onClick={() => setExpanded((p) => ({ ...p, [f.id]: !p[f.id] }))}
                          className="text-[11px] text-teal-700 font-semibold inline-flex items-center gap-0.5"
                        >
                          <span>{isVi ? 'Công thức & Nguồn' : 'Formula & Provenance'}</span>
                          {isExp ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                        </button>
                      </div>

                      {isExp && (
                        <div className="p-2.5 rounded-lg bg-white border border-slate-200 text-[11px] text-slate-600 space-y-1">
                          {f.formula && <div><span className="font-semibold">Formula:</span> <span className="font-mono">{f.formula}</span></div>}
                          {f.applicable_population && <div><span className="font-semibold">Population:</span> {f.applicable_population}</div>}
                          {f.confidence !== null && f.confidence !== undefined && (
                            <div><span className="font-semibold">Confidence:</span> {Math.round(f.confidence * 100)}%</div>
                          )}
                        </div>
                      )}

                      {isClinician && !isEditing && (
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          <button
                            type="button"
                            onClick={() => handleReview(f, 'confirmed')}
                            className="px-2 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-[11px] font-semibold inline-flex items-center gap-1"
                          >
                            <CheckCircle2 className="w-3 h-3" /> Confirm
                          </button>
                          <button
                            type="button"
                            onClick={() => handleReview(f, 'flagged_for_assessment')}
                            className="px-2 py-1 rounded-lg bg-amber-500 hover:bg-amber-600 text-white text-[11px] font-semibold inline-flex items-center gap-1"
                          >
                            <Flag className="w-3 h-3" /> Flag
                          </button>
                          <button
                            type="button"
                            onClick={() => handleReview(f, 'dismissed')}
                            className="px-2 py-1 rounded-lg bg-slate-200 hover:bg-slate-300 text-slate-700 text-[11px] font-semibold inline-flex items-center gap-1"
                          >
                            <XCircle className="w-3 h-3" /> Dismiss
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingId(f.id)
                              setEditInterp(f.clinician_interpretation || f.system_interpretation)
                              setEditNotes(f.clinician_notes || '')
                            }}
                            className="px-2 py-1 rounded-lg border border-slate-300 hover:bg-slate-100 text-slate-700 text-[11px] font-semibold inline-flex items-center gap-1"
                          >
                            <Edit3 className="w-3 h-3" /> Edit
                          </button>
                        </div>
                      )}

                      {isClinician && isEditing && (
                        <div className="p-2.5 rounded-lg bg-white border border-slate-300 space-y-2">
                          <textarea
                            rows={2}
                            value={editInterp}
                            onChange={(e) => setEditInterp(e.target.value)}
                            className="w-full px-2 py-1.5 rounded border border-slate-300 text-xs"
                          />
                          <input
                            type="text"
                            value={editNotes}
                            onChange={(e) => setEditNotes(e.target.value)}
                            placeholder="Clinician notes (optional)"
                            className="w-full px-2 py-1 rounded border border-slate-300 text-xs"
                          />
                          <div className="flex justify-end gap-1.5">
                            <button
                              type="button"
                              onClick={() => setEditingId(null)}
                              className="px-2.5 py-1 rounded border border-slate-300 text-[11px]"
                            >
                              Cancel
                            </button>
                            <button
                              type="button"
                              onClick={() => handleReview(f, 'confirmed', editInterp, editNotes)}
                              className="px-2.5 py-1 rounded bg-teal-600 text-white text-[11px] font-semibold"
                            >
                              Save & Confirm
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
