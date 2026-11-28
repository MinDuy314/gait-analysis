# Gait Rehabilitation Project — Antigravity Workspace Rules

These rules apply to all work in this repository. Treat them as persistent project instructions. Follow them unless the user explicitly overrides them.

## 1. Project purpose

This project is a gait-analysis and rehabilitation platform. Its goal is to collect walking data, analyze gait, present clinically useful findings, monitor rehabilitation progress, and support clinician-approved patient exercises.

The system is clinical decision-support software. It must assist clinicians, not independently diagnose patients or prescribe treatment.

Core product areas:
- Patient gait recording, including front, side and rear views.
- Assessment sessions that group multiple recordings and their derived data.
- Pose estimation and quantitative gait analysis.
- Gait-cycle analysis, including stance, swing, gait events and (when supported) sub-phases.
- Video annotations synchronized with gait analysis.
- Clinical interpretation of measured data.
- Multi-metric longitudinal progress dashboards.
- Clinician-approved exercise assignments and patient adherence tracking.
- Assessment reports and clinician observations.

## 2. Investigate before changing

Before implementing any task:
1. Inspect the current repository, architecture, framework, dependencies, database schema, APIs, tests and relevant UI.
2. Identify existing functionality and reuse it where appropriate.
3. Trace the current data flow before changing it.
4. Check whether a suitable component, service, model or utility already exists.
5. Report genuine blockers only after inspecting available code and documentation.

Do not assume a technology stack, file structure, database, API contract or existing feature implementation. Do not replace working architecture merely because another approach is possible.

## 3. Preserve existing functionality

- Make the smallest coherent change that fully implements the requested feature.
- Do not rewrite unrelated components or refactor unrelated code.
- Do not remove, rename or change existing behavior without a clear requirement.
- Preserve existing design conventions, navigation, responsive behavior and accessibility patterns.
- Reuse existing components, services, state management, API clients and data models.
- Avoid duplicate sources of truth, duplicate calculations and unnecessary dependencies.
- Keep backward compatibility with existing patient records and assessment sessions.
- Do not silently change database meaning, units or API response contracts.

If a necessary architectural change affects other features, explain the impact and isolate the change.

## 4. Clinical and measurement integrity

Clinical accuracy and data provenance take priority over attractive presentation.

- Never fabricate patient measurements, assessment results, clinical findings or progress.
- Clearly label mock, sample and demonstration data.
- Preserve raw measurements separately from calculated metrics and AI-generated explanations.
- Every derived result should be traceable to its source recording, assessment session, calculation method and timestamp where applicable.
- Store and display units consistently.
- Document calculation formulas and assumptions.
- Handle missing, incomplete, invalid and low-confidence data explicitly.
- Do not interpret missing data as normal.
- Do not silently average measurements from different camera views.
- Combine measurements only when they are compatible and supported by the available data.
- Do not claim true 3D reconstruction from ordinary multi-view recordings unless calibration, synchronization and a suitable reconstruction method are implemented.
- Webcam-based foot-contact and gait-event detection are estimates unless validated against an appropriate reference method.
- Do not present estimated gait events, joint angles or phase classifications as ground-truth measurements.
- Reference ranges must have documented sources and appropriate population/context.
- A numerical change is not automatically an improvement; interpretation depends on the metric and clinical context.
- AI may explain verified findings, but must not invent measurements, reference ranges, diagnoses or prescriptions.
- Keep clinician review and approval in the loop for clinical interpretations and exercise assignments.
- Preserve auditability when clinicians confirm, dismiss or edit system-generated findings.

## 5. Assessment-session data model principles

Treat the assessment session as the central grouping entity.

Use the existing schema where possible, but maintain clear relationships between:
- Patient
- Assessment session
- Recording
- Camera view
- Gait analysis result
- Measurement
- Gait event / gait phase
- Clinical finding
- Clinician observation
- Assessment report
- Exercise
- Exercise assignment
- Exercise completion / adherence record

All recordings belonging to one assessment must reference the same assessment-session identifier. Derived measurements and annotations must be traceable to the relevant session and recording.

Do not create a new session for every camera view unless the existing product architecture explicitly requires it.

## 6. Gait-analysis conventions

When implementing gait analysis:
- Distinguish cadence from gait-cycle phase measurements.
- Analyze left and right limbs separately.
- A gait cycle is measured from one initial contact of a foot to the next initial contact of that same foot.
- Stance and swing durations and percentages must be calculated using clearly defined gait-cycle boundaries.
- Double-support time should be calculated only when both feet's contact events can be estimated with sufficient confidence.
- Treat the eight gait sub-phases as an advanced classification requiring adequate data: initial contact, loading response, midstance, terminal stance, pre-swing, initial swing, midswing and terminal swing.
- Record confidence or data-quality information for estimated events and classifications.
- Exclude or flag incomplete and unreliable cycles rather than forcing a classification.
- State the coordinate convention for joint angles and use consistent sign conventions.
- Do not infer ground reaction forces from ordinary RGB video.

## 7. Video and annotation principles

- Never overwrite or destructively modify the original recording.
- Keep analysis results and annotation overlays separate from the source video.
- Synchronize overlays, gait events, timeline markers and playback using timestamps.
- Handle dropped frames, variable frame rates and missing pose detections safely.
- Make annotation layers independently toggleable where the UI supports it.
- Timestamped clinician observations must reference the correct session and recording.
- Exporting an annotated video must not replace the original video.
- Do not display stale or unsynchronized measurements as if they correspond to the current video frame.

## 8. Patient and clinician permissions

- Preserve the existing authentication and authorization architecture.
- Enforce patient/clinician role permissions on both frontend and backend.
- Patients may view only their own permitted information.
- Clinician access must follow the application's existing assignment and authorization rules.
- Exercise recommendations are suggestions for clinician review, not automatic prescriptions.
- Only authorized clinicians may approve or modify exercise assignments.
- Store who approved an assignment and when.
- Do not expose sensitive patient information in logs, URLs, client-side debug output or error messages.

## 9. UI and UX principles

- Follow the existing application's visual language and component patterns.
- Prioritize clarity, clinical readability and efficient clinician workflows.
- Use explicit labels, units, legends and contextual explanations for charts.
- Distinguish normal, warning, unavailable and low-confidence states without relying on color alone.
- Include loading, empty, error, success and partial-data states.
- Make it clear when a result is estimated, unavailable or awaiting clinician review.
- Avoid clutter and avoid showing every metric at equal visual priority.
- Ensure layouts work on the screen sizes already supported by the application.
- Do not introduce decorative UI that obscures clinical information.

## 10. Git and feature-branch workflow

Never implement feature work directly on `main`.

Use one feature branch per independently reviewable feature. Suggested branches:
- `feature/multiview-assessment`
- `feature/gait-cycle-analysis`
- `feature/annotated-gait-video`
- `feature/clinical-interpretation`
- `feature/progress-dashboard`
- `feature/exercise-recommendations`

Workflow:
1. Check the current branch and working tree before making changes.
2. Do not overwrite or discard pre-existing user changes.
3. Start each feature branch from the latest approved `main`, unless the user explicitly requests a different base.
4. Implement only the scoped feature and necessary integration points.
5. Keep commits focused and descriptive if committing is requested or part of the established workflow.
6. Run relevant tests and regression checks.
7. Summarize changed files, schema/API changes, test results and known limitations.
8. Stop and request review before merging.
9. Never merge, rebase, delete branches or push to a remote without explicit user authorization.
10. After an approved merge, start the next feature from the updated `main`.

Do not create all future feature branches from an outdated `main`. Dependent features should branch from the latest approved baseline after their dependencies have been merged.

## 11. Testing and definition of done

For every change:
- Run relevant unit tests.
- Run integration tests for affected data flows and APIs.
- Run type checking, linting and build checks when available.
- Test loading, empty, error and partial-data states.
- Test persistence and retrieval where data is stored.
- Test role-based access for affected patient/clinician workflows.
- Check that existing functionality has not regressed.
- Add or update tests for new calculations, validation rules and edge cases.
- Do not claim tests passed unless they were actually run and passed.

A feature is ready for review only when:
- The requested behavior is implemented.
- Acceptance criteria are checked.
- Relevant tests pass.
- No known critical or high-severity defects remain.
- Data integrity and permissions are preserved.
- Limitations and unverified clinical assumptions are documented.

Software tests do not establish clinical validity. Clinical algorithms require separate validation against appropriate reference data and qualified clinical review.

## 12. Communication and execution style

- Be concise and precise.
- Work one concrete task at a time.
- Do not repeatedly restate the roadmap or established context.
- Investigate before asking questions.
- Ask only when genuinely blocked by information or access that cannot be obtained from the repository.
- Do not expand scope without approval.
- Before substantial implementation, briefly state the inspected approach and affected areas.
- At the end, report what changed, what was tested, what remains incomplete and whether the branch is ready for review.
- Do not claim completion prematurely.

## 13. Feature-specific task prompts

These workspace rules define persistent constraints. The user will provide a separate task prompt for each feature.

A feature prompt should define:
- Feature name and branch.
- Objective.
- Scope and functional requirements.
- Acceptance criteria.
- Dependencies.

Follow these workspace rules automatically; do not ask the user to repeat them in each feature prompt.
