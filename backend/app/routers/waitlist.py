from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from ..config import get_settings
from ..db import SessionLocal
from ..models import WaitlistEntry
from ..schemas import WaitlistIn
from ..security import limiter

router = APIRouter(prefix="/api", tags=["waitlist"])


@router.post("/waitlist", status_code=201)
def join_waitlist(body: WaitlistIn, request: Request):
    ip = request.client.host if request.client else "unknown"
    if not limiter.allow(f"waitlist:{ip}", max(3, get_settings().auth_attempts_per_minute // 2)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests, try again in a minute")
    email = body.email.lower()
    with SessionLocal() as db:
        if not db.scalar(select(WaitlistEntry).where(WaitlistEntry.email == email, WaitlistEntry.plan == body.plan)):
            db.add(WaitlistEntry(email=email, plan=body.plan))
            db.commit()
    return {"ok": True}  # same answer whether or not the email was already listed
