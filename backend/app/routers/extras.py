"""Health/status, contact form, custom prompts and speech stats."""
import time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..ml.engine import engine as ml_engine
from ..models import CamSession, ContactMessage, CustomPrompt, User
from ..schemas import ContactIn, PromptIn, SpeechIn
from ..security import limiter
from ..speech import clean_fillers, speech_summary

router = APIRouter(prefix="/api", tags=["extras"])
STARTED = time.time()
LIMITS = {"free": 5, "pro": 50, "coach": 50}


@router.get("/health")
def health(db: Session = Depends(get_db)):
    """Public status for the status page. Reveals no user data."""
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    m = ml_engine.describe()
    models_ok = m["face"]["backend"] != "none" and m["text"]["backend"] != "none"
    return {
        "status": "ok" if db_ok and models_ok else "degraded",
        "components": {"database": db_ok, "face_model": m["face"]["backend"] != "none", "text_model": m["text"]["backend"] != "none"},
        "uptime_seconds": int(time.time() - STARTED),
    }


@router.post("/contact", status_code=201)
def contact(body: ContactIn, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "unknown"
    if not limiter.allow(f"contact:{ip}", 3, window=600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many messages, try again later")
    db.add(ContactMessage(email=body.email.lower(), name=body.name, message=body.message))
    db.commit()
    return {"ok": True}


@router.get("/prompts")
def list_prompts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(CustomPrompt).where(CustomPrompt.user_id == user.id).order_by(CustomPrompt.id)).all()
    return {"prompts": [{"id": r.id, "text": r.text} for r in rows], "limit": LIMITS.get(user.plan, 5)}


@router.post("/prompts", status_code=201)
def add_prompt(body: PromptIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.scalar(select(func.count()).select_from(CustomPrompt).where(CustomPrompt.user_id == user.id))
    if n >= LIMITS.get(user.plan, 5):
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Your plan allows {LIMITS.get(user.plan, 5)} custom questions")
    p = CustomPrompt(user_id=user.id, text=body.text.strip())
    db.add(p)
    db.commit()
    return {"id": p.id, "text": p.text}


@router.delete("/prompts/{prompt_id}", status_code=204)
def delete_prompt(prompt_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.get(CustomPrompt, prompt_id)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Not found")
    db.delete(p)
    db.commit()


@router.post("/sessions/{session_id}/speech")
def save_speech(session_id: int, body: SpeechIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.get(CamSession, session_id)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Session not found")
    s.words, s.speech_seconds, s.fillers = body.words, min(body.speech_seconds, max(s.seconds, body.speech_seconds)), clean_fillers(body.fillers)
    db.commit()
    return speech_summary(s.words, s.speech_seconds, s.fillers) or {}
