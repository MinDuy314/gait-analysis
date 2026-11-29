'use client'

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import api, { getApiErrorMessage } from '@/lib/api-client'
import { observationsApi, recordingsApi } from '@/lib/api'
import type {
  ClinicalObservation,
  OverlayDataResponse,
  OverlayFrame,
} from '@/types/api'
import {
  Play,
  Pause,
  SkipBack,
  SkipForward,
  Maximize2,
  Minimize2,
  Download,
  MessageSquarePlus,
  Trash2,
  Edit3,
  AlertCircle,
  Layers,
  Video,
  Check,
  X,
} from 'lucide-react'

interface Props {
  recordingId: string
  annotationStatus?: string | null
  isClinician: boolean
  currentUserId?: string
  currentUserRole?: string
  isVi?: boolean
}

type LayerKey =
  | 'skeleton'
  | 'legTracking'
  | 'phaseIndicators'
  | 'jointAngles'
  | 'eventMarkers'
  | 'trajectories'

const SKELETON_EDGES: Array<[string, string]> = [
  ['left_eye', 'right_eye'],
  ['nose', 'left_eye'],
  ['nose', 'right_eye'],
  ['left_shoulder', 'right_shoulder'],
  ['left_shoulder', 'left_elbow'],
  ['right_shoulder', 'right_elbow'],
  ['left_elbow', 'left_wrist'],
  ['right_elbow', 'right_wrist'],
  ['left_shoulder', 'left_hip'],
  ['right_shoulder', 'right_hip'],
  ['left_hip', 'right_hip'],
  ['left_hip', 'left_knee'],
  ['right_hip', 'right_knee'],
  ['left_knee', 'left_ankle'],
  ['right_knee', 'right_ankle'],
  ['left_ankle', 'left_heel'],
  ['right_ankle', 'right_heel'],
  ['left_ankle', 'left_foot_index'],
  ['right_ankle', 'right_foot_index'],
]

const LEFT_LEG_EDGES: Array<[string, string]> = [
  ['left_hip', 'left_knee'],
  ['left_knee', 'left_ankle'],
  ['left_ankle', 'left_heel'],
  ['left_ankle', 'left_foot_index'],
]

const RIGHT_LEG_EDGES: Array<[string, string]> = [
  ['right_hip', 'right_knee'],
  ['right_knee', 'right_ankle'],
  ['right_ankle', 'right_heel'],
  ['right_ankle', 'right_foot_index'],
]

function findNearestFrame(
  frames: OverlayFrame[],
  t: number,
  maxDeltaS: number,
): OverlayFrame | null {
  if (!frames.length) return null
  let lo = 0
  let hi = frames.length - 1
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    if (frames[mid].timestamp_s < t) lo = mid + 1
    else hi = mid
  }
  let best = frames[lo]
  if (lo > 0 && Math.abs(frames[lo - 1].timestamp_s - t) < Math.abs(best.timestamp_s - t)) {
    best = frames[lo - 1]
  }
  return Math.abs(best.timestamp_s - t) <= maxDeltaS ? best : null
}

function phaseBadgeClass(phase: string): string {
  if (phase === 'stance') return 'bg-emerald-100 text-emerald-800 border-emerald-300'
  if (phase === 'swing') return 'bg-amber-100 text-amber-800 border-amber-300'
  return 'bg-slate-100 text-slate-600 border-slate-300'
}

export default function InteractiveGaitVideoPlayer({
  recordingId,
  annotationStatus,
  isClinician,
  currentUserId,
  currentUserRole,
  isVi = false,
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const stageRef = useRef<HTMLDivElement | null>(null)
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)

  const [videoBlobUrl, setVideoBlobUrl] = useState<string | null>(null)
  const [videoLoading, setVideoLoading] = useState(true)
  const [videoError, setVideoError] = useState<string | null>(null)

  const [overlay, setOverlay] = useState<OverlayDataResponse | null>(null)
  const [observations, setObservations] = useState<ClinicalObservation[]>([])

  const [isPlaying, setIsPlaying] = useState(false)
  const [currentTime, setCurrentTime] = useState(0)
  const [duration, setDuration] = useState(0)
  const [playbackRate, setPlaybackRate] = useState<0.25 | 0.5 | 1>(1)
  const [isFullscreen, setIsFullscreen] = useState(false)

  const [layers, setLayers] = useState<Record<LayerKey, boolean>>({
    skeleton: true,
    legTracking: true,
    phaseIndicators: true,
    jointAngles: true,
    eventMarkers: true,
    trajectories: false,
  })

  // Observation form state
  const [showObsForm, setShowObsForm] = useState(false)
  const [editingObsId, setEditingObsId] = useState<string | null>(null)
  const [obsTimestamp, setObsTimestamp] = useState(0)
  const [obsPhase, setObsPhase] = useState<string>('unspecified')
  const [obsLeg, setObsLeg] = useState<string>('none')
  const [obsText, setObsText] = useState('')
  const [obsSaving, setObsSaving] = useState(false)
  const [obsError, setObsError] = useState<string | null>(null)

  // Load original video (fallback to annotated-video if original 404s)
  useEffect(() => {
    let cancelled = false
    let blobUrl: string | null = null

    const fetchVideo = async () => {
      try {
        const res = await api.get(`/api/v1/recordings/${recordingId}/original-video`, {
          responseType: 'blob',
        })
        if (cancelled) return
        if (!res.data || res.data.size === 0) throw new Error('Empty video')
        blobUrl = window.URL.createObjectURL(res.data)
        setVideoBlobUrl(blobUrl)
        setVideoLoading(false)
      } catch (err: unknown) {
        if (cancelled) return
        if (annotationStatus === 'completed') {
          try {
            const res2 = await api.get(`/api/v1/recordings/${recordingId}/annotated-video`, {
              responseType: 'blob',
            })
            if (cancelled) return
            blobUrl = window.URL.createObjectURL(new Blob([res2.data], { type: 'video/mp4' }))
            setVideoBlobUrl(blobUrl)
            setVideoLoading(false)
            return
          } catch {}
        }
        const isAuthError = typeof err === 'object' && err !== null && 'response' in err && (err as { response?: { status?: number } }).response?.status === 403
        setVideoError(
          isAuthError
            ? isVi ? 'Không có quyền truy cập video.' : 'Unauthorized to view this video.'
            : isVi ? 'Không thể tải video gốc.' : 'Failed to load video stream.',
        )
        setVideoLoading(false)
      }
    }

    fetchVideo()
    return () => {
      cancelled = true
      if (blobUrl) window.URL.revokeObjectURL(blobUrl)
    }
  }, [recordingId, annotationStatus, isVi])

  // Load overlay JSON & observations
  useEffect(() => {
    let cancelled = false
    recordingsApi
      .getOverlayData(recordingId)
      .then((d) => {
        if (!cancelled) setOverlay(d)
      })
      .catch(() => {
        if (!cancelled) setOverlay(null)
      })
    observationsApi
      .list(recordingId)
      .then((list) => {
        if (!cancelled) setObservations(Array.isArray(list) ? list : [])
      })
      .catch(() => {
        if (!cancelled) setObservations([])
      })
    return () => {
      cancelled = true
    }
  }, [recordingId])

  const effectiveFps = overlay?.fps && overlay.fps > 0 ? overlay.fps : 30
  const maxStalenessS = Math.max(2 / effectiveFps, 0.15)
  const totalDuration = duration > 0 ? duration : overlay?.duration_s || 0

  const currentFrame = useMemo(() => {
    if (!overlay?.frames?.length) return null
    return findNearestFrame(overlay.frames, currentTime, maxStalenessS)
  }, [overlay, currentTime, maxStalenessS])

  // Draw canvas overlay synchronized with currentTime & video element rect
  const drawOverlay = useCallback(() => {
    const canvas = canvasRef.current
    const video = videoRef.current
    const stage = stageRef.current
    if (!canvas || !video || !stage) return

    const rect = stage.getBoundingClientRect()
    if (rect.width <= 0 || rect.height <= 0) return
    if (canvas.width !== Math.round(rect.width) || canvas.height !== Math.round(rect.height)) {
      canvas.width = Math.round(rect.width)
      canvas.height = Math.round(rect.height)
    }

    const ctx = canvas.getContext('2d')
    if (!ctx) return
    ctx.clearRect(0, 0, canvas.width, canvas.height)

    if (!overlay?.has_frame_poses || !currentFrame || currentFrame.pose_quality === 'missing') {
      return
    }

    // Compute letterbox-aware video draw box
    const vw = video.videoWidth || overlay.width || canvas.width
    const vh = video.videoHeight || overlay.height || canvas.height
    const scale = Math.min(canvas.width / vw, canvas.height / vh)
    const drawW = vw * scale
    const drawH = vh * scale
    const offX = (canvas.width - drawW) / 2
    const offY = (canvas.height - drawH) / 2

    const toPx = (pt: [number, number, number]): [number, number] => [
      offX + pt[0] * drawW,
      offY + pt[1] * drawH,
    ]

    const lms = currentFrame.landmarks

    // 1. Trajectories (last 1.0s of ankles/knees)
    if (layers.trajectories && overlay.frames.length > 1) {
      const tStart = currentTime - 1.0
      const recent = overlay.frames.filter(
        (f) => f.timestamp_s >= tStart && f.timestamp_s <= currentTime && f.pose_quality !== 'missing',
      )
      const drawTrail = (lmName: string, color: string) => {
        ctx.beginPath()
        let started = false
        for (const f of recent) {
          const pt = f.landmarks[lmName]
          if (!pt) continue
          const [x, y] = toPx(pt)
          if (!started) {
            ctx.moveTo(x, y)
            started = true
          } else {
            ctx.lineTo(x, y)
          }
        }
        if (started) {
          ctx.strokeStyle = color
          ctx.lineWidth = 2
          ctx.stroke()
        }
      }
      drawTrail('left_ankle', 'rgba(59, 130, 246, 0.7)')
      drawTrail('right_ankle', 'rgba(244, 63, 94, 0.7)')
    }

    // 2. Full skeleton
    if (layers.skeleton) {
      ctx.lineWidth = 2
      ctx.strokeStyle = 'rgba(34, 211, 238, 0.85)'
      for (const [a, b] of SKELETON_EDGES) {
        if (lms[a] && lms[b]) {
          const [ax, ay] = toPx(lms[a])
          const [bx, by] = toPx(lms[b])
          ctx.beginPath()
          ctx.moveTo(ax, ay)
          ctx.lineTo(bx, by)
          ctx.stroke()
        }
      }
      for (const pt of Object.values(lms)) {
        const [x, y] = toPx(pt)
        ctx.beginPath()
        ctx.arc(x, y, 3.5, 0, Math.PI * 2)
        ctx.fillStyle = pt[2] >= 0.7 ? '#22c55e' : pt[2] >= 0.5 ? '#eab308' : '#f97316'
        ctx.fill()
      }
    }

    // 3. Left/Right leg tracking highlight
    if (layers.legTracking) {
      const drawLeg = (edges: Array<[string, string]>, color: string) => {
        ctx.lineWidth = 3.5
        ctx.strokeStyle = color
        for (const [a, b] of edges) {
          if (lms[a] && lms[b]) {
            const [ax, ay] = toPx(lms[a])
            const [bx, by] = toPx(lms[b])
            ctx.beginPath()
            ctx.moveTo(ax, ay)
            ctx.lineTo(bx, by)
            ctx.stroke()
          }
        }
      }
      drawLeg(LEFT_LEG_EDGES, '#3b82f6')
      drawLeg(RIGHT_LEG_EDGES, '#f43f5e')
    }

    // 4. Joint angle labels on canvas
    if (layers.jointAngles) {
      ctx.font = 'bold 11px ui-monospace, SFMono-Regular, monospace'
      const drawAngle = (lmName: string, label: string, val: number | null, color: string) => {
        if (val === null || !lms[lmName]) return
        const [x, y] = toPx(lms[lmName])
        const text = `${label} ${val.toFixed(0)}°`
        const w = ctx.measureText(text).width + 8
        ctx.fillStyle = 'rgba(15, 23, 42, 0.78)'
        ctx.fillRect(x + 6, y - 10, w, 16)
        ctx.fillStyle = color
        ctx.fillText(text, x + 10, y + 2)
      }
      drawAngle('left_hip', 'L-Hip', currentFrame.angles.left.hip, '#93c5fd')
      drawAngle('left_knee', 'L-Knee', currentFrame.angles.left.knee, '#93c5fd')
      drawAngle('left_ankle', 'L-Ank', currentFrame.angles.left.ankle, '#93c5fd')
      drawAngle('right_hip', 'R-Hip', currentFrame.angles.right.hip, '#fda4af')
      drawAngle('right_knee', 'R-Knee', currentFrame.angles.right.knee, '#fda4af')
      drawAngle('right_ankle', 'R-Ank', currentFrame.angles.right.ankle, '#fda4af')
    }

    // 5. Phase indicators badge on canvas
    if (layers.phaseIndicators) {
      const lText = `L: ${currentFrame.phases.left.toUpperCase()}`
      const rText = `R: ${currentFrame.phases.right.toUpperCase()}`
      ctx.font = 'bold 11px sans-serif'
      ctx.fillStyle = 'rgba(15, 23, 42, 0.8)'
      ctx.fillRect(10, 10, 210, 24)
      ctx.fillStyle = currentFrame.phases.left === 'stance' ? '#34d399' : currentFrame.phases.left === 'swing' ? '#fbbf24' : '#94a3b8'
      ctx.fillText(lText, 18, 26)
      ctx.fillStyle = currentFrame.phases.right === 'stance' ? '#34d399' : currentFrame.phases.right === 'swing' ? '#fbbf24' : '#94a3b8'
      ctx.fillText(rText, 115, 26)
    }

    // 6. Active gait event marker callout
    if (layers.eventMarkers && overlay.timeline.events.length > 0) {
      const activeEv = overlay.timeline.events.find(
        (ev) => Math.abs(ev.timestamp_s - currentTime) <= 0.08,
      )
      if (activeEv) {
        const label = `${activeEv.side.toUpperCase()} ${activeEv.event_type.replace('_', ' ').toUpperCase()}`
        ctx.font = 'bold 12px sans-serif'
        const tw = ctx.measureText(label).width + 16
        ctx.fillStyle = 'rgba(13, 148, 136, 0.92)'
        ctx.fillRect(canvas.width - tw - 12, 10, tw, 24)
        ctx.fillStyle = '#ffffff'
        ctx.fillText(label, canvas.width - tw - 4, 26)
      }
    }
  }, [overlay, currentFrame, currentTime, layers])

  useEffect(() => {
    drawOverlay()
  }, [drawOverlay])

  useEffect(() => {
    const stage = stageRef.current
    if (!stage || typeof ResizeObserver === 'undefined') return
    const obs = new ResizeObserver(() => drawOverlay())
    obs.observe(stage)
    return () => obs.disconnect()
  }, [drawOverlay])

  // Video playback handlers
  const togglePlay = () => {
    const v = videoRef.current
    if (!v) return
    if (v.paused) {
      v.play().catch(() => null)
    } else {
      v.pause()
    }
  }

  const seekTo = (t: number) => {
    const v = videoRef.current
    if (!v) return
    const clamped = Math.max(0, Math.min(t, totalDuration || t))
    v.currentTime = clamped
    setCurrentTime(clamped)
  }

  const stepFrame = (dir: -1 | 1) => {
    const v = videoRef.current
    if (!v) return
    v.pause()
    seekTo(v.currentTime + dir * (1 / effectiveFps))
  }

  const changeSpeed = (rate: 0.25 | 0.5 | 1) => {
    setPlaybackRate(rate)
    if (videoRef.current) videoRef.current.playbackRate = rate
  }

  const toggleFullscreen = () => {
    const el = containerRef.current
    if (!el) return
    if (!document.fullscreenElement) {
      el.requestFullscreen?.().then(() => setIsFullscreen(true)).catch(() => null)
    } else {
      document.exitFullscreen?.().then(() => setIsFullscreen(false)).catch(() => null)
    }
  }

  const downloadBlobEndpoint = async (url: string, filename: string) => {
    try {
      const res = await api.get(url, { responseType: 'blob' })
      const u = window.URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = u
      a.download = filename
      document.body.appendChild(a)
      a.click()
      a.remove()
      window.URL.revokeObjectURL(u)
    } catch {
      alert(isVi ? 'Không thể tải tệp.' : 'Download failed.')
    }
  }

  const openAddObservation = () => {
    videoRef.current?.pause()
    setEditingObsId(null)
    setObsTimestamp(Number(currentTime.toFixed(2)))
    const detectedPhase =
      currentFrame?.phases.left && currentFrame.phases.left !== 'unavailable'
        ? currentFrame.phases.left
        : currentFrame?.phases.right && currentFrame.phases.right !== 'unavailable'
        ? currentFrame.phases.right
        : 'unspecified'
    setObsPhase(detectedPhase)
    setObsLeg('none')
    setObsText('')
    setObsError(null)
    setShowObsForm(true)
  }

  const openEditObservation = (obs: ClinicalObservation) => {
    videoRef.current?.pause()
    setEditingObsId(obs.id)
    setObsTimestamp(Number(obs.timestamp_s.toFixed(2)))
    setObsPhase(obs.gait_phase || 'unspecified')
    setObsLeg(obs.leg || 'none')
    setObsText(obs.observation_text)
    setObsError(null)
    setShowObsForm(true)
  }

  const saveObservation = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!obsText.trim()) {
      setObsError(isVi ? 'Vui lòng nhập nội dung quan sát.' : 'Observation text is required.')
      return
    }
    setObsSaving(true)
    setObsError(null)
    try {
      if (editingObsId) {
        const updated = await observationsApi.update(editingObsId, {
          timestamp_s: obsTimestamp,
          gait_phase: obsPhase,
          leg: obsLeg,
          observation_text: obsText.trim(),
        })
        setObservations((prev) =>
          prev.map((o) => (o.id === editingObsId ? updated : o)).sort((a, b) => a.timestamp_s - b.timestamp_s),
        )
      } else {
        const created = await observationsApi.create(recordingId, {
          timestamp_s: obsTimestamp,
          gait_phase: obsPhase,
          leg: obsLeg,
          observation_text: obsText.trim(),
        })
        setObservations((prev) => [...prev, created].sort((a, b) => a.timestamp_s - b.timestamp_s))
      }
      setShowObsForm(false)
    } catch (err: unknown) {
      setObsError(getApiErrorMessage(err, isVi ? 'Lưu thất bại.' : 'Failed to save observation.'))
    } finally {
      setObsSaving(false)
    }
  }

  const deleteObservation = async (id: string) => {
    try {
      await observationsApi.delete(id)
      setObservations((prev) => prev.filter((o) => o.id !== id))
    } catch {
      alert(isVi ? 'Không thể xóa quan sát.' : 'Failed to delete observation.')
    }
  }

  const toggleLayer = (key: LayerKey) => {
    setLayers((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  return (
    <div ref={containerRef} className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
      {/* Header */}
      <div className="p-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Video className="w-4 h-4 text-teal-600" />
          <span className="font-bold text-sm text-slate-900">
            {isVi ? 'Trình phát Video Dáng đi Tương tác' : 'Interactive Clinical Gait Video Player'}
          </span>
        </div>
        <div className="flex items-center gap-2 text-[11px]">
          <span className="px-2 py-0.5 rounded-md bg-teal-50 text-teal-700 font-semibold border border-teal-200">
            {overlay?.pose_model ? overlay.pose_model.toUpperCase() : '2D POSE'}
          </span>
          <span className="px-2 py-0.5 rounded-md bg-amber-50 text-amber-800 font-medium border border-amber-200">
            {isVi ? 'Ước tính 2D' : '2D Estimated'}
          </span>
        </div>
      </div>

      {/* Video + Canvas Stage */}
      <div ref={stageRef} className="bg-black aspect-video relative flex items-center justify-center overflow-hidden">
        {videoLoading ? (
          <div className="p-8 text-center text-slate-300 space-y-2">
            <div className="w-6 h-6 border-2 border-teal-500 border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-xs">{isVi ? 'Đang tải video...' : 'Loading video...'}</p>
          </div>
        ) : videoError ? (
          <div className="p-8 text-center text-rose-300 space-y-2">
            <AlertCircle className="w-6 h-6 mx-auto text-rose-400" />
            <p className="text-xs">{videoError}</p>
          </div>
        ) : videoBlobUrl ? (
          <>
            <video
              ref={videoRef}
              src={videoBlobUrl}
              playsInline
              className="w-full h-full object-contain"
              onPlay={() => setIsPlaying(true)}
              onPause={() => setIsPlaying(false)}
              onTimeUpdate={() => setCurrentTime(videoRef.current?.currentTime || 0)}
              onLoadedMetadata={() => {
                if (videoRef.current) {
                  setDuration(videoRef.current.duration || 0)
                  videoRef.current.playbackRate = playbackRate
                }
              }}
            />
            <canvas
              ref={canvasRef}
              className="absolute inset-0 w-full h-full pointer-events-none"
            />
          </>
        ) : null}
      </div>

      {/* Playback Controls */}
      <div className="px-4 py-2.5 bg-slate-900 text-slate-100 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={togglePlay}
            className="p-1.5 rounded-lg bg-teal-600 hover:bg-teal-500 text-white transition"
            title={isPlaying ? 'Pause' : 'Play'}
          >
            {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
          </button>
          <button
            type="button"
            onClick={() => stepFrame(-1)}
            className="px-2 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 font-mono text-[11px]"
            title="Previous frame"
          >
            <SkipBack className="w-3.5 h-3.5 inline mr-0.5" />-1f
          </button>
          <button
            type="button"
            onClick={() => stepFrame(1)}
            className="px-2 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 font-mono text-[11px]"
            title="Next frame"
          >
            +1f<SkipForward className="w-3.5 h-3.5 inline ml-0.5" />
          </button>
          <span className="ml-2 font-mono text-[11px] text-slate-300">
            {currentTime.toFixed(2)}s / {totalDuration.toFixed(2)}s
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          {([0.25, 0.5, 1] as const).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => changeSpeed(r)}
              className={`px-2 py-1 rounded-md font-mono text-[11px] transition ${
                playbackRate === r ? 'bg-teal-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              {r}x
            </button>
          ))}
          <button
            type="button"
            onClick={toggleFullscreen}
            className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 ml-1"
            title="Toggle fullscreen"
          >
            {isFullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>

      {/* Synchronized Gait Timeline */}
      <div className="p-4 bg-slate-50 border-b border-slate-200 space-y-2.5">
        <div className="flex items-center justify-between text-[11px] text-slate-600">
          <span className="font-semibold uppercase tracking-wider">
            {isVi ? 'Dòng thời gian Chu kỳ Dáng đi' : 'Synchronized Gait Timeline'}
          </span>
          <span>
            {isVi ? 'Nhấp vào mốc sự kiện để tua tới' : 'Click timeline or event markers to seek'}
          </span>
        </div>

        <div
          className="relative h-12 bg-white border border-slate-200 rounded-xl overflow-hidden cursor-pointer select-none"
          onClick={(e) => {
            if (totalDuration <= 0) return
            const rect = e.currentTarget.getBoundingClientRect()
            const frac = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
            seekTo(frac * totalDuration)
          }}
        >
          {/* Left & Right Cycle Bars */}
          {totalDuration > 0 &&
            overlay?.timeline.cycles
              .filter((c) => c.status === 'valid')
              .map((c, idx) => {
                const top = c.side === 'left' ? 'top-1' : 'top-6'
                const stanceLeft = (c.ic_time_s / totalDuration) * 100
                const stanceW = c.to_time_s ? ((c.to_time_s - c.ic_time_s) / totalDuration) * 100 : 0
                const swingLeft = c.to_time_s ? (c.to_time_s / totalDuration) * 100 : 0
                const swingW = c.to_time_s ? ((c.next_ic_time_s - c.to_time_s) / totalDuration) * 100 : 0
                return (
                  <React.Fragment key={`${c.side}-${c.cycle_index}-${idx}`}>
                    {stanceW > 0 && (
                      <div
                        className={`absolute ${top} h-4 bg-emerald-200/80 border border-emerald-400 rounded-xs text-[9px] font-semibold text-emerald-900 flex items-center justify-center overflow-hidden`}
                        style={{ left: `${stanceLeft}%`, width: `${stanceW}%` }}
                        title={`${c.side} stance`}
                      >
                        {c.side[0].toUpperCase()} Stance
                      </div>
                    )}
                    {swingW > 0 && (
                      <div
                        className={`absolute ${top} h-4 bg-amber-200/80 border border-amber-400 rounded-xs text-[9px] font-semibold text-amber-900 flex items-center justify-center overflow-hidden`}
                        style={{ left: `${swingLeft}%`, width: `${swingW}%` }}
                        title={`${c.side} swing`}
                      >
                        {c.side[0].toUpperCase()} Swing
                      </div>
                    )}
                  </React.Fragment>
                )
              })}

          {/* Event Markers */}
          {totalDuration > 0 &&
            overlay?.timeline.events.map((ev, idx) => {
              const leftPct = (ev.timestamp_s / totalDuration) * 100
              return (
                <button
                  key={`${ev.side}-${ev.event_type}-${idx}`}
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation()
                    seekTo(ev.timestamp_s)
                  }}
                  title={`${ev.side} ${ev.event_type.replace('_', ' ')} @ ${ev.timestamp_s.toFixed(2)}s`}
                  className={`absolute top-0 bottom-0 w-1.5 -ml-0.75 ${
                    ev.event_type === 'initial_contact' ? 'bg-teal-600' : 'bg-indigo-500'
                  } hover:scale-x-150 transition`}
                  style={{ left: `${leftPct}%` }}
                />
              )
            })}

          {/* Observation Pins */}
          {totalDuration > 0 &&
            observations.map((obs) => (
              <button
                key={obs.id}
                type="button"
                onClick={(e) => {
                  e.stopPropagation()
                  seekTo(obs.timestamp_s)
                }}
                title={`${obs.timestamp_s.toFixed(2)}s: ${obs.observation_text}`}
                className="absolute bottom-0 w-2.5 h-2.5 -ml-1.25 rounded-full bg-rose-500 border border-white shadow-xs"
                style={{ left: `${(obs.timestamp_s / totalDuration) * 100}%` }}
              />
            ))}

          {/* Playhead */}
          {totalDuration > 0 && (
            <div
              className="absolute top-0 bottom-0 w-0.5 bg-slate-900 pointer-events-none"
              style={{ left: `${(currentTime / totalDuration) * 100}%` }}
            />
          )}
        </div>

        {/* Live Phase & Joint Angle Readout */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
          <div className="flex items-center gap-2 bg-white px-3 py-2 rounded-xl border border-slate-200">
            <span className="font-semibold text-slate-700">{isVi ? 'Pha hiện tại:' : 'Current Phases:'}</span>
            <span className={`px-2 py-0.5 rounded-full border font-semibold ${phaseBadgeClass(currentFrame?.phases.left || 'unavailable')}`}>
              L: {currentFrame?.phases.left || 'unavailable'}
            </span>
            <span className={`px-2 py-0.5 rounded-full border font-semibold ${phaseBadgeClass(currentFrame?.phases.right || 'unavailable')}`}>
              R: {currentFrame?.phases.right || 'unavailable'}
            </span>
          </div>
          <div className="flex items-center justify-between bg-white px-3 py-2 rounded-xl border border-slate-200 font-mono text-[11px]">
            <span>
              L-Knee: {currentFrame?.angles.left.knee !== null && currentFrame?.angles.left.knee !== undefined ? `${currentFrame.angles.left.knee}°` : '—'}
              {' · '}
              R-Knee: {currentFrame?.angles.right.knee !== null && currentFrame?.angles.right.knee !== undefined ? `${currentFrame.angles.right.knee}°` : '—'}
            </span>
            <span className="text-slate-400 font-sans">
              {overlay?.camera_view !== 'side' ? (isVi ? 'Chỉ đo góc từ góc nghiêng' : 'Side view only') : '2D Est.'}
            </span>
          </div>
        </div>
      </div>

      {/* Layer Toggles & Export Bar */}
      <div className="p-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-500 mr-1">
            <Layers className="w-3.5 h-3.5" />
            {isVi ? 'Lớp hiển thị:' : 'Layers:'}
          </span>
          {(
            [
              ['skeleton', isVi ? 'Khung xương' : 'Skeleton'],
              ['legTracking', isVi ? 'Hai chân' : 'L/R Legs'],
              ['phaseIndicators', isVi ? 'Pha bước' : 'Phases'],
              ['jointAngles', isVi ? 'Góc khớp' : 'Joint Angles'],
              ['eventMarkers', isVi ? 'Sự kiện' : 'Events'],
              ['trajectories', isVi ? 'Quỹ đạo' : 'Trajectories'],
            ] as Array<[LayerKey, string]>
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => toggleLayer(key)}
              className={`px-2.5 py-1 rounded-lg border text-[11px] font-medium transition ${
                layers[key]
                  ? 'bg-teal-50 border-teal-300 text-teal-800'
                  : 'bg-white border-slate-200 text-slate-500 hover:text-slate-700'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() =>
              downloadBlobEndpoint(
                `/api/v1/recordings/${recordingId}/original-video`,
                `original_${recordingId}.mp4`,
              )
            }
            className="text-[11px] font-semibold text-slate-700 hover:text-teal-700 flex items-center gap-1"
          >
            <Download className="w-3.5 h-3.5" />
            <span>{isVi ? 'Video gốc' : 'Original'}</span>
          </button>
          {annotationStatus === 'completed' && (
            <button
              type="button"
              onClick={() =>
                downloadBlobEndpoint(
                  `/api/v1/recordings/${recordingId}/annotated-video`,
                  `annotated_${recordingId}.mp4`,
                )
              }
              className="text-[11px] font-semibold text-teal-700 hover:underline flex items-center gap-1"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{isVi ? 'Video chú thích MP4' : 'Annotated MP4'}</span>
            </button>
          )}
          <button
            type="button"
            onClick={() =>
              downloadBlobEndpoint(
                `/api/v1/recordings/${recordingId}/observations/export?format=csv`,
                `observations_${recordingId}.csv`,
              )
            }
            className="text-[11px] font-semibold text-slate-700 hover:text-teal-700 flex items-center gap-1"
          >
            <Download className="w-3.5 h-3.5" />
            <span>{isVi ? 'Xuất ghi chú CSV' : 'Observations CSV'}</span>
          </button>
        </div>
      </div>

      {/* Clinical Observations Panel */}
      <div className="p-4 space-y-3">
        <div className="flex items-center justify-between">
          <h4 className="text-xs font-bold text-slate-800 uppercase tracking-wider">
            {isVi ? 'Ghi chú Lâm sàng theo Thời điểm' : 'Timestamped Clinical Observations'} ({observations.length})
          </h4>
          {isClinician && (
            <button
              type="button"
              onClick={openAddObservation}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold transition"
            >
              <MessageSquarePlus className="w-3.5 h-3.5" />
              <span>{isVi ? 'Thêm ghi chú tại thời điểm này' : 'Add Observation at Current Time'}</span>
            </button>
          )}
        </div>

        {showObsForm && isClinician && (
          <form onSubmit={saveObservation} className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-2.5 text-xs">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <label className="space-y-1">
                <span className="font-semibold text-slate-600 block">Time (s)</span>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={obsTimestamp}
                  onChange={(e) => setObsTimestamp(Number(e.target.value))}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white font-mono"
                />
              </label>
              <label className="space-y-1">
                <span className="font-semibold text-slate-600 block">Gait Phase</span>
                <select
                  value={obsPhase}
                  onChange={(e) => setObsPhase(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white"
                >
                  <option value="unspecified">Unspecified</option>
                  <option value="stance">Stance</option>
                  <option value="swing">Swing</option>
                  <option value="double_support">Double Support</option>
                  <option value="initial_contact">Initial Contact</option>
                  <option value="loading_response">Loading Response</option>
                  <option value="midstance">Midstance</option>
                  <option value="terminal_stance">Terminal Stance</option>
                  <option value="pre_swing">Pre-swing</option>
                  <option value="initial_swing">Initial Swing</option>
                  <option value="midswing">Midswing</option>
                  <option value="terminal_swing">Terminal Swing</option>
                </select>
              </label>
              <label className="space-y-1">
                <span className="font-semibold text-slate-600 block">Leg</span>
                <select
                  value={obsLeg}
                  onChange={(e) => setObsLeg(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white"
                >
                  <option value="none">None / General</option>
                  <option value="left">Left</option>
                  <option value="right">Right</option>
                  <option value="bilateral">Bilateral</option>
                </select>
              </label>
            </div>
            <textarea
              rows={2}
              value={obsText}
              onChange={(e) => setObsText(e.target.value)}
              placeholder={isVi ? 'Nhập nhận xét lâm sàng...' : 'Enter clinical observation...'}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            />
            {obsError && <p className="text-rose-600 text-[11px]">{obsError}</p>}
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowObsForm(false)}
                className="px-3 py-1.5 rounded-lg border border-slate-300 text-slate-600 hover:bg-slate-100 flex items-center gap-1"
              >
                <X className="w-3.5 h-3.5" />
                {isVi ? 'Hủy' : 'Cancel'}
              </button>
              <button
                type="submit"
                disabled={obsSaving}
                className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-semibold flex items-center gap-1 disabled:opacity-50"
              >
                <Check className="w-3.5 h-3.5" />
                {obsSaving ? (isVi ? 'Đang lưu...' : 'Saving...') : isVi ? 'Lưu' : 'Save'}
              </button>
            </div>
          </form>
        )}

        {observations.length === 0 ? (
          <p className="text-xs text-slate-400 italic">
            {isVi ? 'Chưa có ghi chú lâm sàng nào cho video này.' : 'No clinical observations recorded yet.'}
          </p>
        ) : (
          <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
            {observations.map((obs) => {
              const canModify =
                isClinician && (currentUserRole === 'administrator' || obs.clinician_id === currentUserId)
              return (
                <div
                  key={obs.id}
                  className="p-2.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:border-teal-300 transition flex items-start justify-between gap-2 text-xs"
                >
                  <button
                    type="button"
                    onClick={() => seekTo(obs.timestamp_s)}
                    className="text-left flex-1 space-y-1"
                  >
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-mono font-semibold text-teal-700">
                        {obs.timestamp_s.toFixed(2)}s
                      </span>
                      {obs.gait_phase && obs.gait_phase !== 'unspecified' && (
                        <span className="px-1.5 py-0.5 rounded bg-teal-50 text-teal-800 border border-teal-200 text-[10px] font-medium">
                          {obs.gait_phase.replace(/_/g, ' ')}
                        </span>
                      )}
                      {obs.leg && obs.leg !== 'none' && (
                        <span className="px-1.5 py-0.5 rounded bg-slate-200 text-slate-700 text-[10px] font-medium capitalize">
                          {obs.leg}
                        </span>
                      )}
                      {obs.clinician_name && (
                        <span className="text-[10px] text-slate-400">by {obs.clinician_name}</span>
                      )}
                    </div>
                    <p className="text-slate-700">{obs.observation_text}</p>
                  </button>
                  {canModify && (
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        type="button"
                        onClick={() => openEditObservation(obs)}
                        className="p-1 text-slate-400 hover:text-teal-700"
                        title="Edit"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteObservation(obs.id)}
                        className="p-1 text-slate-400 hover:text-rose-600"
                        title="Delete"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
