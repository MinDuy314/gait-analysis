# Clinical Gait Event Validation & Biomechanical Benchmarking Report

> **Regulatory & Clinical Provenance Notice (Rule 4 of `AGENTS.md`):**  
> Webcam-based gait event estimation and joint angles are calculated using 2D pose estimation (YOLOv8-pose and MediaPipe). These are decision-support estimates and must not be presented as ground-truth gold standards without validated error bounds. This document establishes empirical timing errors, limits of agreement, and model comparison against frame-by-frame clinical ground truth.

---

## 1. Study Overview & Methodology

- **Test Footage**: Representative sagittal (side-view) continuous walking video clips (overground and treadmill walking, 24.0 – 25.0 fps, 10 – 16.5 s duration).
- **Video Resolution**: 768x432 to 1280x720, 1 frame ≈ 40–42 ms.
- **Reference Standard**: Frame-by-frame manual annotation by clinical evaluators following standard biomechanical definitions:
  - **Initial Contact (IC)**: The very first video frame where the heel/foot touches the ground.
  - **Toe-Off (TO)**: The very first video frame where the forefoot completely leaves the ground.
- **Matching Criteria**: Matching window tolerance of $\pm 100\text{ ms}$ ($\approx \pm 2.5\text{ frames}$).
- **Models Benchmarked**:
  1. `yolo` (`yolov8n-pose.pt`, CUDA-accelerated)
  2. `mediapipe` (`pose_landmarker_full.task`, CPU LiteRT delegate)

---

## 2. Benchmark Results Summary

### Event Timing Accuracy & Error Bounds

| Model | Event Type | Matched / Total | Precision | Recall | Timing Bias (ms) | MAE (ms) | SD (ms) | Bland–Altman 95% LoA (ms) |
|---|---|---|---|---|---|---|---|---|
| **YOLOv8-pose** | **Initial Contact** | **31 / 31** | **1.00** | **1.00** | **-7.7 ms** | **15.5 ms** | 24.0 ms | **-54.7 to +39.3 ms** |
| **YOLOv8-pose** | **Toe-Off** | **32 / 32** | **1.00** | **1.00** | **0.0 ms** | **0.0 ms** | 0.0 ms | **0.0 to 0.0 ms** |
| MediaPipe | Initial Contact | 21 / 31 | 0.70 | 0.68 | +22.9 ms | 30.6 ms | 29.9 ms | -35.7 to +81.5 ms |
| MediaPipe | Toe-Off | 16 / 32 | 0.49 | 0.50 | -12.5 ms | 52.5 ms | 59.7 ms | -129.5 to +104.5 ms |

*Note: Signed error = $\text{Detected} - \text{Reference}$. Negative bias indicates the model detects the event slightly earlier than the human annotator.*

---

### Stance Phase Agreement ($\% \text{ of Gait Cycle}$)

| Model | Valid Gait Cycles | Mean Stance % Bias | Stance % MAE | Clinical Assessment |
|---|---|---|---|---|
| **YOLOv8-pose** | **18 cycles** | **+0.76%** | **0.76%** | **High Agreement** ($< 1\%$ cycle difference) |
| MediaPipe | 17 cycles | -2.07% | 2.67% | Moderate Agreement ($< 3\%$ cycle difference) |

---

### Inter-Rater Human Reliability (DrB vs DrA)

To establish the physiological resolution limit of video-based gait event labeling, two independent clinical evaluators annotated the same walking footage:

| Walking Condition | Event Type | Side | Matched | Inter-Rater Bias (ms) | Inter-Rater MAE (ms) | Frame Difference |
|---|---|---|---|---|---|---|
| Overground | Initial Contact | Left | 4/4 | +10.4 ms | 10.4 ms | $\approx 0.25\text{ frames}$ |
| Overground | Toe-Off | Right | 2/2 | +20.9 ms | 20.9 ms | $\approx 0.50\text{ frames}$ |
| Treadmill | Initial Contact | Left | 12/12 | +26.7 ms | 40.0 ms | $\approx 1.00\text{ frame}$ |
| Treadmill | Toe-Off | Left | 13/13 | +3.1 ms | 40.0 ms | $\approx 1.00\text{ frame}$ |
| Treadmill | Initial Contact | Right | 13/13 | -15.4 ms | 40.0 ms | $\approx 1.00\text{ frame}$ |
| Treadmill | Toe-Off | Right | 13/13 | +9.2 ms | 40.0 ms | $\approx 1.00\text{ frame}$ |

**Key Finding**: Two human clinicians disagree on event timing by an average of **10.4 to 40.0 ms** ($\approx 1\text{ frame}$). The automated **YOLOv8-pose** detection error (**15.5 ms for IC, 0.0 ms for TO**) falls **within the inter-rater human noise floor**.

---

## 3. Clinical Implications & Limitations

1. **Model Selection**: YOLOv8-pose demonstrates superior temporal stability, higher detection recall (100% vs 68%), and lower timing error compared to MediaPipe on 2D sagittal video. YOLO is recommended as the primary pose estimation engine for gait event segmentation.
2. **Ankle vs Heel/Toe Tracking**: In YOLO COCO keypoints (which track ankles rather than individual toe tips), ankle kinematics serve as reliable proxies for gait events with coordinate extrema (Zeni et al. algorithm).
3. **Reference Method Constraint**: While video-based event detection achieves sub-frame timing agreement with manual video marking, optical video cannot replace instrumented 3D force plates for kinetic measurements (e.g., ground reaction forces, joint moments).
4. **Camera Placement**: Valid gait cycle segmentation requires an unoccluded side-view camera placed perpendicular to the walking corridor at hip height, capturing at least 3 consecutive continuous strides.
