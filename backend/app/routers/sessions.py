from datetime import datetime, timedelta, timezone

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..models import CamSession, EmotionSample, TextCheckin, User
from ..schemas import UsageOut
from ..speech import speech_summary

router = APIRouter(prefix="/api", tags=["history"])


def used_seconds_today(db: Session, user_id: int) -> float:
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return db.scalar(
        select(func.coalesce(func.sum(CamSession.seconds), 0.0)).where(
            CamSession.user_id == user_id, CamSession.started_at >= start
        )
    )


def _moments(samples: list[EmotionSample], thresh: float = 0.45, min_len: int = 2) -> list[dict]:
    """Stretches where the 'Tense' (sad/angry/fearful/disgust) share stayed high for at least min_len samples."""
    out, run = [], []
    for x in samples + [None]:
        if x is not None and x.sad > thresh:
            run.append(x)
            continue
        if len(run) >= min_len:
            out.append({"start": round(run[0].t), "end": round(run[-1].t), "level": round(sum(r.sad for r in run) / len(run), 2)})
        run = []
    return sorted(out, key=lambda m: m["end"] - m["start"], reverse=True)[:5]


def summarize(samples: list[EmotionSample], cam: CamSession | None = None) -> dict:
    presence = None
    if cam is not None and cam.frames and cam.face_frames is not None:
        presence = round(min(1.0, cam.face_frames / cam.frames), 3)
    if not samples:
        return {"mean": {"Happy": 0, "Neutral": 0, "Sad": 0}, "valence_mean": 0, "variability": 0, "dominant": None,
                "presence": presence, "arc": None, "moments": []}
    a = np.array([[s.happy, s.neutral, s.sad] for s in samples])
    mean = a.mean(axis=0)
    valence = a[:, 0] - a[:, 2]  # P(warm) - P(tense), range -1..1
    names = ["Happy", "Neutral", "Sad"]
    arc = None
    if len(samples) >= 6:  # how the finish compared with the start
        third = len(samples) // 3
        arc = round(float(valence[-third:].mean() - valence[:third].mean()), 3)
    return {
        "mean": {n: round(float(m), 3) for n, m in zip(names, mean)},
        "valence_mean": round(float(valence.mean()), 3),
        "variability": round(float(valence.std()), 3),  # how much expression moved during the session
        "dominant": names[int(mean.argmax())],
        "presence": presence,  # share of frames with a face in view
        "arc": arc,
        "moments": _moments(samples),
    }


@router.get("/usage", response_model=UsageOut)
def usage(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return UsageOut(
        plan=user.plan,
        used_seconds=int(used_seconds_today(db, user.id)),
        limit_seconds=get_settings().daily_limit(user.plan),
    )


@router.get("/sessions")
def list_sessions(limit: int = 30, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    limit = max(1, min(limit, 100))
    rows = db.scalars(
        select(CamSession).where(CamSession.user_id == user.id).order_by(CamSession.started_at.desc()).limit(limit)
    ).all()
    out = []
    for s in rows:
        samples = db.scalars(select(EmotionSample).where(EmotionSample.session_id == s.id)).all()
        out.append({"id": s.id, "label": s.label, "started_at": s.started_at, "seconds": round(s.seconds), "speech": speech_summary(s.words, s.speech_seconds, s.fillers), **summarize(samples, s)})
    return out


@router.get("/sessions/{session_id}")
def get_session(session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.get(CamSession, session_id)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Session not found")
    samples = db.scalars(
        select(EmotionSample).where(EmotionSample.session_id == s.id).order_by(EmotionSample.t)
    ).all()
    return {
        "id": s.id,
        "label": s.label,
        "started_at": s.started_at,
        "seconds": round(s.seconds),
        "speech": speech_summary(s.words, s.speech_seconds, s.fillers),
        "timeline": [{"t": x.t, "Happy": x.happy, "Neutral": x.neutral, "Sad": x.sad} for x in samples],
        **summarize(samples, s),
    }


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.get(CamSession, session_id)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Session not found")
    db.delete(s)
    db.commit()


@router.get("/checkins")
def list_checkins(limit: int = 50, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(TextCheckin).where(TextCheckin.user_id == user.id).order_by(TextCheckin.created_at.desc()).limit(min(limit, 200))
    ).all()
    return [{"id": c.id, "created_at": c.created_at, "label": c.label, "probabilities": c.probs} for c in rows]
