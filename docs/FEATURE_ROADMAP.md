
# Gait Rehabilitation System — Feature Roadmap

## Project Overview

The goal of this project is to build a gait rehabilitation platform that connects:

1. Multi-view gait recording.
2. Quantitative gait analysis.
3. Gait cycle analysis.
4. Clinical video visualization.
5. Clinical interpretation.
6. Longitudinal rehabilitation monitoring.
7. Clinician-approved exercise recommendations.

The system is designed to support clinicians in assessing and monitoring patients' walking patterns and rehabilitation progress.

Clinical measurements must be distinguished from estimates. The system must not present unsupported measurements, fabricated results or AI-generated diagnoses as validated clinical findings.

---

# Feature 01 — Multi-view Gait Assessment

**Git branch:** `feature/multiview-assessment`

**Status:** Completed (merged to `main` at `93d58ce`)

## Objective

Extend the existing gait recording functionality to support multiple camera views within one assessment session.

A patient should be able to record front, side and rear views without creating separate assessment sessions.

All recordings and their extracted measurements must be associated with the same assessment session.

## Functional Requirements

### 1. Assessment Session Management

- Create one assessment session for each gait assessment.
- Generate a unique session ID.
- Associate all recordings, measurements and analysis results with that session.
- Display session date, patient information and recording status.
- Allow patients to save an incomplete session and resume it if supported by the existing architecture.

### 2. Multiple Camera Views

Support three recording views:

- Front view.
- Side view.
- Rear view.

Allow patients to select which views they want to record.

Each view should have:

- Camera preview.
- Recording instructions.
- Full-body framing guide.
- Lighting quality check.
- Recording controls.
- Recording status.
- Playback and retake functionality.

### 3. Recording Management

- Store each recording separately.
- Associate recordings with the same session ID.
- Record camera view, timestamp, duration and recording metadata.
- Allow patients to review recordings before submitting.
- Allow patients to retake an individual view without restarting the entire session.
- Clearly indicate missing or incomplete views.

### 4. Combined Assessment

After recording, provide one consolidated assessment page.

Display:

- All available camera views.
- Individual processing status.
- Individual measurement results.
- Combined assessment status.

Do not simply average measurements from different camera views.

Only combine measurements when they are compatible, valid and sufficiently supported by the available views.

If synchronized capture and camera calibration are not implemented, do not claim to provide true 3D reconstruction.

## Acceptance Criteria

- [ ] One session can contain multiple recordings.
- [ ] Every recording is associated with the correct session ID.
- [ ] Patients can record and review each camera view.
- [ ] Patients can retake an individual recording.
- [ ] Missing views are handled correctly.
- [ ] Existing single-view recording functionality remains operational.
- [ ] Session data persists correctly.
- [ ] No duplicate assessment sessions are created unintentionally.

**Dependency:** None.

**Next step:** Do not begin Feature 02 until this branch has been reviewed and merged.

---

# Feature 02 — Gait Cycle Analysis

**Git branch:** `feature/gait-cycle-analysis`

**Status:** Completed (merged to `main` at `4e3ae8a`, plus validation kit `d1664f5`)

## Objective

Extend gait analysis beyond cadence by identifying the different phases of the walking cycle.

The system should estimate when each leg is in stance and swing phase, calculate their durations and percentages, and provide bilateral gait analysis.

## Functional Requirements

### 1. Gait Event Detection

Use the existing pose estimation and video processing infrastructure.

Track relevant landmarks:

- Hip.
- Knee.
- Ankle.
- Heel, where available.
- Toe or foot landmarks, where available.

Estimate:

- Initial contact.
- Toe-off.

Use these events to divide each gait cycle into stance and swing phases.

Do not treat visual foot proximity to the ground as definitive ground contact.

### 2. Main Gait Phases

Calculate separately for left and right legs:

- Stance phase.
- Swing phase.
- Stance duration in seconds.
- Swing duration in seconds.
- Stance percentage.
- Swing percentage.

Calculate double-support duration and percentage where the available data supports reliable estimation.

### 3. Eight Gait Sub-phases

Where the data quality permits, identify:

**Stance:**

1. Initial contact.
2. Loading response.
3. Midstance.
4. Terminal stance.
5. Pre-swing.

**Swing:**

6. Initial swing.
7. Midswing.
8. Terminal swing.

Do not force classification when the video does not contain sufficient evidence.

### 4. Gait Metrics

Add:

- Cadence.
- Left and right stance time.
- Left and right swing time.
- Left and right stance percentage.
- Left and right swing percentage.
- Double-support time.
- Gait cycle duration.
- Left-right temporal asymmetry.

Keep cadence separate from gait phase measurements.

### 5. Data Quality and Confidence

- Store confidence scores for detected events.
- Identify incomplete gait cycles.
- Exclude unreliable cycles from aggregate statistics.
- Flag low-confidence measurements.
- Allow clinicians to distinguish estimated values from validated measurements.

### 6. Clinician Visualization

Create a dedicated Gait Cycle Analysis section.

Include:

- Bilateral stance/swing comparison.
- Gait phase percentages.
- Phase durations.
- Gait event timeline.
- Eight-phase breakdown where available.
- Left-right comparison.

## Acceptance Criteria

- [ ] Stance and swing are estimated separately for both legs.
- [ ] Phase durations and percentages are calculated correctly.
- [ ] Gait events have timestamps.
- [ ] Double-support is calculated only when sufficiently supported.
- [ ] Low-confidence detections are flagged.
- [ ] Incomplete gait cycles are handled correctly.
- [ ] Results are stored and linked to the assessment session.
- [ ] Clinicians can review individual and aggregate gait cycles.
- [ ] Calculations are tested against known reference examples.

**Dependency:** Feature 01.

**Next step:** Do not begin Feature 03 until this branch has been reviewed and merged.

---

# Feature 03 — Annotated Gait Video

**Git branch:** `feature/annotated-gait-video`

**Status:** Completed (merged to `main`)

## Objective

Create an interactive clinical gait video player that overlays gait analysis results onto the patient's original recording.

The clinician should be able to observe the patient's walking pattern while simultaneously reviewing gait phases, joint angles and gait events.

## Functional Requirements

### 1. Video Annotation Engine

Use the existing recorded video and pose estimation results.

Provide these optional annotation layers:

- Human skeleton overlay.
- Left and right leg tracking.
- Stance and swing indicators.
- Joint angle measurements.
- Gait event markers.
- Joint movement trajectories.

Use consistent colors for left and right sides, and consistent colors for stance and swing.

### 2. Gait Phase Overlay

Display the current gait phase during video playback.

For example:

- Left leg: Stance.
- Right leg: Swing.

Update the indicators according to the corresponding video timestamp.

Display phase percentages and measurements when available.

### 3. Joint Angle Annotations

Where reliable pose data exists, display:

- Hip flexion/extension.
- Knee flexion/extension.
- Ankle dorsiflexion/plantarflexion.

Clearly identify the coordinate convention and measurement limitations.

### 4. Synchronized Gait Timeline

Create a timeline below the video player.

Display:

- Left-leg stance and swing.
- Right-leg stance and swing.
- Initial contact events.
- Toe-off events.
- Other detected gait events.
- Current video playback position.

When the clinician selects a gait event or timeline position, seek the video to the corresponding timestamp.

The video must also update the timeline during normal playback.

### 5. Video Controls

Implement:

- Play and pause.
- Playback speed: 0.25x, 0.5x and 1x.
- Frame-by-frame navigation where supported.
- Timeline seeking.
- Toggle individual annotation layers.
- Full-screen viewing.

### 6. Clinical Observations

Allow clinicians to pause the video and add observations.

Each observation should contain:

- Assessment session ID.
- Recording ID.
- Timestamp.
- Selected gait phase.
- Selected leg, where applicable.
- Observation text.
- Clinician ID.
- Creation date.

Allow clinicians to edit and delete their observations according to the application's permission model.

### 7. Original Video Preservation

Never modify or overwrite the original recording.

Annotations must be rendered as a separate overlay.

Allow exporting:

- Original video.
- Annotated video, where supported.
- Clinical observation records.

## Acceptance Criteria

- [x] Original recordings remain unchanged.
- [x] Skeleton overlays are synchronized with video playback.
- [x] Stance and swing indicators update at the correct timestamps.
- [x] Gait events seek to the correct video positions.
- [x] Timeline and video playback remain synchronized.
- [x] Annotation layers can be toggled independently.
- [x] Clinicians can add timestamped observations.
- [x] Observations persist correctly.
- [x] Missing or unreliable pose data does not produce misleading annotations.
- [x] Video playback remains functional when annotations are disabled.

**Dependency:** Features 01 and 02.

**Next step:** Do not begin Feature 04 until this branch has been reviewed and merged.

---

# Feature 04 — Clinical Interpretation Engine

**Git branch:** `feature/clinical-interpretation`

**Status:** Completed (merged to `main`)

## Objective

Transform raw gait measurements into structured, understandable clinical findings.

The purpose is to help clinicians interpret assessment results without having to manually analyze every numerical measurement.

The system must function as clinical decision support, not autonomous diagnosis.

## Functional Requirements

### 1. Interpretation Categories

Organize clinical findings into:

- Walking performance.
- Gait symmetry.
- Gait cycle and temporal parameters.
- Joint mobility.
- Postural stability.
- Gait consistency.

Use only measurements supported by the existing analysis system.

### 2. Calculation Engine

Calculate relevant indicators, including:

- Left-right step-length difference.
- Left-right stance-time difference.
- Left-right swing-time difference.
- Temporal gait asymmetry.
- Walking speed changes.
- Cadence changes.
- Joint angle differences.
- Gait cycle variability.

Document calculation formulas and units.

Do not assume that every deviation is pathological.

### 3. Clinical Interpretation

For each relevant finding, display:

- Finding title.
- Measurement value.
- Reference value or comparison baseline, where available.
- Interpretation.
- Confidence or data-quality status.
- Relevant recording and gait phase.
- Suggested area for clinician review.

Example:

Finding: Asymmetrical stance duration.

Measurement: Right stance duration exceeds left stance duration.

Interpretation: There is a difference in stance duration between the two limbs. Review weight-bearing patterns and possible compensatory movement.

This is an observation, not a diagnosis.

### 4. Hybrid Interpretation Architecture

Use three separate components:

**A. Calculation Engine**

Produces verified numerical results.

**B. Clinical Rules Engine**

Applies validated reference ranges and assessment rules.

**C. AI Explanation Layer**

Converts verified results into understandable clinical language.

AI must not invent measurements, reference ranges, diagnoses or clinical findings.

### 5. Clinician Review

Allow clinicians to:

- Confirm findings.
- Dismiss findings.
- Edit interpretations.
- Add clinical observations.
- Mark findings for further assessment.

Preserve the original system-generated findings for auditability.

### 6. Clinical Report

Generate one consolidated report for each assessment session.

Include:

- Patient information.
- Assessment date.
- Recorded camera views.
- Gait measurements.
- Gait cycle analysis.
- Clinical findings.
- Clinician observations.
- Data quality warnings.
- Previous assessment comparison, where available.

## Acceptance Criteria

- [x] Raw measurements remain accessible.
- [x] Interpretation uses verified measurements only.
- [x] Every finding can be traced to its source data.
- [x] Reference values have documented sources and applicable populations.
- [x] Missing data is not interpreted as normal.
- [x] AI cannot invent measurement values.
- [x] Clinicians can review and edit findings.
- [x] Reports contain all available relevant assessment information.
- [x] Assessment reports are saved and retrievable.
- [x] Interpretation calculations have unit and boundary tests.

**Dependency:** Features 01, 02 and 03.

**Next step:** Do not begin Feature 05 until this branch has been reviewed and merged.

---

# Feature 05 — Multi-metric Rehabilitation Dashboard

**Git branch:** `feature/progress-dashboard`

**Status:** Completed (merged to `main`)

## Objective

Create a clinician dashboard that shows how a patient's gait performance changes across rehabilitation sessions.

The dashboard must display multiple gait metrics rather than relying on one overall progress score.

## Functional Requirements

### 1. Patient Progress Overview

Display key measurements:

- Walking speed.
- Cadence.
- Step length.
- Stride length.
- Left-right symmetry.
- Stance percentage.
- Swing percentage.
- Double-support time.
- Joint angles, where available.
- Walking duration.

Each metric should have:

- Latest measurement.
- Previous measurement.
- Baseline measurement.
- Change from baseline.
- Historical trend.

### 2. Multiple Data Visualizations

Implement separate charts for:

- Walking speed over time.
- Cadence over time.
- Step and stride length over time.
- Gait symmetry over time.
- Stance and swing duration over time.
- Joint angle progression.
- Double-support progression.

Use appropriate units and clear axis labels.

### 3. Assessment Comparison

Allow clinicians to select two assessment sessions.

Display:

- Measurement comparison.
- Percentage and absolute differences.
- Changes in clinical findings.
- Gait phase comparison.
- Video comparison where supported.

### 4. Time Filters

Provide filters for:

- All assessments.
- Last 30 days.
- Last 90 days.
- Custom date range.

### 5. Progress Observations

Display:

- Improving measurements.
- Deteriorating measurements.
- Measurements with no meaningful change.
- Insufficient data.

Do not automatically interpret a numerical increase as improvement. The meaning of a change depends on the metric and clinical context.

### 6. Historical Data Integrity

- Use completed assessment sessions only.
- Preserve historical results.
- Handle missing metrics.
- Do not interpolate missing measurements as real observations.
- Keep units consistent.
- Identify changes in measurement methodology.

## Acceptance Criteria

- [x] Dashboard displays multiple independent metrics.
- [x] Historical data is retrieved from actual patient sessions.
- [x] Charts update when new assessments are completed.
- [x] Clinicians can compare two sessions.
- [x] Time filters work correctly.
- [x] Missing values are handled properly.
- [x] Baseline comparisons are calculated correctly.
- [x] No fabricated progress data appears in production.
- [x] Dashboard remains usable with a large assessment history.
- [x] Existing patient and clinician permissions are preserved.

**Dependency:** Features 01, 02 and 04.

**Next step:** Do not begin Feature 06 until this branch has been reviewed and merged.

---

# Feature 06 — Patient Exercise Recommendations

**Git branch:** `feature/exercise-recommendations`

**Status:** Completed (merged to `main`)

## Objective

Build an exercise recommendation and assignment module that connects gait assessment results with patient rehabilitation activities.

Patients should be able to view their assigned exercises, watch demonstrations, follow instructions and track completion.

Clinicians must approve exercise assignments.

## Functional Requirements

### 1. Exercise Library

Create a structured exercise library.

Each exercise should include:

- Exercise name.
- Description.
- Target body area.
- Rehabilitation objective.
- Difficulty level.
- Instructions.
- Demonstration video.
- Recommended repetitions.
- Recommended sets.
- Duration, where applicable.
- Contraindications and precautions.
- Relevant assessment findings.

### 2. Assessment-based Exercise Matching

Use clinical findings to identify potentially relevant exercises.

Examples:

- Reduced ankle plantarflexor function: identify appropriate clinician-reviewed calf-strengthening exercises.
- Reduced knee flexion during swing: identify appropriate mobility or strengthening activities for clinician review.
- Balance-related findings: identify suitable balance exercises.
- Reduced walking endurance: identify suitable walking or endurance activities.

These are matching suggestions, not automatic prescriptions.

Do not recommend an exercise when patient-specific safety information or relevant clinical review is missing.

### 3. Clinician Assignment Interface

Allow clinicians to:

- Browse the exercise library.
- View suggested exercises.
- Assign exercises to a patient.
- Customize sets and repetitions.
- Set frequency and duration.
- Add instructions.
- Set a start date and end date.
- Review and modify existing assignments.
- Discontinue an exercise.

Every assignment must identify the clinician who approved it.

### 4. Patient Exercise Dashboard

Add an exercise section to patient accounts.

Patients should be able to:

- View assigned exercises.
- Watch demonstration videos.
- Read instructions.
- See repetitions and sets.
- Mark exercises as completed.
- Track daily and weekly completion.
- View previous exercise activity.

### 5. Exercise Adherence Tracking

Record:

- Exercise ID.
- Patient ID.
- Assignment ID.
- Completion status.
- Completion timestamp.
- Actual repetitions, where recorded.
- Patient feedback, where supported.

Distinguish between assigned, completed, partially completed and missed activities.

Do not treat a completion checkbox as proof that the exercise was performed correctly.

### 6. Clinician Monitoring

Provide clinicians with:

- Exercise assignment history.
- Completion rate.
- Missed activities.
- Patient feedback.
- Exercise adherence trends.

Allow clinicians to review adherence alongside gait assessment progress.

## Acceptance Criteria

- [x] Exercise library supports structured exercise records.
- [x] Suggested exercises can be linked to assessment findings.
- [x] Clinicians must approve assignments.
- [x] Clinicians can customize exercise prescriptions.
- [x] Patients can access their assigned exercises.
- [x] Demonstration videos and instructions work.
- [x] Exercise completion persists correctly.
- [x] Completion history is accurate.
- [x] Clinicians can review patient adherence.
- [x] Patient privacy and authorization are enforced.
- [x] Existing patient and clinician account functionality remains operational.

**Dependency:** Features 01, 02, 04 and 05.

---

# Development Sequence and Approval Gates

Implement features independently and sequentially.

| Order | Feature | Git Branch |
|---|---|---|
| 1 | Multi-view Gait Assessment | `feature/multiview-assessment` |
| 2 | Gait Cycle Analysis | `feature/gait-cycle-analysis` |
| 3 | Annotated Gait Video | `feature/annotated-gait-video` |
| 4 | Clinical Interpretation Engine | `feature/clinical-interpretation` |
| 5 | Multi-metric Rehabilitation Dashboard | `feature/progress-dashboard` |
| 6 | Patient Exercise Recommendations | `feature/exercise-recommendations` |

## Rules for Feature Progression

1. Implement only one feature at a time.
2. Create each feature branch from the latest approved `main`.
3. Complete implementation and testing.
4. Present the completion report and acceptance checklist.
5. Wait for explicit human review and approval.
6. Merge only after approval.
7. Update local `main` after merging.
8. Start the next feature from the updated `main`.
9. Never automatically merge or delete branches.
10. If a dependency is incomplete, stop and report it rather than assuming it exists.

## Definition of Done

A feature is complete only when:

- All applicable acceptance criteria pass.
- Relevant automated tests pass.
- Existing functionality has been regression-tested.
- Database changes persist correctly.
- API integrations work correctly.
- Error handling and validation are implemented.
- No known critical issues remain.
- The implementation report is provided.
- The branch is ready for human review.

The final recommendation must be one of:

- `READY FOR REVIEW`
- `NOT READY FOR REVIEW`

---

# Overall Project Objective

Build a reliable gait rehabilitation platform that connects multi-view recording, quantitative gait analysis, clinical interpretation, longitudinal progress monitoring and clinician-approved rehabilitation exercises.

Prioritize measurement reliability, traceability, data integrity, patient privacy and clinician oversight throughout development.
