"""Video-based biomechanical feature extraction with view-specific geometry and QC."""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from pydantic import BaseModel, Field

from src.gait_events.gait_cycle_segmenter import GaitCycle, normalize_cycle_trajectory
from src.pose_estimation.landmark_schema import FramePose


def compute_2d_angle(
    p_proximal: Tuple[float, float],
    p_vertex: Tuple[float, float],
    p_distal: Tuple[float, float],
) -> float:
    """
    Calculate 2D planar angle at vertex between proximal and distal segments (in degrees).
    """
    v1 = np.array([p_proximal[0] - p_vertex[0], p_proximal[1] - p_vertex[1]], dtype=np.float64)
    v2 = np.array([p_distal[0] - p_vertex[0], p_distal[1] - p_vertex[1]], dtype=np.float64)

    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)
    if norm1 < 1e-4 or norm2 < 1e-4:
        return 0.0

    cosine = np.clip(np.dot(v1, v2) / (norm1 * norm2), -1.0, 1.0)
    angle_rad = np.arccos(cosine)
    return float(np.degrees(angle_rad))


class VideoGaitFeature(BaseModel):
    """Standardized video-derived biomechanical measurement with quality control."""

    feature_name: str
    value: Optional[float] = None
    unit: str
    side: Optional[str] = None
    camera_view: str
    measurement_method: str
    quality_status: str  # "estimated", "measured", "low_confidence", "unavailable", "not_applicable"
    confidence: float
    cycle_count: int = 0
    cycle_consistency_sd: Optional[float] = None
    unavailability_reason: Optional[str] = None
    normalized_101_curve: Optional[List[float]] = None


def _estimate_pixels_per_meter(
    poses: List[FramePose],
    height_m: Optional[float],
) -> tuple[Optional[float], Optional[str]]:
    """Estimate pixels-per-meter scale from full-body pixel height and subject height_m."""
    if not height_m or height_m <= 0:
        return None, "Subject height_m not provided"
    if not poses:
        return None, "No pose frames available"

    body_heights_px: List[float] = []
    for p in poses:
        lm = p.landmarks
        top_y: Optional[float] = None
        if "nose" in lm and lm["nose"].is_visible:
            top_y = lm["nose"].y_px
        elif "left_ear" in lm and lm["left_ear"].is_visible:
            top_y = lm["left_ear"].y_px
        elif "right_ear" in lm and lm["right_ear"].is_visible:
            top_y = lm["right_ear"].y_px

        bot_y: Optional[float] = None
        ankle_ys = [
            lm[k].y_px
            for k in ("left_ankle", "right_ankle")
            if k in lm and lm[k].is_visible
        ]
        if ankle_ys:
            bot_y = max(ankle_ys)

        if top_y is not None and bot_y is not None:
            span_px = abs(bot_y - top_y)
            # Nose-to-ankle is ~89% of standing stature.
            est_full_px = span_px * 1.12
            if est_full_px >= 80.0:
                body_heights_px.append(est_full_px)

    if len(body_heights_px) < max(3, int(len(poses) * 0.3)):
        return None, "Full body not consistently framed for height-based scaling"

    median_body_px = float(np.median(body_heights_px))
    return median_body_px / float(height_m), None


def extract_video_features(
    poses: List[FramePose],
    cycles: List[GaitCycle],
    camera_view: str = "side",
    height_m: Optional[float] = None,
    leg_length_m: Optional[float] = None,
) -> List[VideoGaitFeature]:
    """Extract view-supported features across segmented cycles."""
    features: List[VideoGaitFeature] = []

    complete_cycles = [c for c in cycles if c.is_complete]
    n_cycles = len(complete_cycles)

    # 1. Spatiotemporal features (cadence, cycle duration)
    if n_cycles > 0:
        durations = [c.duration_s for c in complete_cycles]
        mean_dur = float(np.mean(durations))
        sd_dur = float(np.std(durations, ddof=1)) if len(durations) > 1 else 0.0
        cadence_spm = (60.0 / mean_dur) * 2.0  # steps/min approx 2 steps per cycle

        features.append(
            VideoGaitFeature(
                feature_name="gait_cycle_duration",
                value=round(mean_dur, 3),
                unit="seconds",
                camera_view=camera_view,
                measurement_method="cycle_event_timestamps",
                quality_status="measured",
                confidence=0.85,
                cycle_count=n_cycles,
                cycle_consistency_sd=round(sd_dur, 3),
            )
        )
        features.append(
            VideoGaitFeature(
                feature_name="cadence",
                value=round(cadence_spm, 1),
                unit="steps/min",
                camera_view=camera_view,
                measurement_method="cycle_frequency_estimate",
                quality_status="estimated",
                confidence=0.80,
                cycle_count=n_cycles,
                cycle_consistency_sd=round(sd_dur, 3),
            )
        )
    else:
        features.append(
            VideoGaitFeature(
                feature_name="cadence",
                value=None,
                unit="steps/min",
                camera_view=camera_view,
                measurement_method="cycle_frequency_estimate",
                quality_status="unavailable",
                confidence=0.0,
                unavailability_reason="No complete gait cycles segmented",
            )
        )

    # 2. View-specific kinematic angles (Sagittal / Side view)
    if camera_view in {"side", "unknown"}:
        for side in ["left", "right"]:
            side_cycles = [c for c in complete_cycles if c.side == side]
            hip_k = f"{side}_hip"
            knee_k = f"{side}_knee"
            ank_k = f"{side}_ankle"

            # Check landmark visibility
            vis_counts = sum(
                1 for p in poses
                if hip_k in p.landmarks and knee_k in p.landmarks and ank_k in p.landmarks
                and p.landmarks[knee_k].is_visible
            )

            if vis_counts < len(poses) * 0.4:
                features.append(
                    VideoGaitFeature(
                        feature_name=f"{side}_knee_flexion_extension",
                        value=None,
                        unit="degrees",
                        side=side,
                        camera_view=camera_view,
                        measurement_method="2d_planar_joint_angle",
                        quality_status="unavailable",
                        confidence=0.0,
                        unavailability_reason=f"Insufficient visible {side} leg landmarks",
                    )
                )
                continue

            # Compute knee flexion angle across all frames (flexion = 180 - raw joint angle)
            angles_seq = []
            for p in poses:
                lm = p.landmarks
                if hip_k in lm and knee_k in lm and ank_k in lm:
                    raw_ang = compute_2d_angle(
                        (lm[hip_k].x_px, lm[hip_k].y_px),
                        (lm[knee_k].x_px, lm[knee_k].y_px),
                        (lm[ank_k].x_px, lm[ank_k].y_px),
                    )
                    flexion = max(0.0, 180.0 - raw_ang)
                    angles_seq.append(flexion)
                else:
                    angles_seq.append(np.nan)

            angles_arr = np.array(angles_seq)

            # Normalise across cycles if available
            norm_curves = []
            frame_map = {p.frame_index: idx for idx, p in enumerate(poses)}
            for cyc in side_cycles:
                if cyc.start_frame in frame_map and cyc.end_frame in frame_map:
                    s_idx = frame_map[cyc.start_frame]
                    e_idx = frame_map[cyc.end_frame]
                    seg = angles_arr[s_idx : e_idx + 1]
                    if np.isfinite(seg).sum() >= 2:
                        norm_curves.append(normalize_cycle_trajectory(seg, n_points=101))

            if norm_curves:
                mean_curve = np.nanmean(norm_curves, axis=0)
                mean_rom = float(np.nanmax(mean_curve) - np.nanmin(mean_curve))
                features.append(
                    VideoGaitFeature(
                        feature_name=f"{side}_knee_flexion_extension_rom",
                        value=round(mean_rom, 1),
                        unit="degrees",
                        side=side,
                        camera_view=camera_view,
                        measurement_method="2d_planar_joint_angle",
                        quality_status="estimated",
                        confidence=0.75,
                        cycle_count=len(norm_curves),
                        normalized_101_curve=[round(x, 2) for x in mean_curve.tolist()],
                    )
                )
            else:
                valid_ang = angles_arr[np.isfinite(angles_arr)]
                val = float(np.mean(valid_ang)) if valid_ang.size > 0 else None
                features.append(
                    VideoGaitFeature(
                        feature_name=f"{side}_knee_flexion_extension_rom",
                        value=round(val, 1) if val is not None else None,
                        unit="degrees",
                        side=side,
                        camera_view=camera_view,
                        measurement_method="2d_planar_joint_angle",
                        quality_status="low_confidence" if val is not None else "unavailable",
                        confidence=0.45 if val is not None else 0.0,
                        unavailability_reason="No complete cycle available for normalization",
                    )
                )

    # 3. Height-scaled step length & estimated gait speed (Sagittal / Side view)
    if camera_view in {"side", "unknown"}:
        px_per_m, scale_err = _estimate_pixels_per_meter(poses, height_m)
        if px_per_m is not None and n_cycles > 0:
            frame_map = {p.frame_index: idx for idx, p in enumerate(poses)}
            side_step_lengths: dict[str, float] = {}
            for side in ("left", "right"):
                side_cycles = [c for c in complete_cycles if c.side == side]
                step_px_vals: List[float] = []
                for cyc in side_cycles:
                    if cyc.start_frame in frame_map and cyc.end_frame in frame_map:
                        s_idx = frame_map[cyc.start_frame]
                        e_idx = frame_map[cyc.end_frame]
                        seps = [
                            abs(p.landmarks["left_ankle"].x_px - p.landmarks["right_ankle"].x_px)
                            for p in poses[s_idx : e_idx + 1]
                            if "left_ankle" in p.landmarks
                            and "right_ankle" in p.landmarks
                            and p.landmarks["left_ankle"].is_visible
                            and p.landmarks["right_ankle"].is_visible
                        ]
                        if seps:
                            step_px_vals.append(float(np.max(seps)))
                if step_px_vals:
                    step_m = float(np.mean(step_px_vals)) / px_per_m
                    side_step_lengths[side] = step_m
                    features.append(
                        VideoGaitFeature(
                            feature_name=f"{side}_step_length_m",
                            value=round(step_m, 3),
                            unit="meters",
                            side=side,
                            camera_view=camera_view,
                            measurement_method="height_scaled_inter_ankle_separation",
                            quality_status="estimated",
                            confidence=0.60,
                            cycle_count=len(step_px_vals),
                        )
                    )

            if side_step_lengths:
                mean_step_m = float(np.mean(list(side_step_lengths.values())))
                mean_dur = float(np.mean([c.duration_s for c in complete_cycles]))
                cadence_spm = (60.0 / mean_dur) * 2.0
                est_speed_ms = mean_step_m * (cadence_spm / 60.0)
                features.append(
                    VideoGaitFeature(
                        feature_name="estimated_gait_speed_ms",
                        value=round(est_speed_ms, 3),
                        unit="m/s",
                        camera_view=camera_view,
                        measurement_method="height_scaled_step_length_x_cadence",
                        quality_status="estimated",
                        confidence=0.55,
                        cycle_count=n_cycles,
                    )
                )
                if height_m and height_m > 0:
                    features.append(
                        VideoGaitFeature(
                            feature_name="step_length_normalized_height",
                            value=round(mean_step_m / float(height_m), 3),
                            unit="ratio",
                            camera_view=camera_view,
                            measurement_method="height_normalized_step_length",
                            quality_status="estimated",
                            confidence=0.60,
                            cycle_count=n_cycles,
                        )
                    )
                if leg_length_m and leg_length_m > 0:
                    features.append(
                        VideoGaitFeature(
                            feature_name="step_length_normalized_leg",
                            value=round(mean_step_m / float(leg_length_m), 3),
                            unit="ratio",
                            camera_view=camera_view,
                            measurement_method="leg_length_normalized_step_length",
                            quality_status="estimated",
                            confidence=0.60,
                            cycle_count=n_cycles,
                        )
                    )
        else:
            features.append(
                VideoGaitFeature(
                    feature_name="estimated_gait_speed_ms",
                    value=None,
                    unit="m/s",
                    camera_view=camera_view,
                    measurement_method="height_scaled_step_length_x_cadence",
                    quality_status="unavailable",
                    confidence=0.0,
                    unavailability_reason=scale_err or "No complete gait cycles segmented",
                )
            )

        # 4. Sagittal ankle dorsiflexion / toe-clearance proxy
        frame_map = {p.frame_index: idx for idx, p in enumerate(poses)}
        for side in ("left", "right"):
            side_cycles = [c for c in complete_cycles if c.side == side]
            knee_k = f"{side}_knee"
            ank_k = f"{side}_ankle"
            toe_k = f"{side}_foot_index" if any(f"{side}_foot_index" in p.landmarks for p in poses) else f"{side}_toe"

            ank_angles: List[float] = []
            shank_lengths: List[float] = []
            ank_ys: List[float] = []
            for p in poses:
                lm = p.landmarks
                if knee_k in lm and ank_k in lm and lm[knee_k].is_visible and lm[ank_k].is_visible:
                    dx = lm[knee_k].x_px - lm[ank_k].x_px
                    dy = lm[knee_k].y_px - lm[ank_k].y_px
                    shank_lengths.append(float(np.hypot(dx, dy)))
                    ank_ys.append(lm[ank_k].y_px)
                    if toe_k in lm and lm[toe_k].is_visible:
                        ang = compute_2d_angle(
                            (lm[knee_k].x_px, lm[knee_k].y_px),
                            (lm[ank_k].x_px, lm[ank_k].y_px),
                            (lm[toe_k].x_px, lm[toe_k].y_px),
                        )
                        ank_angles.append(ang)

            if len(ank_angles) >= max(5, int(len(poses) * 0.3)):
                ank_rom = float(np.max(ank_angles) - np.min(ank_angles))
                features.append(
                    VideoGaitFeature(
                        feature_name=f"{side}_ankle_dorsiflexion_rom",
                        value=round(ank_rom, 1),
                        unit="degrees",
                        side=side,
                        camera_view=camera_view,
                        measurement_method="2d_planar_ankle_angle",
                        quality_status="estimated",
                        confidence=0.65,
                        cycle_count=len(side_cycles),
                    )
                )

            if shank_lengths and len(ank_ys) >= 5:
                med_shank = float(np.median(shank_lengths))
                if med_shank > 10.0:
                    lift_norm = float(np.percentile(ank_ys, 90) - np.percentile(ank_ys, 10)) / med_shank
                    features.append(
                        VideoGaitFeature(
                            feature_name=f"{side}_toe_clearance_proxy_norm",
                            value=round(lift_norm, 3),
                            unit="shank_ratio",
                            side=side,
                            camera_view=camera_view,
                            measurement_method="ankle_vertical_excursion_shank_normalized",
                            quality_status="estimated",
                            confidence=0.65,
                            cycle_count=len(side_cycles),
                        )
                    )

    # 5. Frontal / Rear view features (Trunk lateral lean & Pelvic obliquity/drop)
    if camera_view in {"front", "rear"}:
        trunk_leans_px: List[float] = []
        trunk_leans_deg: List[float] = []
        pelvic_obliquity_deg: List[float] = []
        for p in poses:
            lm = p.landmarks
            if "left_shoulder" in lm and "right_shoulder" in lm and "left_hip" in lm and "right_hip" in lm:
                mid_sh_x = (lm["left_shoulder"].x_px + lm["right_shoulder"].x_px) / 2.0
                mid_sh_y = (lm["left_shoulder"].y_px + lm["right_shoulder"].y_px) / 2.0
                mid_hp_x = (lm["left_hip"].x_px + lm["right_hip"].x_px) / 2.0
                mid_hp_y = (lm["left_hip"].y_px + lm["right_hip"].y_px) / 2.0
                dx = mid_sh_x - mid_hp_x
                dy = mid_hp_y - mid_sh_y  # positive upward in image coords
                trunk_leans_px.append(abs(dx))
                if abs(dy) > 5.0:
                    trunk_leans_deg.append(float(np.degrees(np.arctan2(abs(dx), abs(dy)))))

            if (
                "left_hip" in lm
                and "right_hip" in lm
                and lm["left_hip"].is_visible
                and lm["right_hip"].is_visible
            ):
                h_dx = abs(lm["right_hip"].x_px - lm["left_hip"].x_px)
                h_dy = abs(lm["right_hip"].y_px - lm["left_hip"].y_px)
                if h_dx > 5.0:
                    pelvic_obliquity_deg.append(float(np.degrees(np.arctan2(h_dy, h_dx))))

        if trunk_leans_px and camera_view == "front":
            features.append(
                VideoGaitFeature(
                    feature_name="trunk_lateral_displacement_px",
                    value=round(float(np.mean(trunk_leans_px)), 2),
                    unit="pixels",
                    camera_view=camera_view,
                    measurement_method="2d_coronal_trunk_offset",
                    quality_status="measured",
                    confidence=0.70,
                )
            )
        if trunk_leans_deg:
            features.append(
                VideoGaitFeature(
                    feature_name="trunk_lateral_lean_deg",
                    value=round(float(np.mean(trunk_leans_deg)), 2),
                    unit="degrees",
                    camera_view=camera_view,
                    measurement_method="2d_coronal_trunk_angle",
                    quality_status="estimated",
                    confidence=0.70,
                )
            )
        if pelvic_obliquity_deg:
            features.append(
                VideoGaitFeature(
                    feature_name="pelvic_obliquity_deg",
                    value=round(float(np.mean(pelvic_obliquity_deg)), 2),
                    unit="degrees",
                    camera_view=camera_view,
                    measurement_method="2d_coronal_pelvic_tilt_angle",
                    quality_status="estimated",
                    confidence=0.68,
                )
            )

    return features
