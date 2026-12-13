"""Coach plan: invite learners, share prompt sets. Learners control whether their session summaries are visible."""
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import CamSession, CoachLink, EmotionSample, PromptSet, User, utcnow
from ..schemas import JoinIn, PromptSetIn, ShareIn
from .sessions import summarize

router = APIRouter(prefix="/api/coach", tags=["coach"])
MAX_LEARNERS = 10


def coach_only(user: User = Depends(get_current_user)) -> User:
    if user.plan != "coach":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This needs the Coach plan")
    return user


@router.post("/invites", status_code=201)
def create_invite(coach: User = Depends(coach_only), db: Session = Depends(get_db)):
    n = db.scalar(select(func.count()).select_from(CoachLink).where(CoachLink.coach_id == coach.id))
    if n >= MAX_LEARNERS:
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"The Coach plan allows up to {MAX_LEARNERS} learners")
    link = CoachLink(coach_id=coach.id, code=secrets.token_urlsafe(8))
    db.add(link)
    db.commit()
    return {"id": link.id, "code": link.code}


@router.get("/learners")
def learners(coach: User = Depends(coach_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(CoachLink).where(CoachLink.coach_id == coach.id).order_by(CoachLink.id)).all()
    out = []
    for l in rows:
        u = db.get(User, l.learner_id) if l.learner_id else None
        out.append({"id": l.id, "code": None if u else l.code, "email": u.email if u else None, "shared": bool(u and l.share_sessions), "joined": bool(u)})
    return {"learners": out, "limit": MAX_LEARNERS}


@router.get("/learners/{link_id}/sessions")
def learner_sessions(link_id: int, coach: User = Depends(coach_only), db: Session = Depends(get_db)):
    link = db.get(CoachLink, link_id)
    if not link or link.coach_id != coach.id or not link.learner_id:
        raise HTTPException(404, "Not found")
    if not link.share_sessions:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This learner has not shared their sessions")
    rows = db.scalars(select(CamSession).where(CamSession.user_id == link.learner_id).order_by(CamSession.started_at.desc()).limit(30)).all()
    out = []
    for s in rows:  # summaries only: no per-second timeline
        samples = db.scalars(select(EmotionSample).where(EmotionSample.session_id == s.id)).all()
        d = summarize(samples, s)
        out.append({"id": s.id, "label": s.label, "started_at": s.started_at, "seconds": round(s.seconds), "dominant": d["dominant"], "mean": d["mean"], "presence": d["presence"], "arc": d["arc"]})
    return out


@router.delete("/links/{link_id}", status_code=204)
def remove_link(link_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    link = db.get(CoachLink, link_id)
    if not link or user.id not in (link.coach_id, link.learner_id):
        raise HTTPException(404, "Not found")
    db.delete(link)
    db.commit()


@router.post("/join")
def join(body: JoinIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    link = db.scalar(select(CoachLink).where(CoachLink.code == body.code.strip()))
    if not link or link.learner_id:
        raise HTTPException(404, "That invite code is not valid or was already used")
    if link.coach_id == user.id:
        raise HTTPException(400, "You cannot join your own invite")
    if db.scalar(select(CoachLink).where(CoachLink.coach_id == link.coach_id, CoachLink.learner_id == user.id)):
        raise HTTPException(409, "You are already linked to this coach")
    link.learner_id, link.accepted_at, link.share_sessions = user.id, utcnow(), False  # sharing is off until the learner turns it on
    db.commit()
    return {"ok": True}


@router.get("/mine")
def mine(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    links = db.scalars(select(CoachLink).where(CoachLink.learner_id == user.id)).all()
    out, sets = [], []
    for l in links:
        c = db.get(User, l.coach_id)
        out.append({"id": l.id, "coach_email": c.email, "share": l.share_sessions})
        for ps in db.scalars(select(PromptSet).where(PromptSet.coach_id == l.coach_id)).all():
            sets.append({"id": ps.id, "name": ps.name, "prompts": ps.prompts, "coach_email": c.email})
    return {"coaches": out, "prompt_sets": sets}


@router.post("/links/{link_id}/share")
def set_share(link_id: int, body: ShareIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    link = db.get(CoachLink, link_id)
    if not link or link.learner_id != user.id:
        raise HTTPException(404, "Not found")
    link.share_sessions = body.share
    db.commit()
    return {"share": link.share_sessions}


@router.get("/prompt-sets")
def my_sets(coach: User = Depends(coach_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(PromptSet).where(PromptSet.coach_id == coach.id).order_by(PromptSet.id)).all()
    return [{"id": r.id, "name": r.name, "prompts": r.prompts} for r in rows]


@router.post("/prompt-sets", status_code=201)
def add_set(body: PromptSetIn, coach: User = Depends(coach_only), db: Session = Depends(get_db)):
    prompts = [p.strip()[:200] for p in body.prompts if p.strip()]
    if not prompts:
        raise HTTPException(422, "Add at least one question")
    ps = PromptSet(coach_id=coach.id, name=body.name.strip(), prompts=prompts)
    db.add(ps)
    db.commit()
    return {"id": ps.id}


@router.delete("/prompt-sets/{set_id}", status_code=204)
def del_set(set_id: int, coach: User = Depends(coach_only), db: Session = Depends(get_db)):
    ps = db.get(PromptSet, set_id)
    if not ps or ps.coach_id != coach.id:
        raise HTTPException(404, "Not found")
    db.delete(ps)
    db.commit()
