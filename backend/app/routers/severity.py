"""Preliminary severity assessment and authorized responder review endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Accident, ResponseHistory, User
from app.schemas import AccidentOut, SeverityReviewRequest
from app.security import get_current_user, require_roles
from app.services.severity_engine import TRIAGE_DISCLAIMER, assess_preliminary_severity
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/severity", tags=["Severity Assessment"])


@router.get("/{accident_id}")
def get_severity_breakdown(
    accident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ = current_user
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    return {
        "accident_id": acc.id,
        "incident_code": acc.incident_code,
        "severity_level": acc.severity_level,
        "severity_score": acc.severity_score,
        "explanation": acc.severity_explanation,
        "disclaimer": TRIAGE_DISCLAIMER,
        "reviewed_by_user_id": acc.severity_reviewed_by,
        "reviewed_at": acc.severity_reviewed_at,
    }


@router.post("/{accident_id}/recalculate", response_model=AccidentOut)
def recalculate_severity(
    accident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("responder", "admin")),
):
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    level, score, explanation = assess_preliminary_severity(
        peak_accel_g=acc.peak_accel_g,
        peak_gyro_dps=acc.peak_gyro_dps,
        speed_at_impact_kmh=acc.speed_at_impact_kmh,
        vision_score=acc.vision_score,
        reported_injuries=acc.reported_injuries,
        accident_confidence=acc.accident_confidence,
    )
    acc.severity_level = level
    acc.severity_score = score
    acc.severity_explanation = explanation
    db.add(
        ResponseHistory(
            accident_id=acc.id,
            action="severity_recalculated",
            from_status=acc.status,
            to_status=acc.status,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            reason=f"Rule-based recalculation -> {level} ({score}/100)",
        )
    )
    db.commit()
    db.refresh(acc)
    return acc


@router.put("/{accident_id}/review", response_model=AccidentOut)
async def review_severity(
    accident_id: int,
    payload: SeverityReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("responder", "admin")),
):
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")

    prev_level = acc.severity_level
    acc.severity_level = payload.severity_level
    if payload.reported_injuries is not None:
        acc.reported_injuries = payload.reported_injuries
    acc.severity_reviewed_by = current_user.id
    acc.severity_reviewed_at = datetime.now(timezone.utc)

    exp = dict(acc.severity_explanation or {})
    exp["responder_override"] = {
        "previous_level": prev_level,
        "updated_level": payload.severity_level,
        "reason": payload.reason,
        "reviewer_id": current_user.id,
        "reviewer_name": current_user.full_name,
        "reviewed_at": acc.severity_reviewed_at.isoformat(),
    }
    acc.severity_explanation = exp

    db.add(
        ResponseHistory(
            accident_id=acc.id,
            action="severity_reviewed",
            from_status=acc.status,
            to_status=acc.status,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            reason=payload.reason,
            details_json={"from_severity": prev_level, "to_severity": payload.severity_level},
        )
    )
    db.commit()
    db.refresh(acc)

    await ws_manager.broadcast(
        event="accident_updated",
        data={"accident_id": acc.id, "incident_code": acc.incident_code, "severity_level": acc.severity_level},
        roles={"responder", "admin"},
    )
    return acc
