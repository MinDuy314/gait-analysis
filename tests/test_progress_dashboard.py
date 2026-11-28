"""Feature 05 — Multi-metric Rehabilitation Dashboard tests."""

import uuid
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from src.api.auth.security import create_access_token, hash_password
from src.api.dependencies import get_db
from src.api.main import app
from src.database.database import get_engine, get_session_factory, init_db
from src.database.models import (
    AnalysisJob,
    AssessmentRecord,
    ClinicalFindingRecord,
    GaitCycleAnalysisRecord,
    Session as SessionModel,
    Subject,
    User,
)


@pytest.fixture
def f05_env(tmp_path):
    db_file = tmp_path / "test_f05.db"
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

    pat1 = User(id=str(uuid.uuid4()), username="pat1_f05", hashed_password=hash_password("pw"), role="individual", organization_id="org1")
    pat2 = User(id=str(uuid.uuid4()), username="pat2_f05", hashed_password=hash_password("pw"), role="individual", organization_id="org1")
    doc = User(id=str(uuid.uuid4()), username="doc_f05", hashed_password=hash_password("pw"), role="professional", organization_id="org1")
    doc_other = User(id=str(uuid.uuid4()), username="doc_other_f05", hashed_password=hash_password("pw"), role="professional", organization_id="org2")
    db.add_all([pat1, pat2, doc, doc_other])
    db.commit()

    subj = Subject(id=str(uuid.uuid4()), display_name="Rehab Patient", owner_id=pat1.id, organization_id="org1")
    db.add(subj)
    db.commit()

    now = datetime.utcnow()
    dates = [now - timedelta(days=40), now - timedelta(days=15), now - timedelta(days=1)]
    sess_ids = []
    # Session 1: yolo, high asymmetry (0.70 vs 0.58 => SI ~18.75%)
    # Session 2: yolo, moderate asymmetry (0.65 vs 0.60 => SI ~8.0%)
    # Session 3: mediapipe, low asymmetry (0.62 vs 0.61 => SI ~1.63%)
    stance_pairs = [(0.70, 0.58), (0.65, 0.60), (0.62, 0.61)]
    models = ["yolo", "yolo", "mediapipe"]
    speeds = [0.95, 1.10, 1.25]
    cadences = [96.0, 104.0, 112.0]

    for i in range(3):
        s = SessionModel(
            id=str(uuid.uuid4()),
            subject_id=subj.id,
            camera_view="side",
            walking_speed_ms=speeds[i],
            calibration_status="uncalibrated",
            created_at=dates[i],
        )
        db.add(s)
        db.commit()
        sess_ids.append(s.id)

        db.add(AnalysisJob(
            id=str(uuid.uuid4()),
            session_id=s.id,
            subject_id=subj.id,
            status="completed",
            pose_model=models[i],
            created_at=dates[i],
        ))
        db.add(AssessmentRecord(
            id=str(uuid.uuid4()),
            subject_id=subj.id,
            session_id=s.id,
            pose_model=models[i],
            overall_status="supported",
            assessment_data={
                "feature_interpretations": [
                    {"feature_name": "cadence", "value": cadences[i], "status": "supported", "confidence": 0.9},
                    {"feature_name": "left_knee_flexion_extension_rom", "value": 52.0 + i * 4.0, "status": "supported", "confidence": 0.85},
                ]
            },
            created_at=dates[i],
        ))
        l_st, r_st = stance_pairs[i]
        db.add(GaitCycleAnalysisRecord(
            id=str(uuid.uuid4()),
            subject_id=subj.id,
            session_id=s.id,
            status="analysed",
            method_version="1.0",
            analysis_data={
                "phase_metrics": [
                    {"name": "stance_duration_s", "side": "left", "value": l_st, "unit": "s"},
                    {"name": "stance_duration_s", "side": "right", "value": r_st, "unit": "s"},
                    {"name": "stance_pct", "side": "left", "value": 62.0, "unit": "%"},
                    {"name": "stance_pct", "side": "right", "value": 60.0, "unit": "%"},
                    {"name": "swing_pct", "side": "left", "value": 38.0, "unit": "%"},
                    {"name": "swing_pct", "side": "right", "value": 40.0, "unit": "%"},
                ]
            },
        ))
        db.add(ClinicalFindingRecord(
            id=str(uuid.uuid4()),
            session_id=s.id,
            subject_id=subj.id,
            finding_key="temporal_gait_asymmetry_pct",
            category="gait_symmetry",
            title="Temporal Gait Asymmetry",
            severity_flag="review_recommended" if i < 2 else "within_reference",
            measurement_summary="SI",
            data_quality="good",
            system_interpretation="Obs",
            review_status="confirmed",
        ))
        db.commit()

    tokens = {
        "pat1": create_access_token({"sub": pat1.id, "role": "individual"}),
        "pat2": create_access_token({"sub": pat2.id, "role": "individual"}),
        "doc": create_access_token({"sub": doc.id, "role": "professional"}),
        "doc_other": create_access_token({"sub": doc_other.id, "role": "professional"}),
    }
    yield TestClient(app), subj.id, sess_ids, dates, tokens
    db.close()
    app.dependency_overrides.clear()


def test_multimetric_longitudinal_filters_and_methodology(f05_env):
    client, subj_id, _, dates, tokens = f05_env
    h_doc = {"Authorization": f"Bearer {tokens['doc']}"}

    r = client.get(f"/api/v1/subjects/{subj_id}/longitudinal", headers=h_doc)
    assert r.status_code == 200
    data = r.json()
    assert data["total_sessions"] == 3
    assert "metrics" in data
    assert "progress_observations" in data

    # Symmetry index decreased from ~18.75% to ~1.63% -> improved
    si = data["metrics"]["symmetry_index"]
    assert si["trend"] == "improved"
    assert si["absolute_change"] < 0

    # Uncalibrated step_length must remain unavailable (never fabricated)
    assert data["metrics"]["step_length"]["valid_count"] == 0

    # Methodology change detected (yolo -> mediapipe)
    assert any("yolo" in m and "mediapipe" in m for m in data["methodology_changes"])

    # Date filter: last 20 days -> only 2 sessions
    start_str = (dates[1] - timedelta(days=1)).strftime("%Y-%m-%d")
    r_filt = client.get(f"/api/v1/subjects/{subj_id}/longitudinal?start_date={start_str}", headers=h_doc)
    assert r_filt.status_code == 200
    assert r_filt.json()["total_sessions"] == 2


def test_compare_sessions_and_rbac(f05_env):
    client, subj_id, sess_ids, _, tokens = f05_env
    h_pat1 = {"Authorization": f"Bearer {tokens['pat1']}"}
    h_pat2 = {"Authorization": f"Bearer {tokens['pat2']}"}
    h_other = {"Authorization": f"Bearer {tokens['doc_other']}"}

    # Other patient & cross-org clinician blocked
    assert client.get(f"/api/v1/subjects/{subj_id}/longitudinal", headers=h_pat2).status_code == 403
    assert client.get(f"/api/v1/subjects/{subj_id}/longitudinal", headers=h_other).status_code == 403

    r_cmp = client.post(
        f"/api/v1/subjects/{subj_id}/compare-sessions",
        json={"session_id_1": sess_ids[0], "session_id_2": sess_ids[2]},
        headers=h_pat1,
    )
    assert r_cmp.status_code == 200
    cmp_data = r_cmp.json()
    assert len(cmp_data["measurement_changes"]) >= 1
    assert len(cmp_data["gait_phase_comparison"]) >= 1
    assert len(cmp_data["clinical_findings_comparison"]) == 1
    assert cmp_data["clinical_findings_comparison"][0]["changed"] is True
