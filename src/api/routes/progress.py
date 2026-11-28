from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.api.dependencies import get_db
from src.api.auth.dependencies import get_current_user, verify_subject_access
from src.api.schemas.requests import CompareSessionsRequest
from src.database.models import (
    BaselineRecord, ProgressRecord, AssessmentRecord,
    GaitCycleAnalysisRecord, ClinicalFindingRecord, Recording, User,
)
from src.database.repositories import SubjectRepository, SessionRepository
from src.progress.progress_engine import ProgressEngine
from src.progress.longitudinal_service import build_longitudinal_progress

router = APIRouter(tags=["progress"])


@router.get("/api/v1/subjects/{subject_id}/longitudinal")
def get_longitudinal_progress(
    subject_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    s = SubjectRepository(db).get(subject_id)
    if not s:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(s, current_user)
    return build_longitudinal_progress(db, subject_id, start_date=start_date, end_date=end_date)


@router.get("/api/v1/subjects/{subject_id}/progress")
def get_progress(
    subject_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    s = SubjectRepository(db).get(subject_id)
    if not s:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(s, current_user)
    records = db.query(ProgressRecord).filter(
        ProgressRecord.subject_id == subject_id
    ).order_by(ProgressRecord.created_at.desc()).all()
    return {
        "subject_id": subject_id,
        "progress_records": [
            {
                "id": r.id,
                "comparison_type": r.comparison_type,
                "overall_category": r.overall_category,
                "created_at": r.created_at,
            }
            for r in records
        ],
    }


@router.get("/api/v1/subjects/{subject_id}/baselines")
def get_baselines(
    subject_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    s = SubjectRepository(db).get(subject_id)
    if not s:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(s, current_user)
    records = db.query(BaselineRecord).filter(
        BaselineRecord.subject_id == subject_id
    ).order_by(BaselineRecord.version.desc()).all()
    return {
        "subject_id": subject_id,
        "baselines": [
            {
                "id": r.id,
                "version": r.version,
                "is_current": r.is_current,
                "n_sessions": r.n_sessions,
                "created_at": r.created_at,
            }
            for r in records
        ],
    }


@router.post("/api/v1/subjects/{subject_id}/compare-sessions")
def compare_sessions(
    subject_id: str,
    payload: CompareSessionsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    s = SubjectRepository(db).get(subject_id)
    if not s:
        raise HTTPException(status_code=404, detail="Subject not found")
    verify_subject_access(s, current_user)
    s1 = SessionRepository(db).get(payload.session_id_1)
    s2 = SessionRepository(db).get(payload.session_id_2)
    if not s1 or not s2:
        raise HTTPException(status_code=404, detail="One or both sessions not found")
    if s1.subject_id != subject_id or s2.subject_id != subject_id:
        raise HTTPException(status_code=400, detail="Both sessions must belong to the specified subject")

    a1 = db.query(AssessmentRecord).filter(
        AssessmentRecord.session_id == payload.session_id_1
    ).order_by(AssessmentRecord.created_at.desc()).first()
    a2 = db.query(AssessmentRecord).filter(
        AssessmentRecord.session_id == payload.session_id_2
    ).order_by(AssessmentRecord.created_at.desc()).first()

    comparability_limitations = []
    if s1.camera_view != s2.camera_view:
        comparability_limitations.append(
            f"Camera view mismatch ({s1.camera_view or 'unknown'} vs {s2.camera_view or 'unknown'}) — direct comparison is limited."
        )
    if not a1 or not a2:
        comparability_limitations.append("One or both sessions lack a completed assessment.")

    comparability = "comparable"
    if not a1 or not a2:
        comparability = "insufficient_data"
    elif s1.camera_view != s2.camera_view:
        comparability = "conditionally_comparable"

    measurement_changes = []
    if a1 and a2 and a1.assessment_data and a2.assessment_data:
        interps1 = {
            f["feature_name"]: f
            for f in (a1.assessment_data.get("feature_interpretations") or [])
            if f.get("value") is not None
        }
        interps2 = {
            f["feature_name"]: f
            for f in (a2.assessment_data.get("feature_interpretations") or [])
            if f.get("value") is not None
        }
        for fname, f1 in interps1.items():
            if fname in interps2:
                f2 = interps2[fname]
                v1 = float(f1["value"])
                v2 = float(f2["value"])
                delta = round(v2 - v1, 3)
                pct = round(((v2 - v1) / v1) * 100.0, 2) if v1 != 0 else None
                measurement_changes.append({
                    "feature_name": fname,
                    "category": f2.get("category") or f1.get("category"),
                    "unit": f2.get("unit") or f1.get("unit") or "",
                    "session_1_value": v1,
                    "session_2_value": v2,
                    "delta": delta,
                    "percent_change": pct,
                })

    if a1 and a2 and a1.pose_model and a2.pose_model and a1.pose_model != a2.pose_model:
        comparability_limitations.append(
            f"Pose model changed between sessions ({a1.pose_model} vs {a2.pose_model})."
        )

    # Gait phase comparison (Feature 02 + Feature 05)
    gca1 = db.query(GaitCycleAnalysisRecord).filter(
        GaitCycleAnalysisRecord.session_id == payload.session_id_1,
        GaitCycleAnalysisRecord.status == "analysed",
    ).order_by(GaitCycleAnalysisRecord.updated_at.desc()).first()
    gca2 = db.query(GaitCycleAnalysisRecord).filter(
        GaitCycleAnalysisRecord.session_id == payload.session_id_2,
        GaitCycleAnalysisRecord.status == "analysed",
    ).order_by(GaitCycleAnalysisRecord.updated_at.desc()).first()
    gait_phase_comparison = []
    if gca1 and gca2 and gca1.analysis_data and gca2.analysis_data:
        pm1 = {(m.get("name"), m.get("side")): m for m in (gca1.analysis_data.get("phase_metrics") or [])}
        pm2 = {(m.get("name"), m.get("side")): m for m in (gca2.analysis_data.get("phase_metrics") or [])}
        for key, m1 in pm1.items():
            if key in pm2 and m1.get("value") is not None and pm2[key].get("value") is not None:
                v1 = float(m1["value"])
                v2 = float(pm2[key]["value"])
                gait_phase_comparison.append({
                    "metric": key[0],
                    "side": key[1],
                    "unit": m1.get("unit") or "",
                    "session_1_value": round(v1, 3),
                    "session_2_value": round(v2, 3),
                    "delta": round(v2 - v1, 3),
                    "percent_change": round(((v2 - v1) / v1) * 100.0, 2) if v1 != 0 else None,
                })

    # Clinical findings comparison (Feature 04 + Feature 05)
    cf1 = {f.finding_key: f for f in db.query(ClinicalFindingRecord).filter(ClinicalFindingRecord.session_id == payload.session_id_1).all()}
    cf2 = {f.finding_key: f for f in db.query(ClinicalFindingRecord).filter(ClinicalFindingRecord.session_id == payload.session_id_2).all()}
    clinical_findings_comparison = []
    for k in sorted(set(cf1.keys()) | set(cf2.keys())):
        f1, f2 = cf1.get(k), cf2.get(k)
        s1_sev = f1.severity_flag if f1 else "unavailable"
        s2_sev = f2.severity_flag if f2 else "unavailable"
        clinical_findings_comparison.append({
            "finding_key": k,
            "title": (f2 or f1).title,
            "session_1_severity": s1_sev,
            "session_2_severity": s2_sev,
            "session_1_review_status": f1.review_status if f1 else None,
            "session_2_review_status": f2.review_status if f2 else None,
            "changed": s1_sev != s2_sev,
        })

    recs1 = db.query(Recording).filter(Recording.session_id == payload.session_id_1, Recording.is_deleted == False).all()
    recs2 = db.query(Recording).filter(Recording.session_id == payload.session_id_2, Recording.is_deleted == False).all()

    return {
        "subject_id": subject_id,
        "session_1": payload.session_id_1,
        "session_2": payload.session_id_2,
        "comparability": comparability,
        "comparability_limitations": comparability_limitations,
        "measurement_changes": measurement_changes,
        "gait_phase_comparison": gait_phase_comparison,
        "clinical_findings_comparison": clinical_findings_comparison,
        "session_1_recordings": [{"id": r.id, "camera_view": r.camera_view} for r in recs1],
        "session_2_recordings": [{"id": r.id, "camera_view": r.camera_view} for r in recs2],
    }
