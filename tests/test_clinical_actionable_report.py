from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np
from fastapi.testclient import TestClient

from src.api.auth.security import create_access_token, hash_password
from src.api.main import app
from src.assessment.assessment_schema import (
    AssessmentContext,
    AssessmentStatus,
    FeatureInterpretation,
    GaitAssessment,
)
from src.database.database import Base, get_engine, get_session_factory
from src.database.models import User
from src.feature_extraction.video_feature_extractor import extract_video_features
from src.gait_events.gait_cycle_segmenter import GaitCycle
from src.pose_estimation.landmark_schema import FramePose, Landmark
from src.reporting.clinical_actionable_report import generate_clinical_actionable_report


def _lm(name: str, x: float, y: float, conf: float = 0.95) -> Landmark:
    return Landmark(
        name=name,
        x_px=x,
        y_px=y,
        x_norm=x / 640.0,
        y_norm=y / 480.0,
        confidence=conf,
        is_visible=True,
    )


def _pose(frame_idx: int, ts: float, lms: dict[str, Landmark]) -> FramePose:
    return FramePose(
        frame_index=frame_idx,
        timestamp_s=ts,
        model_name="synthetic",
        model_version="1.0",
        device="cpu",
        image_width=640,
        image_height=480,
        landmarks=lms,
    )


def _make_side_poses(n_frames: int = 60, height_px: float = 340.0) -> tuple[list[FramePose], list[GaitCycle]]:
    poses: list[FramePose] = []
    nose_y = 60.0
    ankle_y_base = nose_y + height_px / 1.12
    for i in range(n_frames):
        phase = 2.0 * np.pi * (i % 30) / 30.0
        l_x = 300.0 + 45.0 * np.sin(phase)
        r_x = 300.0 - 45.0 * np.sin(phase)
        l_ank_y = ankle_y_base - max(0.0, 25.0 * np.sin(phase))
        r_ank_y = ankle_y_base - max(0.0, -25.0 * np.sin(phase))
        lms = {
            "nose": _lm("nose", 300.0, nose_y),
            "left_hip": _lm("left_hip", 300.0, 210.0),
            "right_hip": _lm("right_hip", 300.0, 210.0),
            "left_knee": _lm("left_knee", l_x, 285.0),
            "right_knee": _lm("right_knee", r_x, 285.0),
            "left_ankle": _lm("left_ankle", l_x, l_ank_y),
            "right_ankle": _lm("right_ankle", r_x, r_ank_y),
            "left_foot_index": _lm("left_foot_index", l_x + 18.0, l_ank_y + 5.0, 0.9),
            "right_foot_index": _lm("right_foot_index", r_x + 18.0, r_ank_y + 5.0, 0.9),
        }
        poses.append(_pose(i, i / 30.0, lms))

    cycles = [
        GaitCycle(
            cycle_id="left_1",
            side="left",
            start_frame=0,
            end_frame=29,
            start_timestamp_s=0.0,
            end_timestamp_s=0.967,
            duration_s=0.967,
            event_confidence=0.9,
            is_complete=True,
        ),
        GaitCycle(
            cycle_id="right_1",
            side="right",
            start_frame=15,
            end_frame=44,
            start_timestamp_s=0.5,
            end_timestamp_s=1.467,
            duration_s=0.967,
            event_confidence=0.9,
            is_complete=True,
        ),
    ]
    return poses, cycles


def test_height_scaled_and_ankle_features_extracted():
    poses, cycles = _make_side_poses()
    feats = extract_video_features(poses, cycles, camera_view="side", height_m=1.70, leg_length_m=0.88)
    by_name = {f.feature_name: f for f in feats}

    assert by_name["left_step_length_m"].value is not None and by_name["left_step_length_m"].value > 0
    assert by_name["right_step_length_m"].value is not None and by_name["right_step_length_m"].value > 0
    assert by_name["estimated_gait_speed_ms"].value is not None and by_name["estimated_gait_speed_ms"].value > 0
    assert by_name["step_length_normalized_height"].value is not None
    assert by_name["step_length_normalized_leg"].value is not None
    assert by_name["left_ankle_dorsiflexion_rom"].value is not None
    assert by_name["left_toe_clearance_proxy_norm"].value is not None


def test_missing_height_marks_gait_speed_unavailable():
    poses, cycles = _make_side_poses()
    feats = extract_video_features(poses, cycles, camera_view="side", height_m=None)
    by_name = {f.feature_name: f for f in feats}
    assert by_name["estimated_gait_speed_ms"].value is None
    assert by_name["estimated_gait_speed_ms"].quality_status == "unavailable"


def test_frontal_trunk_lean_and_pelvic_obliquity():
    poses = [
        _pose(
            i,
            i / 30.0,
            {
                "left_shoulder": _lm("left_shoulder", 280.0, 100.0, 0.9),
                "right_shoulder": _lm("right_shoulder", 340.0, 100.0, 0.9),
                "left_hip": _lm("left_hip", 275.0, 220.0, 0.9),
                "right_hip": _lm("right_hip", 315.0, 226.0, 0.9),
            },
        )
        for i in range(10)
    ]
    feats = extract_video_features(poses, [], camera_view="front")
    by_name = {f.feature_name: f for f in feats}
    assert by_name["trunk_lateral_lean_deg"].value is not None and by_name["trunk_lateral_lean_deg"].value > 0
    assert by_name["pelvic_obliquity_deg"].value is not None and by_name["pelvic_obliquity_deg"].value > 0


def _make_assessment(
    assessment_id: str,
    subject_id: str,
    session_id: str,
    features: dict[str, float],
) -> GaitAssessment:
    return GaitAssessment(
        assessment_id=assessment_id,
        context=AssessmentContext(subject_id=subject_id, session_id=session_id, camera_view="side"),
        overall_status=AssessmentStatus.supported,
        feature_interpretations=[
            FeatureInterpretation(
                feature_name=k,
                value=v,
                status=AssessmentStatus.supported,
                interpretation_text=f"{k}={v}",
                confidence=0.8,
            )
            for k, v in features.items()
        ],
    )


def test_clinical_actionable_report_structure_and_ollama_fallback():
    assessment = _make_assessment(
        "a1",
        "s1",
        "sess1",
        {
            "cadence_steps_per_min": 96.0,
            "estimated_gait_speed_ms": 0.68,
            "left_step_length_m": 0.40,
            "right_step_length_m": 0.50,
            "left_knee_flexion_extension_rom": 38.0,
            "right_knee_flexion_extension_rom": 58.0,
            "trunk_lateral_lean_deg": 7.5,
            "pelvic_obliquity_deg": 6.0,
        },
    )
    report = generate_clinical_actionable_report(
        assessment,
        diagnosis="Right hemiparesis post-stroke",
        assistive_device="Single-point cane",
        height_m=1.70,
        leg_length_m=0.88,
        clinical_concern="Tripping during swing phase",
        gait_cycle_summary={
            "left": {"stance_pct": 66.0, "swing_pct": 34.0},
            "right": {"stance_pct": 58.0, "swing_pct": 42.0},
        },
        use_llm=True,
        ollama_url="http://127.0.0.1:59999",  # guaranteed unreachable
    )

    md = report.content_md
    for heading in (
        "## Executive Clinical Snapshot",
        "## Calculated Indices & Normalization",
        "## Primary Impairment vs. Compensation Analysis",
        "## Fatigue & Cognitive Load Impact",
        "## Actionable Focus Areas for Next PT Session",
        "## Missing Key Metrics (Not Invented)",
    ):
        assert heading in md
    assert "Limited community ambulator" in md
    assert "Do not cue upright trunk correction prematurely" in md
    assert "step_width_m" in md
    assert report.report_data["llm_polish_status"] == "fallback_deterministic"
    assert report.report_data["indices"]["step_length_si_pct"] == 22.2


def test_clinical_actionable_report_ollama_success():
    assessment = _make_assessment("a2", "s2", "sess2", {"cadence_steps_per_min": 105.0})
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"response": "## Executive Clinical Snapshot\n- Polished summary"}
    mock_resp.raise_for_status.return_value = None

    with patch("src.reporting.clinical_actionable_report.httpx.Client") as mock_client_cls:
        mock_client = mock_client_cls.return_value.__enter__.return_value
        mock_client.post.return_value = mock_resp
        report = generate_clinical_actionable_report(assessment, use_llm=True)

    assert report.report_data["llm_polish_status"].startswith("applied")
    assert "Polished summary" in report.content_md


def test_api_subject_session_context_inheritance_and_report_endpoint(tmp_path):
    db_file = tmp_path / "test_clinical.db"
    db_url = f"sqlite:///{db_file}"
    engine = get_engine(db_url)
    Base.metadata.create_all(bind=engine)
    SessionLocal = get_session_factory(db_url)

    db = SessionLocal()
    user = User(
        id="clinician-1",
        username="clinician_test",
        hashed_password=hash_password("pass1234"),
        role="professional",
        organization_id="org-1",
    )
    db.add(user)
    db.commit()
    db.close()

    token = create_access_token({"sub": "clinician-1", "username": "clinician_test", "role": "professional"})
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        s_resp = client.post(
            "/api/v1/subjects",
            json={
                "display_name": "Patient A",
                "default_diagnosis": "Left TKR 6w post-op",
                "default_assistive_device": "Quad cane",
                "default_height_m": 1.70,
                "default_leg_length_m": 0.88,
            },
            headers=headers,
        )
        assert s_resp.status_code == 201, s_resp.text
        subject_id = s_resp.json()["id"]

        sess_resp = client.post(
            f"/api/v1/subjects/{subject_id}/sessions",
            json={"camera_view": "side", "clinical_concern": "Tripping during swing"},
            headers=headers,
        )
        assert sess_resp.status_code == 201, sess_resp.text
        sess_data = sess_resp.json()
        assert sess_data["diagnosis"] == "Left TKR 6w post-op"
        assert sess_data["assistive_device"] == "Quad cane"
        assert sess_data["height_m"] == 1.70
        assert sess_data["leg_length_m"] == 0.88
        assert sess_data["clinical_concern"] == "Tripping during swing"

        rep_resp = client.post(
            f"/api/v1/sessions/{sess_data['id']}/reports",
            json={"report_type": "clinical_actionable", "use_llm": False},
            headers=headers,
        )
        assert rep_resp.status_code == 201, rep_resp.text
        rep_data = rep_resp.json()
        assert rep_data["report_type"] == "clinical_actionable"
        assert rep_data["report_data"]["context"]["diagnosis"] == "Left TKR 6w post-op"
