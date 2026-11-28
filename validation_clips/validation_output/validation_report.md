# Gait event validation report

Clips evaluated: 2 · matching tolerance ±100 ms · one video frame ≈ 41 ms

Reference = frame-by-frame manual annotation. Errors are detected minus reference (negative = detected early). Results describe agreement on these clips only; they are not evidence of clinical validity on their own.

## Summary by model

| Model | Event | Precision | Recall | Matched | Bias (ms) | MAE (ms) | SD (ms) | 95% LoA (ms) |
|---|---|---|---|---|---|---|---|---|
| yolo | initial contact | 1.0 | 1.0 | 31 | -7.7 | 15.5 | 24.0 | -54.7 to 39.3 |
| yolo | toe off | 1.0 | 1.0 | 32 | 0.0 | 0.0 | 0.0 | 0.0 to 0.0 |
| mediapipe | initial contact | 0.7 | 0.677 | 21 | 22.9 | 30.6 | 29.9 | -35.7 to 81.5 |
| mediapipe | toe off | 0.485 | 0.5 | 16 | -12.5 | 52.5 | 59.7 | -129.5 to 104.5 |

| Model | Valid cycles | Stance % difference, mean (MAE), n sides |
|---|---|---|
| yolo | 18 | 0.76 (0.76), n=3 |
| mediapipe | 17 | -2.07 (2.67), n=2 |

## Inter-rater agreement

| Clip | Annotators | Event | Side | Matched | Bias (ms) | MAE (ms) |
|---|---|---|---|---|---|---|
| walk_overground_side | DrB vs DrA | initial contact | left | 4/4 | 10.4 | 10.43 |
| walk_overground_side | DrB vs DrA | toe off | left | 4/4 | 0.0 | 0.0 |
| walk_overground_side | DrB vs DrA | initial contact | right | 2/2 | 0.0 | 0.0 |
| walk_overground_side | DrB vs DrA | toe off | right | 2/2 | 20.9 | 20.85 |
| walk_treadmill_side | DrB vs DrA | initial contact | left | 12/12 | 26.7 | 40.0 |
| walk_treadmill_side | DrB vs DrA | toe off | left | 13/13 | 3.1 | 40.0 |
| walk_treadmill_side | DrB vs DrA | initial contact | right | 13/13 | -15.4 | 40.0 |
| walk_treadmill_side | DrB vs DrA | toe off | right | 13/13 | 9.2 | 40.0 |

## Per clip

### walk_overground_side — yolo (annotator: DrA)
Status: analysed · valid cycles: 1 · landmarks: left_initial_contact=left_ankle (heel proxy), left_toe_off=left_ankle (toe proxy), right_initial_contact=right_ankle (heel proxy), right_toe_off=right_ankle (toe proxy)

| Side | Event | Ref | Det | TP | FP | FN | Bias (ms) | MAE (ms) |
|---|---|---|---|---|---|---|---|---|
| left | initial contact | 4 | 4 | 4 | 0 | 0 | 0.0 | 0.0 |
| left | toe off | 4 | 4 | 4 | 0 | 0 | 0.0 | 0.0 |
| right | initial contact | 2 | 2 | 2 | 0 | 0 | 0.0 | 0.0 |
| right | toe off | 2 | 2 | 2 | 0 | 0 | 0.0 | 0.0 |

Stance %: left ref 59.65 vs det 59.65 (diff 0.0); right ref — vs det — (diff —)

- ⚠ Little forward progression; walking direction inferred from head orientation.
- ⚠ Heel/toe not tracked by the pose model; ankle used as proxy. Event timing is less precise and confidence is reduced.

### walk_overground_side — mediapipe (annotator: DrA)
Status: insufficient_data · valid cycles: 0 · landmarks: left_initial_contact=left_heel, left_toe_off=left_foot_index, right_initial_contact=right_heel, right_toe_off=right_foot_index

| Side | Event | Ref | Det | TP | FP | FN | Bias (ms) | MAE (ms) |
|---|---|---|---|---|---|---|---|---|
| left | initial contact | 4 | 2 | 2 | 0 | 2 | 20.9 | 20.85 |
| left | toe off | 4 | 2 | 0 | 2 | 4 | — | — |
| right | initial contact | 2 | 2 | 1 | 1 | 1 | 0.0 | 0.0 |
| right | toe off | 2 | 2 | 0 | 2 | 2 | — | — |

Stance %: left ref 59.65 vs det — (diff —); right ref — vs det — (diff —)

- ⚠ Little forward progression; walking direction inferred from head orientation.
- ⚠ No valid gait cycles; aggregate phase metrics are unavailable.

### walk_treadmill_side — yolo (annotator: DrA)
Status: analysed · valid cycles: 17 · landmarks: left_initial_contact=left_ankle (heel proxy), left_toe_off=left_ankle (toe proxy), right_initial_contact=right_ankle (heel proxy), right_toe_off=right_ankle (toe proxy)

| Side | Event | Ref | Det | TP | FP | FN | Bias (ms) | MAE (ms) |
|---|---|---|---|---|---|---|---|---|
| left | initial contact | 12 | 12 | 12 | 0 | 0 | -6.7 | 20.0 |
| left | toe off | 13 | 13 | 13 | 0 | 0 | 0.0 | 0.0 |
| right | initial contact | 13 | 13 | 13 | 0 | 0 | -12.3 | 18.46 |
| right | toe off | 13 | 13 | 13 | 0 | 0 | 0.0 | 0.0 |

Stance %: left ref 53.72 vs det 54.834 (diff 1.11); right ref 57.46 vs det 58.63 (diff 1.17)

- ⚠ Little forward progression; walking direction inferred from head orientation.
- ⚠ Heel/toe not tracked by the pose model; ankle used as proxy. Event timing is less precise and confidence is reduced.

### walk_treadmill_side — mediapipe (annotator: DrA)
Status: analysed · valid cycles: 17 · landmarks: left_initial_contact=left_heel, left_toe_off=left_foot_index, right_initial_contact=right_heel, right_toe_off=right_foot_index

| Side | Event | Ref | Det | TP | FP | FN | Bias (ms) | MAE (ms) |
|---|---|---|---|---|---|---|---|---|
| left | initial contact | 12 | 13 | 5 | 8 | 7 | 24.0 | 24.0 |
| left | toe off | 13 | 15 | 11 | 4 | 2 | -7.3 | 50.91 |
| right | initial contact | 13 | 13 | 13 | 0 | 0 | 24.6 | 36.92 |
| right | toe off | 13 | 14 | 5 | 9 | 8 | -24.0 | 56.0 |

Stance %: left ref 53.72 vs det 48.982 (diff -4.74); right ref 57.46 vs det 58.06 (diff 0.6)

- ⚠ Little forward progression; walking direction inferred from head orientation.

