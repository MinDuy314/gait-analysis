"""Feature 06 — Exercise Recommendations, Clinician Approval & Adherence tests."""

import uuid

import pytest
from fastapi.testclient import TestClient

from src.api.auth.security import create_access_token, hash_password
from src.api.dependencies import get_db
from src.api.main import app
from src.database.database import get_engine, get_session_factory, init_db
from src.database.models import ClinicalFindingRecord, Session as SessionModel, Subject, User


@pytest.fixture
def f06_env(tmp_path):
    db_file = tmp_path / "test_f06.db"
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

    pat1 = User(id=str(uuid.uuid4()), username="pat1_f06", hashed_password=hash_password("pw"), role="individual", organization_id="org1")
    pat2 = User(id=str(uuid.uuid4()), username="pat2_f06", hashed_password=hash_password("pw"), role="individual", organization_id="org1")
    doc = User(id=str(uuid.uuid4()), username="doc_f06", hashed_password=hash_password("pw"), role="professional", organization_id="org1")
    doc_other = User(id=str(uuid.uuid4()), username="doc_other_f06", hashed_password=hash_password("pw"), role="professional", organization_id="org2")
    db.add_all([pat1, pat2, doc, doc_other])
    db.commit()

    subj = Subject(id=str(uuid.uuid4()), display_name="Exercise Patient", owner_id=pat1.id, organization_id="org1")
    db.add(subj)
    db.commit()

    sess = SessionModel(id=str(uuid.uuid4()), subject_id=subj.id, camera_view="side")
    db.add(sess)
    db.commit()

    finding = ClinicalFindingRecord(
        id=str(uuid.uuid4()),
        session_id=sess.id,
        subject_id=subj.id,
        finding_key="knee_flexion_rom_deg",
        category="joint_mobility",
        title="Knee Flexion ROM Outside Reference Range",
        severity_flag="review_recommended",
        measurement_value=42.0,
        measurement_unit="deg",
        measurement_summary="Knee Flexion ROM: 42.0 deg",
        data_quality="good",
        system_interpretation="Reduced knee flexion ROM.",
        review_status="pending_review",
    )
    db.add(finding)
    db.commit()

    tokens = {
        "pat1": create_access_token({"sub": pat1.id, "role": "individual"}),
        "pat2": create_access_token({"sub": pat2.id, "role": "individual"}),
        "doc": create_access_token({"sub": doc.id, "role": "professional"}),
        "doc_other": create_access_token({"sub": doc_other.id, "role": "professional"}),
    }
    yield TestClient(app), subj.id, sess.id, finding.id, doc.id, tokens
    db.close()
    app.dependency_overrides.clear()


def test_library_and_safety_gated_suggestions(f06_env):
    client, subj_id, sess_id, finding_id, _, tokens = f06_env
    h_doc = {"Authorization": f"Bearer {tokens['doc']}"}
    h_pat1 = {"Authorization": f"Bearer {tokens['pat1']}"}

    # Library seeds 8 default exercises and supports filtering
    r_lib = client.get("/api/v1/exercises", headers=h_pat1)
    assert r_lib.status_code == 200
    assert len(r_lib.json()) == 8

    r_knee = client.get("/api/v1/exercises?target_body_area=knee", headers=h_doc)
    assert r_knee.status_code == 200
    assert len(r_knee.json()) >= 2

    # Unreviewed findings -> safety gate blocks suggestions
    r_sug1 = client.get(f"/api/v1/sessions/{sess_id}/exercise-suggestions", headers=h_doc)
    assert r_sug1.status_code == 200
    assert r_sug1.json()["requires_clinical_review"] is True
    assert r_sug1.json()["suggestions"] == []

    # Confirm finding -> suggestions appear
    assert client.patch(
        f"/api/v1/findings/{finding_id}/review",
        json={"review_status": "confirmed"},
        headers=h_doc,
    ).status_code == 200

    r_sug2 = client.get(f"/api/v1/sessions/{sess_id}/exercise-suggestions", headers=h_doc)
    assert r_sug2.status_code == 200
    assert r_sug2.json()["requires_clinical_review"] is False
    assert len(r_sug2.json()["suggestions"]) >= 1
    assert all(s["is_suggestion_only"] is True for s in r_sug2.json()["suggestions"])


def test_assignments_adherence_and_rbac(f06_env):
    client, subj_id, sess_id, finding_id, doc_id, tokens = f06_env
    h_doc = {"Authorization": f"Bearer {tokens['doc']}"}
    h_pat1 = {"Authorization": f"Bearer {tokens['pat1']}"}
    h_pat2 = {"Authorization": f"Bearer {tokens['pat2']}"}
    h_other = {"Authorization": f"Bearer {tokens['doc_other']}"}

    ex_id = client.get("/api/v1/exercises", headers=h_doc).json()[0]["id"]

    # Patient cannot create exercises, view clinician suggestions, or assign exercises
    assert client.post(
        "/api/v1/exercises",
        json={
            "slug": "custom_1", "name": "Custom", "description": "Desc",
            "target_body_area": "knee", "rehabilitation_objective": "Obj",
            "instructions": ["Step 1"],
        },
        headers=h_pat1,
    ).status_code == 403
    assert client.get(f"/api/v1/sessions/{sess_id}/exercise-suggestions", headers=h_pat1).status_code == 403
    assert client.post(
        f"/api/v1/subjects/{subj_id}/exercise-assignments",
        json={"exercise_id": ex_id},
        headers=h_pat1,
    ).status_code == 403

    # Clinician assigns & approves
    r_assign = client.post(
        f"/api/v1/subjects/{subj_id}/exercise-assignments",
        json={"exercise_id": ex_id, "session_id": sess_id, "sets": 3, "reps": 12, "frequency_per_week": 4},
        headers=h_doc,
    )
    assert r_assign.status_code == 201
    assign_id = r_assign.json()["id"]
    assert r_assign.json()["approved_by"] == doc_id
    assert r_assign.json()["approved_at"] is not None

    # Patient logs completed, partially_completed, missed
    assert client.post(
        f"/api/v1/exercise-assignments/{assign_id}/completions",
        json={"completion_status": "completed", "actual_sets": 3, "actual_reps": 12},
        headers=h_pat1,
    ).status_code == 201
    assert client.post(
        f"/api/v1/exercise-assignments/{assign_id}/completions",
        json={"completion_status": "partially_completed", "actual_reps": 6, "pain_or_discomfort": True, "patient_feedback": "Mild soreness"},
        headers=h_pat1,
    ).status_code == 201
    assert client.post(
        f"/api/v1/exercise-assignments/{assign_id}/completions",
        json={"completion_status": "missed"},
        headers=h_pat1,
    ).status_code == 201

    # Adherence stats: (1 + 0.5) / 3 = 50.0%
    r_adh = client.get(f"/api/v1/subjects/{subj_id}/exercise-adherence", headers=h_doc)
    assert r_adh.status_code == 200
    adh = r_adh.json()
    assert adh["completed_count"] == 1
    assert adh["partially_completed_count"] == 1
    assert adh["missed_count"] == 1
    assert adh["completion_rate_pct"] == 50.0
    assert adh["pain_alerts_count"] == 1

    # Other patient & cross-org clinician blocked
    assert client.get(f"/api/v1/subjects/{subj_id}/exercise-assignments", headers=h_pat2).status_code == 403
    assert client.get(f"/api/v1/subjects/{subj_id}/exercise-adherence", headers=h_other).status_code == 403

    # Clinician discontinues assignment
    r_disc = client.patch(
        f"/api/v1/exercise-assignments/{assign_id}",
        json={"status": "discontinued", "discontinued_reason": "Progressed to next phase"},
        headers=h_doc,
    )
    assert r_disc.status_code == 200
    assert r_disc.json()["status"] == "discontinued"
    assert r_disc.json()["discontinued_at"] is not None
