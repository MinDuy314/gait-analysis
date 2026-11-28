"""Per-frame overlay data & 2D sagittal joint-angle builder (Feature 03).

All outputs are 2D monocular estimates, never ground-truth 3D kinematics.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.feature_extraction.video_feature_extractor import compute_2d_angle
from src.pose_estimation.landmark_schema import FramePose, Landmark

OVERLAY_SCHEMA_VERSION = "1.0.0"
MIN_DRAW_CONF = 0.25
MIN_ANGLE_CONF = 0.50

ANGLE_CONVENTIONS: Dict[str, Any] = {
    "hip_flexion_deg": "180 - 2D planar angle(shoulder, hip, knee) in sagittal (side) view; 0 = neutral, >0 = flexion.",
    "knee_flexion_deg": "max(0, 180 - 2D planar angle(hip, knee, ankle)) in sagittal (side) view; 0 = full extension, >0 = flexion.",
    "ankle_dorsiflexion_deg": "90 - 2D planar angle(knee, ankle, foot_index) in sagittal (side) view; >0 = dorsiflexion, <0 = plantarflexion. Requires tracked foot_index (None for YOLO COCO-17).",
    "limitation": "Estimated from monocular 2D video without camera calibration; subject to projection error and only computed for side-view recordings.",
}


def _valid_lm(lm: Optional[Landmark], min_conf: float) -> bool:
    return lm is not None and lm.is_visible and lm.confidence >= min_conf


def _triplet_angle(
    landmarks: Dict[str, Landmark],
    a_name: str,
    b_name: str,
    c_name: str,
    min_conf: float,
) -> Optional[float]:
    a = landmarks.get(a_name)
    b = landmarks.get(b_name)
    c = landmarks.get(c_name)
    if not (_valid_lm(a, min_conf) and _valid_lm(b, min_conf) and _valid_lm(c, min_conf)):
        return None
    return compute_2d_angle((a.x_px, a.y_px), (b.x_px, b.y_px), (c.x_px, c.y_px))


def compute_frame_joint_angles(
    frame_pose: FramePose,
    camera_view: str,
    min_conf: float = MIN_ANGLE_CONF,
) -> Dict[str, Dict[str, Optional[float]]]:
    """Compute left/right sagittal hip, knee, and ankle angles for a single frame.

    Returns ``None`` for non-side views or whenever any required landmark is missing
    or below ``min_conf``.
    """
    empty: Dict[str, Optional[float]] = {"hip": None, "knee": None, "ankle": None}
    if (camera_view or "").lower() != "side":
        return {"left": dict(empty), "right": dict(empty)}

    lms = frame_pose.landmarks
    out: Dict[str, Dict[str, Optional[float]]] = {}
    for side in ("left", "right"):
        hip_raw = _triplet_angle(lms, f"{side}_shoulder", f"{side}_hip", f"{side}_knee", min_conf)
        knee_raw = _triplet_angle(lms, f"{side}_hip", f"{side}_knee", f"{side}_ankle", min_conf)
        ankle_raw = _triplet_angle(lms, f"{side}_knee", f"{side}_ankle", f"{side}_foot_index", min_conf)

        out[side] = {
            "hip": round(180.0 - hip_raw, 1) if hip_raw is not None else None,
            "knee": round(max(0.0, 180.0 - knee_raw), 1) if knee_raw is not None else None,
            "ankle": round(90.0 - ankle_raw, 1) if ankle_raw is not None else None,
        }
    return out


def resolve_frame_phases(
    timestamp_s: float,
    gait_cycle_analysis: Optional[Dict[str, Any]],
) -> Dict[str, Optional[str]]:
    """Resolve left/right stance/swing and sub-phases at ``timestamp_s`` from valid cycles only."""
    res: Dict[str, Optional[str]] = {
        "left": "unavailable",
        "right": "unavailable",
        "left_subphase": None,
        "right_subphase": None,
    }
    if not gait_cycle_analysis:
        return res

    cycles = gait_cycle_analysis.get("cycles") or []
    for cyc in cycles:
        if cyc.get("status") != "valid":
            continue
        side = cyc.get("side")
        if side not in ("left", "right"):
            continue
        ic = cyc.get("ic_time_s")
        to = cyc.get("to_time_s")
        next_ic = cyc.get("next_ic_time_s")
        if ic is None or to is None or next_ic is None:
            continue
        if ic <= timestamp_s < to:
            res[side] = "stance"
        elif to <= timestamp_s < next_ic:
            res[side] = "swing"
        else:
            continue

        for sp in cyc.get("subphases") or []:
            if not sp.get("available"):
                continue
            sp_start = sp.get("start_time_s")
            sp_end = sp.get("end_time_s")
            if sp_start is not None and sp_end is not None and sp_start <= timestamp_s < sp_end:
                res[f"{side}_subphase"] = sp.get("name")
                break
    return res


def _pose_quality(frame_pose: FramePose, min_conf: float = MIN_DRAW_CONF) -> str:
    if not frame_pose.landmarks:
        return "missing"
    visible = [lm for lm in frame_pose.landmarks.values() if lm.is_visible and lm.confidence >= min_conf]
    if not visible:
        return "missing"
    mean_conf = sum(lm.confidence for lm in visible) / len(visible)
    return "good" if mean_conf >= 0.5 and len(visible) >= 6 else "low_confidence"


def build_overlay_payload(
    recording_id: str,
    session_id: str,
    poses: List[FramePose],
    gait_cycle_analysis: Any = None,
    camera_view: str = "side",
    fps: Optional[float] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    duration_s: Optional[float] = None,
    pose_model: Optional[str] = None,
    pose_model_version: Optional[str] = None,
) -> Dict[str, Any]:
    """Build the complete JSON-serializable overlay payload for a recording."""
    gca_dict: Optional[Dict[str, Any]] = None
    if gait_cycle_analysis is not None:
        if hasattr(gait_cycle_analysis, "model_dump"):
            gca_dict = gait_cycle_analysis.model_dump(mode="json")
        elif isinstance(gait_cycle_analysis, dict):
            gca_dict = gait_cycle_analysis

    frames: List[Dict[str, Any]] = []
    for p in poses:
        compact_lms: Dict[str, List[float]] = {}
        for name, lm in p.landmarks.items():
            if lm.is_visible and lm.confidence >= MIN_DRAW_CONF:
                compact_lms[name] = [
                    round(float(lm.x_norm), 4),
                    round(float(lm.y_norm), 4),
                    round(float(lm.confidence), 3),
                ]
        frames.append({
            "frame_index": int(p.frame_index),
            "timestamp_s": round(float(p.timestamp_s), 4),
            "pose_quality": _pose_quality(p),
            "landmarks": compact_lms,
            "angles": compute_frame_joint_angles(p, camera_view),
            "phases": resolve_frame_phases(float(p.timestamp_s), gca_dict),
        })

    timeline = {
        "status": gca_dict.get("status", "unavailable") if gca_dict else "unavailable",
        "events": gca_dict.get("events", []) if gca_dict else [],
        "cycles": gca_dict.get("cycles", []) if gca_dict else [],
        "phase_metrics": gca_dict.get("phase_metrics", []) if gca_dict else [],
        "warnings": gca_dict.get("warnings", []) if gca_dict else [],
    }

    return {
        "schema_version": OVERLAY_SCHEMA_VERSION,
        "is_estimated": True,
        "has_frame_poses": len(frames) > 0,
        "recording_id": recording_id,
        "session_id": session_id,
        "camera_view": camera_view,
        "fps": fps,
        "width": width,
        "height": height,
        "duration_s": duration_s,
        "pose_model": pose_model,
        "pose_model_version": pose_model_version,
        "angle_conventions": ANGLE_CONVENTIONS,
        "frames": frames,
        "timeline": timeline,
    }


def save_overlay_data(payload: Dict[str, Any], output_path: Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload), encoding="utf-8")
    return output_path
