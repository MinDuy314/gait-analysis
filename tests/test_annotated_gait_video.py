"""Feature 03 — Interactive Annotated Gait Video & Clinical Observations tests."""

import json
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.auth.security import create_access_token, hash_password
from src.api.dependencies import get_db
from src.api.main import app
from src.core.config import AppConfig
from src.database.database import get_engine, get_session_factory, init_db
from src.database.models import Recording, Session as SessionModel, Subject, User
from src.pose_estimation.landmark_schema import FramePose, Landmark
from src.visualization.overlay_data import (
    build_overlay_payload,
    compute_frame_joint_angles,
    resolve_frame_phases,
    save_overlay_data,
)


def _lm(name: str, x: float, y: float, conf: float = 0.9, visible: bool = True) -> Landmark:
    return Landmark(
        name=name,
        x_px=x,
        y_px=y,
        x_norm=x / 640.0,
        y_norm=y / 480.0,
        confidence=conf,
        is_visible=visible,
    )


def _make_pose(frame_idx: int = 0, t: float = 0.0, landmarks=None) -> FramePose:
    return FramePose(
        frame_index=frame_idx,
        timestamp_s=t,
        model_name="mediapipe",
        model_version="1.0",
        device="cpu",
        image_width=640,
        image_height=480,
        landmarks=landmarks or {},
    )


# --------------------------------------------------------------------------- #
# Unit tests: joint angles, phases, overlay payload                           #
# --------------------------------------------------------------------------- #

def test_compute_frame_joint_angles_geometry_and_gating():
    # 90-degree knee bend: hip(100,100) -> knee(100,200) -> ankle(200,200) => raw 90 => flexion 90
    # Straight hip: shoulder(100,0) -> hip(100,100) -> knee(100,200) => raw 180 => flexion 0
    # Ankle: knee(100,200) -> ankle(200,200) -> foot_index(200,150) => raw 90 => dorsiflexion 0
    lms = {
        "left_shoulder": _lm("left_shoulder", 100, 0),
        "left_hip": _lm("left_hip", 100, 100),
        "left_knee": _lm("left_knee", 100, 200),
        "left_ankle": _lm("left_ankle", 200, 200),
        "left_foot_index": _lm("left_foot_index", 200, 150),
        # Right knee low confidence -> must be None
        "right_hip": _lm("right_hip", 100, 100, conf=0.9),
        "right_knee": _lm("right_knee", 100, 200, conf=0.2),
        "right_ankle": _lm("right_ankle", 100, 300, conf=0.9),
    }
    pose = _make_pose(landmarks=lms)

    side_angles = compute_frame_joint_angles(pose, "side")
    assert side_angles["left"]["hip"] == pytest.approx(0.0, abs=0.2)
    assert side_angles["left"]["knee"] == pytest.approx(90.0, abs=0.2)
    assert side_angles["left"]["ankle"] == pytest.approx(0.0, abs=0.2)
    assert side_angles["right"]["knee"] is None
    assert side_angles["right"]["ankle"] is None  # no right_foot_index

    # Non-side view must return None for all angles
    front_angles = compute_frame_joint_angles(pose, "front")
    assert front_angles["left"] == {"hip": None, "knee": None, "ankle": None}
    assert front_angles["right"] == {"hip": None, "knee": None, "ankle": None}


def test_resolve_frame_phases_and_overlay_payload():
    gca = {
        "status": "analysed",
        "events": [],
        "cycles": [
            {
                "cycle_index": 0,
                "side": "left",
                "status": "valid",
                "ic_time_s": 1.0,
                "to_time_s": 1.6,
                "next_ic_time_s": 2.0,
                "subphases": [
                    {"name": "loading_response", "available": True, "start_time_s": 1.0, "end_time_s": 1.15},
                ],
            },
            {
                "cycle_index": 1,
                "side": "right",
                "status": "incomplete",
                "ic_time_s": 1.5,
                "to_time_s": 2.1,
                "next_ic_time_s": 2.5,
            },
        ],
        "phase_metrics": [],
        "warnings": [],
    }
    p_stance = resolve_frame_phases(1.1, gca)
    assert p_stance["left"] == "stance"
    assert p_stance["left_subphase"] == "loading_response"
    assert p_stance["right"] == "unavailable"  # incomplete cycle excluded

    p_swing = resolve_frame_phases(1.75, gca)
    assert p_swing["left"] == "swing"

    payload = build_overlay_payload(
        recording_id="rec-1",
        session_id="sess-1",
        poses=[_make_pose(0, 1.1, {"left_hip": _lm("left_hip", 100, 100)})],
        gait_cycle_analysis=gca,
        camera_view="side",
        fps=30.0,
        width=640,
        height=480,
        duration_s=3.0,
        pose_model="yolo",
    )
    assert payload["is_estimated"] is True
    assert payload["has_frame_poses"] is True
    assert len(payload["frames"]) == 1
    assert payload["frames"][0]["phases"]["left"] == "stance"


# --------------------------------------------------------------------------- #
# API + RBAC + Persistence tests                                              #
# --------------------------------------------------------------------------- #

@pytest.fixture
def api_env(tmp_path):
    db_file = tmp_path / "test_f03.db"
    db_url = f"sqlite:///{db_file}"
    get_engine(db_url)
    init_db(db_url)
    SessionFactory = get_session_factory(db_url)

    def _override_db():
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    db = SessionFactory()

    # Create users
    patient1 = User(id=str(uuid.uuid4()), username="pat1", hashed_password=hash_password("pw"), role="individual", organization_id="org1")
    patient2 = User(id=str(uuid.uuid4()), username="pat2", hashed_password=hash_password("pw"), role="individual", organization_id="org1")
    clinician1 = User(id=str(uuid.uuid4()), username="doc1", hashed_password=hash_password("pw"), role="professional", organization_id="org1")
    clinician2 = User(id=str(uuid.uuid4()), username="doc2", hashed_password=hash_password("pw"), role="professional", organization_id="org1")
    other_org_doc = User(id=str(uuid.uuid4()), username="doc_org2", hashed_password=hash_password("pw"), role="professional", organization_id="org2")
    db.add_all([patient1, patient2, clinician1, clinician2, other_org_doc])
    db.commit()

    subj = Subject(id=str(uuid.uuid4()), display_name="P1", owner_id=patient1.id, organization_id="org1")
    db.add(subj)
    db.commit()

    sess = SessionModel(id=str(uuid.uuid4()), subject_id=subj.id, camera_view="side")
    db.add(sess)
    db.commit()

    # Store original video + overlay JSON under project data/uploads/test_f03
    data_dir = AppConfig().project_root / "data" / "uploads" / f"test_f03_{uuid.uuid4().hex[:8]}"
    data_dir.mkdir(parents=True, exist_ok=True)
    orig_file = data_dir / "walk_orig.mp4"
    orig_bytes = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
    orig_file.write_bytes(orig_bytes)

    overlay_file = data_dir / "overlay_walk_orig.json"
    save_overlay_data(
        build_overlay_payload("rec", sess.id, [_make_pose(0, 0.0, {"left_hip": _lm("left_hip", 10, 20)})], camera_view="side"),
        overlay_file,
    )

    rec = Recording(
        id=str(uuid.uuid4()),
        session_id=sess.id,
        original_filename="walk_orig.mp4",
        server_filename="walk_orig.mp4",
        file_path=str(orig_file.resolve()),
        overlay_data_path=str(overlay_file.resolve()),
        camera_view="side",
        fps=30.0,
    )
    legacy_rec = Recording(
        id=str(uuid.uuid4()),
        session_id=sess.id,
        original_filename="legacy.mp4",
        server_filename="legacy.mp4",
        file_path=str(orig_file.resolve()),
        overlay_data_path=None,
        camera_view="side",
    )
    db.add_all([rec, legacy_rec])
    db.commit()

    tokens = {
        "pat1": create_access_token({"sub": patient1.id, "role": "individual"}),
        "pat2": create_access_token({"sub": patient2.id, "role": "individual"}),
        "doc1": create_access_token({"sub": clinician1.id, "role": "professional"}),
        "doc2": create_access_token({"sub": clinician2.id, "role": "professional"}),
        "doc_org2": create_access_token({"sub": other_org_doc.id, "role": "professional"}),
    }

    yield TestClient(app), rec.id, legacy_rec.id, orig_file, orig_bytes, tokens

    db.close()
    app.dependency_overrides.clear()
    for p in data_dir.glob("*"):
        p.unlink(missing_ok=True)
    data_dir.rmdir()


def test_original_video_and_overlay_endpoints(api_env):
    client, rec_id, legacy_id, orig_file, orig_bytes, tokens = api_env
    h_pat1 = {"Authorization": f"Bearer {tokens['pat1']}"}
    h_pat2 = {"Authorization": f"Bearer {tokens['pat2']}"}

    # Original video preserved & streamed
    r = client.get(f"/api/v1/recordings/{rec_id}/original-video", headers=h_pat1)
    assert r.status_code == 200
    assert r.content == orig_bytes
    assert orig_file.read_bytes() == orig_bytes

    # Other patient blocked
    r_forbidden = client.get(f"/api/v1/recordings/{rec_id}/original-video", headers=h_pat2)
    assert r_forbidden.status_code == 403

    # Overlay data present
    r_ov = client.get(f"/api/v1/recordings/{rec_id}/overlay-data", headers=h_pat1)
    assert r_ov.status_code == 200
    assert r_ov.json()["has_frame_poses"] is True

    # Legacy recording degrades gracefully
    r_leg = client.get(f"/api/v1/recordings/{legacy_id}/overlay-data", headers=h_pat1)
    assert r_leg.status_code == 200
    assert r_leg.json()["has_frame_poses"] is False
    assert r_leg.json()["frames"] == []


def test_clinical_observations_crud_export_and_rbac(api_env):
    client, rec_id, _, _, _, tokens = api_env
    h_pat1 = {"Authorization": f"Bearer {tokens['pat1']}"}
    h_doc1 = {"Authorization": f"Bearer {tokens['doc1']}"}
    h_doc2 = {"Authorization": f"Bearer {tokens['doc2']}"}
    h_org2 = {"Authorization": f"Bearer {tokens['doc_org2']}"}

    # Patient cannot create observation
    r_pat_create = client.post(
        f"/api/v1/recordings/{rec_id}/observations",
        json={"timestamp_s": 1.25, "gait_phase": "stance", "leg": "left", "observation_text": "Note"},
        headers=h_pat1,
    )
    assert r_pat_create.status_code == 403

    # Validation rejects negative timestamp or blank text
    assert client.post(
        f"/api/v1/recordings/{rec_id}/observations",
        json={"timestamp_s": -0.5, "observation_text": "Bad"},
        headers=h_doc1,
    ).status_code == 422

    # Clinician creates observation
    r_create = client.post(
        f"/api/v1/recordings/{rec_id}/observations",
        json={"timestamp_s": 1.25, "gait_phase": "stance", "leg": "left", "observation_text": "Reduced knee flexion"},
        headers=h_doc1,
    )
    assert r_create.status_code == 201
    obs_id = r_create.json()["id"]

    # Patient can read own recording's observations
    r_list = client.get(f"/api/v1/recordings/{rec_id}/observations", headers=h_pat1)
    assert r_list.status_code == 200
    assert len(r_list.json()) == 1

    # Different org clinician blocked
    assert client.get(f"/api/v1/recordings/{rec_id}/observations", headers=h_org2).status_code == 403

    # Another clinician in same org cannot edit doc1's observation
    assert client.patch(
        f"/api/v1/observations/{obs_id}",
        json={"observation_text": "Tamper"},
        headers=h_doc2,
    ).status_code == 403

    # Creating clinician can edit
    r_patch = client.patch(
        f"/api/v1/observations/{obs_id}",
        json={"observation_text": "Updated observation"},
        headers=h_doc1,
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["observation_text"] == "Updated observation"

    # Export CSV & JSON
    r_csv = client.get(f"/api/v1/recordings/{rec_id}/observations/export?format=csv", headers=h_doc1)
    assert r_csv.status_code == 200
    assert "Updated observation" in r_csv.text

    r_json = client.get(f"/api/v1/recordings/{rec_id}/observations/export?format=json", headers=h_doc1)
    assert r_json.status_code == 200
    assert json.loads(r_json.text)[0]["observation_text"] == "Updated observation"

    # Delete
    assert client.delete(f"/api/v1/observations/{obs_id}", headers=h_doc1).status_code == 204
    assert client.get(f"/api/v1/recordings/{rec_id}/observations", headers=h_doc1).json() == []
