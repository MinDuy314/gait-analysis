"""Structured rehabilitation exercise library (Feature 06)."""

from __future__ import annotations

from typing import Any, Dict, List
from sqlalchemy.orm import Session as DBSession

from src.database.repositories import ExerciseRepository

DEFAULT_EXERCISES: List[Dict[str, Any]] = [
    {
        "slug": "standing_heel_raises",
        "name": "Standing Heel Raises",
        "description": "Controlled bilateral or supported calf raises to strengthen ankle plantarflexors for push-off.",
        "target_body_area": "ankle_calf",
        "rehabilitation_objective": "Improve ankle plantarflexion push-off power and terminal stance propulsion.",
        "difficulty_level": "beginner",
        "instructions": [
            "Stand upright holding the back of a sturdy chair or counter for light balance.",
            "Slowly rise onto the balls of both feet over 2 seconds.",
            "Pause for 1 second at the top, then lower heels slowly over 3 seconds.",
        ],
        "demo_video_url": None,
        "recommended_reps": 12,
        "recommended_sets": 3,
        "recommended_duration_s": None,
        "contraindications": ["Acute Achilles tendonitis", "Severe ankle pain or recent fracture"],
        "relevant_finding_keys": ["stance_pct_bilateral", "walking_speed_ms", "cadence_spm"],
    },
    {
        "slug": "seated_knee_flexion_slides",
        "name": "Seated Knee Flexion Heel Slides",
        "description": "Gentle active-assisted knee flexion mobility exercise in a seated position.",
        "target_body_area": "knee",
        "rehabilitation_objective": "Increase sagittal knee flexion range of motion for swing-phase foot clearance.",
        "difficulty_level": "beginner",
        "instructions": [
            "Sit upright on a firm chair with both feet flat on the floor.",
            "Slide one heel backward along the floor as far as comfortable without lifting the hip.",
            "Hold for 5 seconds, then slowly slide forward to the starting position.",
        ],
        "demo_video_url": None,
        "recommended_reps": 10,
        "recommended_sets": 3,
        "recommended_duration_s": None,
        "contraindications": ["Post-surgical flexion restriction", "Acute joint effusion with sharp pain"],
        "relevant_finding_keys": ["knee_flexion_rom_deg"],
    },
    {
        "slug": "standing_hamstring_curls",
        "name": "Supported Standing Hamstring Curls",
        "description": "Active knee flexion against gravity while standing with upper-body support.",
        "target_body_area": "knee",
        "rehabilitation_objective": "Strengthen knee flexors and improve swing-phase knee flexion.",
        "difficulty_level": "intermediate",
        "instructions": [
            "Stand facing a counter or sturdy chair with both hands resting lightly for support.",
            "Bend one knee to bring the heel toward the buttock while keeping thighs aligned.",
            "Lower the foot slowly with control.",
        ],
        "demo_video_url": None,
        "recommended_reps": 10,
        "recommended_sets": 2,
        "recommended_duration_s": None,
        "contraindications": ["Acute hamstring strain", "Uncontrolled standing balance"],
        "relevant_finding_keys": ["knee_flexion_rom_deg", "left_right_swing_time_diff_s"],
    },
    {
        "slug": "weight_shift_stepping",
        "name": "Controlled Lateral & Forward Weight Shifts",
        "description": "Structured weight-transfer practice to normalize stance duration symmetry.",
        "target_body_area": "balance_symmetry",
        "rehabilitation_objective": "Improve bilateral weight-bearing symmetry and double-support stability.",
        "difficulty_level": "beginner",
        "instructions": [
            "Stand with feet hip-width apart near a counter.",
            "Shift weight smoothly onto the left leg for 3 seconds, then onto the right leg for 3 seconds.",
            "Keep trunk upright without excessive lateral lean.",
        ],
        "demo_video_url": None,
        "recommended_reps": 10,
        "recommended_sets": 2,
        "recommended_duration_s": None,
        "contraindications": ["Severe dizziness or orthostatic hypotension"],
        "relevant_finding_keys": [
            "left_right_stance_time_diff_s",
            "temporal_gait_asymmetry_pct",
            "double_support_pct",
        ],
    },
    {
        "slug": "tandem_stance_balance",
        "name": "Supported Tandem Stance Balance",
        "description": "Heel-to-toe standing balance drill with nearby hand support.",
        "target_body_area": "balance_symmetry",
        "rehabilitation_objective": "Enhance mediolateral postural stability and reduce gait variability.",
        "difficulty_level": "intermediate",
        "instructions": [
            "Stand next to a counter or wall.",
            "Place one foot directly in front of the other (heel-to-toe).",
            "Hold steady for up to 20–30 seconds, then switch lead foot.",
        ],
        "demo_video_url": None,
        "recommended_reps": 4,
        "recommended_sets": 2,
        "recommended_duration_s": 30,
        "contraindications": ["High fall risk without supervision", "Acute vestibular symptoms"],
        "relevant_finding_keys": [
            "double_support_pct",
            "trunk_lateral_displacement_px",
            "gait_cycle_variability_cv_pct",
        ],
    },
    {
        "slug": "single_leg_supported_balance",
        "name": "Supported Single-Leg Stance",
        "description": "Unilateral stance hold with light fingertip support.",
        "target_body_area": "hip_pelvis",
        "rehabilitation_objective": "Build single-limb stance stability and pelvic control.",
        "difficulty_level": "intermediate",
        "instructions": [
            "Stand beside a sturdy support surface.",
            "Lift one foot slightly off the ground without letting the hip drop.",
            "Hold for 10–15 seconds and repeat on the opposite leg.",
        ],
        "demo_video_url": None,
        "recommended_reps": 5,
        "recommended_sets": 2,
        "recommended_duration_s": 15,
        "contraindications": ["Unstable ankle/knee", "Weight-bearing precautions"],
        "relevant_finding_keys": [
            "left_right_stance_time_diff_s",
            "temporal_gait_asymmetry_pct",
            "trunk_lateral_displacement_px",
        ],
    },
    {
        "slug": "paced_interval_walking",
        "name": "Paced Interval Walking",
        "description": "Structured overground walking intervals with consistent step rhythm.",
        "target_body_area": "endurance_gait",
        "rehabilitation_objective": "Improve walking endurance, cadence consistency, and comfortable walking speed.",
        "difficulty_level": "beginner",
        "instructions": [
            "Walk on a flat, obstacle-free surface at a comfortable, steady pace.",
            "Focus on even step timing and upright posture.",
            "Rest for 1 minute between intervals if fatigued.",
        ],
        "demo_video_url": None,
        "recommended_reps": 3,
        "recommended_sets": 1,
        "recommended_duration_s": 180,
        "contraindications": ["Unstable cardiopulmonary symptoms", "Acute lower-limb pain"],
        "relevant_finding_keys": [
            "walking_speed_ms",
            "cadence_spm",
            "gait_cycle_variability_cv_pct",
        ],
    },
    {
        "slug": "hip_abductor_side_steps",
        "name": "Standing Hip Abductor Side Steps",
        "description": "Controlled lateral stepping to strengthen hip abductors and stabilize pelvis.",
        "target_body_area": "hip_pelvis",
        "rehabilitation_objective": "Reduce excessive trunk lateral sway and improve frontal-plane pelvic stability.",
        "difficulty_level": "intermediate",
        "instructions": [
            "Stand facing a counter with knees slightly soft.",
            "Take 5 controlled side steps to the left, keeping toes pointing forward.",
            "Return 5 steps to the right without dragging feet.",
        ],
        "demo_video_url": None,
        "recommended_reps": 10,
        "recommended_sets": 2,
        "recommended_duration_s": None,
        "contraindications": ["Acute hip bursitis", "Lateral hip pain with weight-bearing"],
        "relevant_finding_keys": ["trunk_lateral_displacement_px", "temporal_gait_asymmetry_pct"],
    },
]


def ensure_default_exercises(db: DBSession) -> None:
    """Idempotently seed default exercises if missing."""
    repo = ExerciseRepository(db)
    for item in DEFAULT_EXERCISES:
        if repo.get_by_slug(item["slug"]) is None:
            repo.create(**item)
