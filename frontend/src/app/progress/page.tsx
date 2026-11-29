'use client'

import React, { useEffect, useState, Suspense } from 'react'
import { useSearchParams } from 'next/navigation'
import Link from 'next/link'
import { subjectsApi, progressApi } from '@/lib/api'
import { getApiErrorMessage } from '@/lib/api-client'
import { useLanguage } from '@/context/LanguageContext'
import { GaitTrendChart } from '@/components/charts/GaitTrendChart'
import type {
  Subject,
  LongitudinalProgress,
  MetricSummary,
  ReliabilityStatus,
  TrendStatus,
  SessionComparisonResponse,
} from '@/types/api'
import {
  LineChart as LineChartIcon,
  TrendingUp,
  TrendingDown,
  Minus,
  AlertCircle,
  Clock,
  ArrowRight,
  HelpCircle,
  GitCompare,
  AlertTriangle,
} from 'lucide-react'

const MULTI_METRIC_KEYS = [
  'walking_speed',
  'cadence',
  'symmetry_index',
  'stance_pct',
  'swing_pct',
  'double_support_time',
  'knee_flexion_rom',
  'step_length',
  'stride_length',
  'walking_duration',
]

function ProgressContent() {
  const searchParams = useSearchParams()
  const initialSubjectId = searchParams.get('subject_id') || ''
  const { locale } = useLanguage()

  const [subjects, setSubjects] = useState<Subject[]>([])
  const [selectedSubjectId, setSelectedSubjectId] = useState<string>(initialSubjectId)
  const [progress, setProgress] = useState<LongitudinalProgress | null>(null)
  const [dateRange, setDateRange] = useState<'all' | '30d' | '90d' | 'custom'>('all')
  const [customStart, setCustomStart] = useState('')
  const [customEnd, setCustomEnd] = useState('')
  const [loadingSubjects, setLoadingSubjects] = useState(true)
  const [loadingProgress, setLoadingProgress] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [compareS1, setCompareS1] = useState('')
  const [compareS2, setCompareS2] = useState('')
  const [comparing, setComparing] = useState(false)
  const [comparison, setComparison] = useState<SessionComparisonResponse | null>(null)

  useEffect(() => {
    subjectsApi
      .list(0, 100)
      .then((res) => {
        const list = res.items || []
        setSubjects(list)
        if (!initialSubjectId && list.length > 0) {
          setSelectedSubjectId(list[0].id)
        }
      })
      .catch((err) => setError(err.response?.data?.detail || 'Failed to load subjects'))
      .finally(() => setLoadingSubjects(false))
  }, [initialSubjectId])

  useEffect(() => {
    if (!selectedSubjectId) return
    let active = true

    const params: { start_date?: string; end_date?: string } = {}
    if (dateRange === '30d' || dateRange === '90d') {
      const days = dateRange === '30d' ? 30 : 90
      params.start_date = new Date(Date.now() - days * 86400 * 1000).toISOString().slice(0, 10)
    } else if (dateRange === 'custom') {
      if (customStart) params.start_date = customStart
      if (customEnd) params.end_date = customEnd
    }

    progressApi
      .longitudinal(selectedSubjectId, params)
      .then((data) => {
        if (!active) return
        setProgress(data)
        if (data.timeline.length >= 2) {
          setCompareS1(data.timeline[0].session_id)
          setCompareS2(data.timeline[data.timeline.length - 1].session_id)
        }
      })
      .catch((err) => {
        if (!active) return
        setError(getApiErrorMessage(err, 'Failed to load longitudinal progress'))
      })
      .finally(() => {
        if (active) setLoadingProgress(false)
      })

    return () => {
      active = false
    }
  }, [selectedSubjectId, dateRange, customStart, customEnd])

  const handleCompare = async () => {
    if (!selectedSubjectId || !compareS1 || !compareS2) return
    setComparing(true)
    try {
      const res = await progressApi.compareSessions(selectedSubjectId, compareS1, compareS2)
      setComparison(res)
    } catch (err: unknown) {
      setError(getApiErrorMessage(err, 'Session comparison failed'))
    } finally {
      setComparing(false)
    }
  }

  const trendBadge = (trend: TrendStatus) => {
    switch (trend) {
      case 'improved':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <TrendingUp className="w-3 h-3" />
            {locale === 'vi' ? 'Cải thiện' : 'Improved'}
          </span>
        )
      case 'declined':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-rose-50 text-rose-700 border border-rose-200">
            <TrendingDown className="w-3 h-3" />
            {locale === 'vi' ? 'Giảm' : 'Declined'}
          </span>
        )
      case 'unchanged':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-sky-50 text-sky-700 border border-sky-200">
            <Minus className="w-3 h-3" />
            {locale === 'vi' ? 'Ổn định' : 'Unchanged'}
          </span>
        )
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-600 border border-slate-200">
            <HelpCircle className="w-3 h-3" />
            {locale === 'vi' ? 'Chưa đủ dữ liệu' : 'Insufficient data'}
          </span>
        )
    }
  }

  const qualityBadge = (q: ReliabilityStatus) => {
    switch (q) {
      case 'valid':
        return <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">Valid</span>
      case 'low_confidence':
        return <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-50 text-amber-700 border border-amber-200">Low Confidence</span>
      case 'invalid':
        return <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-50 text-rose-700 border border-rose-200">Invalid</span>
      case 'pending':
        return <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-sky-50 text-sky-700 border border-sky-200">Pending</span>
      default:
        return <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-600 border border-slate-200">Unavailable</span>
    }
  }

  const renderSummaryCard = (m: MetricSummary, decimals: number) => (
    <div key={m.metric} className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs space-y-2.5">
      <div className="flex items-center justify-between gap-2">
        <div className="text-xs font-bold text-slate-600 uppercase tracking-wider">{m.label} ({m.unit})</div>
        {trendBadge(m.trend)}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1">
        <div>
          <div className="text-[10px] text-slate-400">Baseline</div>
          <div className="text-base font-bold text-slate-900">
            {m.baseline_value !== null ? m.baseline_value.toFixed(decimals) : 'N/A'}
          </div>
        </div>
        <div>
          <div className="text-[10px] text-slate-400">Previous</div>
          <div className="text-base font-bold text-slate-700">
            {m.previous_value !== null ? m.previous_value.toFixed(decimals) : 'N/A'}
          </div>
        </div>
        <div>
          <div className="text-[10px] text-slate-400">Latest</div>
          <div className="text-base font-bold text-teal-700">
            {m.latest_value !== null ? m.latest_value.toFixed(decimals) : 'N/A'}
          </div>
        </div>
        <div>
          <div className="text-[10px] text-slate-400">Change</div>
          <div className="text-sm font-bold text-slate-900">
            {m.absolute_change !== null ? `${m.absolute_change >= 0 ? '+' : ''}${m.absolute_change.toFixed(decimals)}` : 'N/A'}
          </div>
          {m.percentage_change !== null && (
            <div className="text-[10px] text-slate-500">
              {m.percentage_change >= 0 ? '+' : ''}{m.percentage_change.toFixed(1)}%
            </div>
          )}
        </div>
      </div>

      <p className="text-[11px] text-slate-600 bg-slate-50 rounded-xl px-3 py-2 border border-slate-100">
        {m.trend_explanation}
      </p>
    </div>
  )

  const metricsMap = progress?.metrics || (progress ? { walking_speed: progress.walking_speed, cadence: progress.cadence } : {})
  const obs = progress?.progress_observations

  return (
    <div className="space-y-6">
      {/* Header + Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight flex items-center gap-2.5">
            <LineChartIcon className="w-6 h-6 text-teal-600" />
            <span>{locale === 'vi' ? 'Bảng theo dõi Phục hồi Đa chỉ số' : 'Multi-metric Rehabilitation Dashboard'}</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {locale === 'vi'
              ? 'Theo dõi nhiều chỉ số dáng đi độc lập, chu kỳ bước và so sánh giữa các phiên.'
              : 'Track independent gait metrics, gait-cycle phases, and session-to-session changes without fabricated data.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {subjects.length > 0 && (
            <select
              value={selectedSubjectId}
              onChange={(e) => setSelectedSubjectId(e.target.value)}
              className="px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs font-semibold text-slate-800 shadow-xs"
            >
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.display_name || s.id.slice(0, 8)}
                </option>
              ))}
            </select>
          )}

          <div className="flex items-center bg-slate-100 p-1 rounded-xl border border-slate-200 text-xs font-semibold">
            {(['all', '30d', '90d', 'custom'] as const).map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setDateRange(r)}
                className={`px-2.5 py-1 rounded-lg transition ${dateRange === r ? 'bg-white text-teal-800 shadow-xs' : 'text-slate-600'}`}
              >
                {r === 'all' ? (locale === 'vi' ? 'Tất cả' : 'All') : r === 'custom' ? 'Custom' : r}
              </button>
            ))}
          </div>

          {dateRange === 'custom' && (
            <div className="flex items-center gap-1.5 text-xs">
              <input
                type="date"
                value={customStart}
                onChange={(e) => setCustomStart(e.target.value)}
                className="px-2 py-1.5 rounded-lg border border-slate-200 bg-white"
              />
              <span className="text-slate-400">–</span>
              <input
                type="date"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
                className="px-2 py-1.5 rounded-lg border border-slate-200 bg-white"
              />
            </div>
          )}
        </div>
      </div>

      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl flex items-center gap-2 text-xs text-rose-700">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loadingSubjects || loadingProgress ? (
        <div className="p-16 text-center text-sm text-slate-400">
          <div className="w-7 h-7 border-2 border-teal-600 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
          <span>{locale === 'vi' ? 'Đang tải dữ liệu lịch sử...' : 'Loading longitudinal history...'}</span>
        </div>
      ) : !progress || progress.total_sessions === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center space-y-3">
          <Clock className="w-8 h-8 text-slate-300 mx-auto" />
          <div className="text-sm font-bold text-slate-800">
            {locale === 'vi' ? 'Chưa có phiên phân tích nào trong khoảng thời gian này' : 'No rehabilitation sessions recorded in this period'}
          </div>
          <Link
            href={selectedSubjectId ? `/subjects/${selectedSubjectId}` : '/subjects'}
            className="inline-flex items-center gap-1.5 px-4 py-2 bg-teal-600 text-white text-xs font-semibold rounded-xl"
          >
            <span>{locale === 'vi' ? 'Mở hồ sơ đối tượng' : 'Open Subject Profile'}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      ) : (
        <>
          {/* Methodology Changes Warning */}
          {progress.methodology_changes && progress.methodology_changes.length > 0 && (
            <div className="p-4 bg-amber-50 border border-amber-200 rounded-2xl text-xs text-amber-900 space-y-1">
              <div className="font-bold flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <span>Methodology Changes Detected</span>
              </div>
              <ul className="list-disc list-inside text-[11px]">
                {progress.methodology_changes.map((mc, i) => (
                  <li key={i}>{mc}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Overview Strip */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
              <div className="text-[11px] text-slate-500 font-semibold uppercase">Total Sessions</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{progress.total_sessions}</div>
            </div>
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
              <div className="text-[11px] text-slate-500 font-semibold uppercase">Valid Sessions</div>
              <div className="text-2xl font-bold text-emerald-700 mt-1">{progress.valid_sessions_count}</div>
            </div>
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
              <div className="text-[11px] text-slate-500 font-semibold uppercase">Excluded / Pending</div>
              <div className="text-2xl font-bold text-amber-700 mt-1">{progress.unavailable_or_unreliable_count}</div>
            </div>
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
              <div className="text-[11px] text-slate-500 font-semibold uppercase">Period</div>
              <div className="text-xs font-semibold text-slate-700 mt-2">
                {progress.period_start?.slice(0, 10) || '—'} → {progress.period_end?.slice(0, 10) || '—'}
              </div>
            </div>
          </div>

          {/* Progress Observations */}
          {obs && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {[
                { key: 'improving', title: 'Improving', items: obs.improving, cls: 'border-emerald-200 bg-emerald-50/40 text-emerald-800' },
                { key: 'deteriorating', title: 'Deteriorating', items: obs.deteriorating, cls: 'border-rose-200 bg-rose-50/40 text-rose-800' },
                { key: 'no_meaningful_change', title: 'No Meaningful Change', items: obs.no_meaningful_change, cls: 'border-sky-200 bg-sky-50/40 text-sky-800' },
                { key: 'insufficient_data', title: 'Insufficient Data', items: obs.insufficient_data, cls: 'border-slate-200 bg-slate-50 text-slate-700' },
              ].map((grp) => (
                <div key={grp.key} className={`rounded-2xl border p-4 space-y-1.5 ${grp.cls}`}>
                  <div className="text-xs font-bold uppercase tracking-wider">{grp.title} ({grp.items.length})</div>
                  {grp.items.length === 0 ? (
                    <div className="text-[11px] opacity-70">None</div>
                  ) : (
                    <ul className="text-[11px] space-y-0.5">
                      {grp.items.map((it) => (
                        <li key={it.metric}>• {it.label}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Multi-Metric Overview Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {MULTI_METRIC_KEYS.map((k) => {
              const m = metricsMap[k]
              if (!m) return null
              const dec = k === 'cadence' || k === 'knee_flexion_rom' ? 1 : 2
              return renderSummaryCard(m, dec)
            })}
          </div>

          {/* Separate Multi-Metric Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {['walking_speed', 'cadence', 'symmetry_index', 'stance_pct', 'swing_pct', 'double_support_time', 'knee_flexion_rom', 'step_length', 'stride_length'].map((k) => {
              const m = metricsMap[k]
              if (!m || m.valid_count === 0) return null
              return (
                <GaitTrendChart
                  key={k}
                  title={`${m.label} (${m.unit})`}
                  unit={m.unit}
                  series={m.series}
                />
              )
            })}
          </div>

          {/* Session-to-Session Comparison */}
          {progress.timeline.length >= 2 && (
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <GitCompare className="w-5 h-5 text-teal-600" />
                  <span>Session-to-Session Comparison</span>
                </h2>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <select
                    value={compareS1}
                    onChange={(e) => setCompareS1(e.target.value)}
                    className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
                  >
                    {progress.timeline.map((t) => (
                      <option key={t.session_id} value={t.session_id}>
                        #{t.index} ({t.date?.slice(0, 10) || t.session_id.slice(0, 8)})
                      </option>
                    ))}
                  </select>
                  <span className="text-slate-400">vs</span>
                  <select
                    value={compareS2}
                    onChange={(e) => setCompareS2(e.target.value)}
                    className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
                  >
                    {progress.timeline.map((t) => (
                      <option key={t.session_id} value={t.session_id}>
                        #{t.index} ({t.date?.slice(0, 10) || t.session_id.slice(0, 8)})
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={handleCompare}
                    disabled={comparing || !compareS1 || !compareS2}
                    className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-semibold disabled:opacity-50"
                  >
                    {comparing ? 'Comparing...' : 'Compare Sessions'}
                  </button>
                </div>
              </div>

              {comparison && (
                <div className="space-y-4 text-xs">
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold">Comparability:</span>{' '}
                      <span className="uppercase font-mono">{comparison.comparability}</span>
                    </div>
                    <div className="flex gap-3">
                      <Link href={`/sessions/${comparison.session_1}/results`} className="text-teal-700 font-semibold hover:underline">
                        Open Session 1 Video
                      </Link>
                      <Link href={`/sessions/${comparison.session_2}/results`} className="text-teal-700 font-semibold hover:underline">
                        Open Session 2 Video
                      </Link>
                    </div>
                  </div>

                  {comparison.comparability_limitations.length > 0 && (
                    <ul className="list-disc list-inside text-amber-800 bg-amber-50 p-3 rounded-xl border border-amber-200 text-[11px]">
                      {comparison.comparability_limitations.map((lim, i) => (
                        <li key={i}>{lim}</li>
                      ))}
                    </ul>
                  )}

                  {comparison.measurement_changes.length > 0 && (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left border-collapse">
                        <thead>
                          <tr className="border-b border-slate-200 text-[11px] text-slate-500">
                            <th className="py-2 pr-3">Metric</th>
                            <th className="py-2 pr-3">Session 1</th>
                            <th className="py-2 pr-3">Session 2</th>
                            <th className="py-2 pr-3">Delta</th>
                            <th className="py-2">% Change</th>
                          </tr>
                        </thead>
                        <tbody>
                          {comparison.measurement_changes.map((mc) => (
                            <tr key={mc.feature_name} className="border-b border-slate-100">
                              <td className="py-1.5 pr-3 font-medium">{mc.feature_name.replace(/_/g, ' ')}</td>
                              <td className="py-1.5 pr-3 font-mono">{mc.session_1_value} {mc.unit}</td>
                              <td className="py-1.5 pr-3 font-mono">{mc.session_2_value} {mc.unit}</td>
                              <td className="py-1.5 pr-3 font-mono">{mc.delta >= 0 ? '+' : ''}{mc.delta}</td>
                              <td className="py-1.5 font-mono">{mc.percent_change !== null ? `${mc.percent_change >= 0 ? '+' : ''}${mc.percent_change}%` : '—'}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Session History Table */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-3">
            <h2 className="text-sm font-bold text-slate-900">Session History</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] text-slate-500">
                    <th className="py-2 pr-3">#</th>
                    <th className="py-2 pr-3">Date</th>
                    <th className="py-2 pr-3">View</th>
                    <th className="py-2 pr-3">Quality</th>
                    <th className="py-2 pr-3">Speed</th>
                    <th className="py-2 pr-3">Cadence</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {progress.timeline.map((row) => (
                    <tr key={row.session_id} className="border-b border-slate-100">
                      <td className="py-2 pr-3 font-mono">{row.index}</td>
                      <td className="py-2 pr-3">{row.date?.slice(0, 10) || '—'}</td>
                      <td className="py-2 pr-3 capitalize">{row.camera_view || '—'}</td>
                      <td className="py-2 pr-3">{qualityBadge(row.quality_status)}</td>
                      <td className="py-2 pr-3 font-mono">{row.walking_speed.value !== null ? `${row.walking_speed.value} m/s` : '—'}</td>
                      <td className="py-2 pr-3 font-mono">{row.cadence.value !== null ? `${row.cadence.value} spm` : '—'}</td>
                      <td className="py-2">
                        <Link href={`/sessions/${row.session_id}/results`} className="text-teal-700 font-semibold hover:underline">
                          View
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

export default function ProgressPage() {
  return (
    <Suspense fallback={<div className="p-16 text-center text-sm text-slate-400">Loading...</div>}>
      <ProgressContent />
    </Suspense>
  )
}
