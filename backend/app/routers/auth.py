from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..models import User, utcnow
from ..schemas import Credentials, MeOut, RegisterIn, TokenOut
from ..security import create_token, hash_password, limiter, verify_password

router = APIRouter(prefix="/api", tags=["auth"])


def _throttle(request: Request, action: str):
    ip = request.client.host if request.client else "unknown"
    if not limiter.allow(f"{action}:{ip}", get_settings().auth_attempts_per_minute):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts, try again in a minute")


@router.post("/auth/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    _throttle(request, "register")
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(email=email, password_hash=hash_password(body.password), terms_accepted_at=utcnow())
    db.add(user)
    db.commit()
    return TokenOut(access_token=create_token(user.id))


@router.post("/auth/login", response_model=TokenOut)
def login(body: Credentials, request: Request, db: Session = Depends(get_db)):
    _throttle(request, "login")
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return TokenOut(access_token=create_token(user.id))


def _me(user: User) -> MeOut:
    return MeOut(id=user.id, email=user.email, plan=user.plan, consented=bool(user.consent_at), created_at=user.created_at)


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user)):
    return _me(user)


@router.post("/me/consent", response_model=MeOut)
def give_consent(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.consent_at = utcnow()
    db.add(user)
    db.commit()
    return _me(user)


@router.delete("/me/consent", response_model=MeOut)
def withdraw_consent(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.consent_at = None
    db.add(user)
    db.commit()
    return _me(user)
