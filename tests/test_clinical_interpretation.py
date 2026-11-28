"""Feature 04 — Clinical Interpretation Engine tests."""

import uuid
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from src.api.auth.security import create_access_token, hash_password
from src.api.dependencies import get_db
from src.api.main import app
from src.assessment.assessment_schema import AssessmentContext, AssessmentStatus, GaitAssessment
from src.database.database import get_engine, get_session_factory, init_db
from src.database.models import (
    AssessmentRecord,
    GaitCycleAnalysisRecord,
    Session as SessionModel,
    Subject,
    User,
)
from src.interpretation.calculation_engine import compute_clinical_indicators, symmetry_index_pct
from src.interpretation.explanation_layer import generate_grounded_explanation
from src.interpretation.rules_engine import REFERENCE_SPECS, evaluate_clinical_rules
from src.reporting.professional_report import generate_professional_report


def test_symmetry_index_and_calculation_boundaries():
    assert symmetry_index_pct(0.6, 0.6) == 0.0
    assert symmetry_index_pct(0.8, 0.4) == pytest.approx(66.67, abs=0.1)
    assert symmetry_index_pct(0.0, 0.0) is None
    assert symmetry_index_pct(None, 0.5) is None

    sess = SessionModel(id="s1", subject_id="sub1", walking_speed_ms=1.2, calibration_status="uncalibrated")
    ass = AssessmentRecord(
        id="a1",
        subject_id="sub1",
        session_id="s1",
        assessment_data={
            "feature_interpretations": [
                {"feature_name": "cadence", "value": 110.0, "confidence": 0.85},
                {"feature_name": "left_knee_flexion_extension_rom", "value": 60.0, "confidence": 0.8},
            ]
        },
    )
    gca = GaitCycleAnalysisRecord(
        id="g1",
        subject_id="sub1",
        session_id="s1",
        status="analysed",
        method_version="1.0",
        analysis_data={
            "phase_metrics": [
                {"name": "stance_duration_s", "side": "left", "value": 0.66, "confidence": 0.85},
                {"name": "stance_duration_s", "side": "right", "value": 0.60, "confidence": 0.85},
                {"name": "stance_pct", "side": "left", "value": 62.0, "confidence": 0.85},
                {"name": "stance_pct", "side": "right", "value": 60.0, "confidence": 0.85},
            ],
            "cycles": [
                {"status": "valid", "duration_s": 1.05},
                {"status": "valid", "duration_s": 1.00},
            ],
        },
    )
    ind = compute_clinical_indicators([ass], [gca], sess)
    assert ind["cadence_spm"].value == 110.0
    assert ind["left_right_stance_time_diff_s"].value == 0.06
    assert ind["temporal_gait_asymmetry_pct"].value > 5.0
    assert ind["left_right_step_length_diff"].data_quality == "unavailable"
    assert ind["gait_cycle_variability_cv_pct"].value is not None


def test_rules_engine_and_grounded_explanation():
    sess = SessionModel(id="s1", subject_id="sub1", walking_speed_ms=None)
    ind = compute_clinical_indicators([], [], sess)
    findings = evaluate_clinical_rules(ind)
    assert len(findings) > 0
    # Missing data must never be marked within_reference
    assert all(f["severity_flag"] == "unavailable" for f in findings)
    for key, spec in REFERENCE_SPECS.items():
        assert spec[3] and spec[4]  # documented source and population

    sample_rule = {
        "measurement_value": 112.0,
        "measurement_unit": "steps/min",
        "measurement_summary": "Cadence: 112.0 steps/min",
        "severity_flag": "within_reference",
        "reference_range": "100-125 steps/min",
        "reference_source": "Perry & Burnfield (2010)",
        "suggested_review_area": "Step frequency",
    }
    exp = generate_grounded_explanation(sample_rule)
    assert "112.0" in exp["system_interpretation"]
    assert exp["grounded_values"] == [112.0]


def test_consolidated_professional_report_includes_f04_sections():
    ctx = AssessmentContext(subject_id="sub1", session_id="s1", camera_view="side")
    ass = GaitAssessment(
        assessment_id="a1",
        context=ctx,
        overall_status=AssessmentStatus.supported,
        feature_interpretations=[],
        global_limitations=["2D estimate only"],
    )
    rep = generate_professional_report(
        ass,
        camera_views=["front", "side"],
        gait_cycle_summary={"counts": {"cycles_valid": 4, "cycles_total": 5}},
        clinical_findings=[
            {"title": "Cadence Within Reference Range", "severity_flag": "within_reference", "review_status": "confirmed", "interpretation": "110 steps/min"}
        ],
        clinical_observations=[
            {"timestamp_s": 1.2, "gait_phase": "stance", "leg": "left", "observation_text": "Mild knee stiffness"}
        ],
    )
    assert "Recorded Camera Views" in rep.content_md
    assert "Gait Cycle Analysis Summary" in rep.content_md
    assert "Structured Clinical Findings" in rep.content_md
    assert "Timestamped Clinician Observations" in rep.content_md


@pytest.fixture
def f04_api_env(tmp_path):
    db_file = tmp_path / "test_f04.db"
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

    pat = User(id=str(uuid.uuid4()), username="pat_f04", hashed_password=hash_password("pw"), role="individual", organization_id="org1")
    doc = User(id=str(uuid.uuid4()), username="doc_f04", hashed_password=hash_password("pw"), role="professional", organization_id="org1")
    doc_other = User(id=str(uuid.uuid4()), username="doc_other", hashed_password=hash_password("pw"), role="professional", organization_id="org2")
    db.add_all([pat, doc, doc_other])
    db.commit()

    subj = Subject(id=str(uuid.uuid4()), display_name="F04 Subject", owner_id=pat.id, organization_id="org1")
    db.add(subj)
    db.commit()

    sess = SessionModel(
        id=str(uuid.uuid4()),
        subject_id=subj.id,
        camera_view="side",
        walking_speed_ms=1.25,
        created_at=datetime.utcnow(),
    )
    db.add(sess)
    db.commit()

    ass = AssessmentRecord(
        id=str(uuid.uuid4()),
        subject_id=subj.id,
        session_id=sess.id,
        assessment_data={"feature_interpretations": [{"feature_name": "cadence", "value": 112.0, "confidence": 0.9}]},
        overall_status="supported",
    )
    db.add(ass)
    db.commit()

    tokens = {
        "pat": create_access_token({"sub": pat.id, "role": "individual"}),
        "doc": create_access_token({"sub": doc.id, "role": "professional"}),
        "doc_other": create_access_token({"sub": doc_other.id, "role": "professional"}),
    }
    yield TestClient(app), sess.id, tokens
    db.close()
    app.dependency_overrides.clear()


def test_interpretations_api_review_audit_and_rbac(f04_api_env):
    client, sess_id, tokens = f04_api_env
    h_pat = {"Authorization": f"Bearer {tokens['pat']}"}
    h_doc = {"Authorization": f"Bearer {tokens['doc']}"}
    h_other = {"Authorization": f"Bearer {tokens['doc_other']}"}

    # Clinician auto-generates on GET
    r_doc = client.get(f"/api/v1/sessions/{sess_id}/interpretations", headers=h_doc)
    assert r_doc.status_code == 200
    findings = r_doc.json()["findings"]
    assert len(findings) > 0
    cad = next(f for f in findings if f["finding_key"] == "cadence_spm")
    orig_sys_text = cad["system_interpretation"]

    # Patient sees 0 confirmed findings initially
    r_pat = client.get(f"/api/v1/sessions/{sess_id}/interpretations", headers=h_pat)
    assert r_pat.status_code == 200
    assert r_pat.json()["findings"] == []

    # Patient cannot review or generate
    assert client.patch(
        f"/api/v1/findings/{cad['id']}/review",
        json={"review_status": "confirmed"},
        headers=h_pat,
    ).status_code == 403
    assert client.post(f"/api/v1/sessions/{sess_id}/interpretations/generate", headers=h_pat).status_code == 403

    # Cross-org clinician blocked
    assert client.get(f"/api/v1/sessions/{sess_id}/interpretations", headers=h_other).status_code == 403

    # Clinician confirms & edits interpretation; system_interpretation stays immutable
    r_rev = client.patch(
        f"/api/v1/findings/{cad['id']}/review",
        json={
            "review_status": "confirmed",
            "clinician_interpretation": "Confirmed normal cadence.",
            "clinician_notes": "Patient walked comfortably.",
        },
        headers=h_doc,
    )
    assert r_rev.status_code == 200
    body = r_rev.json()
    assert body["review_status"] == "confirmed"
    assert body["system_interpretation"] == orig_sys_text
    assert body["clinician_interpretation"] == "Confirmed normal cadence."
    assert len(body["review_history"]) == 1

    # Patient now sees only the 1 confirmed finding, with clinician_notes stripped
    r_pat2 = client.get(f"/api/v1/sessions/{sess_id}/interpretations", headers=h_pat)
    assert len(r_pat2.json()["findings"]) == 1
    assert r_pat2.json()["findings"][0]["clinician_notes"] is None

    # Regenerate preserves prior clinician review
    r_regen = client.post(f"/api/v1/sessions/{sess_id}/interpretations/generate", headers=h_doc)
    assert r_regen.status_code == 200
    cad2 = next(f for f in r_regen.json()["findings"] if f["finding_key"] == "cadence_spm")
    assert cad2["review_status"] == "confirmed"
    assert cad2["clinician_interpretation"] == "Confirmed normal cadence."
