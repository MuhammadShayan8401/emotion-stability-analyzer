from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import CamSession, EmotionSample, TextCheckin, User

router = APIRouter(prefix="/api/account", tags=["account"])


@router.get("/export")
def export_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Everything we hold about the user (GDPR-style access/portability)."""
    sessions = db.scalars(select(CamSession).where(CamSession.user_id == user.id)).all()
    out_sessions = []
    for s in sessions:
        samples = db.scalars(select(EmotionSample).where(EmotionSample.session_id == s.id).order_by(EmotionSample.t)).all()
        out_sessions.append(
            {
                "id": s.id,
                "label": s.label,
                "started_at": s.started_at,
                "ended_at": s.ended_at,
                "seconds": s.seconds,
                "words": s.words,
                "speech_seconds": s.speech_seconds,
                "fillers": s.fillers,
                "samples": [{"t": x.t, "happy": x.happy, "neutral": x.neutral, "sad": x.sad} for x in samples],
            }
        )
    checkins = db.scalars(select(TextCheckin).where(TextCheckin.user_id == user.id)).all()
    return {
        "user": {"email": user.email, "plan": user.plan, "consent_at": user.consent_at, "terms_accepted_at": user.terms_accepted_at, "created_at": user.created_at},
        "camera_sessions": out_sessions,
        "text_checkins": [{"created_at": c.created_at, "label": c.label, "probs": c.probs} for c in checkins],
    }


@router.delete("", status_code=204)
def delete_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Permanently deletes the account and all related data."""
    db.delete(user)
    db.commit()
    return Response(status_code=204)
