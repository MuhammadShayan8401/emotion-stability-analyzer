from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class RegisterIn(Credentials):
    accepted_terms: Literal[True]  # must be explicitly true: 18+ and Terms/Privacy accepted


class WaitlistIn(BaseModel):
    email: EmailStr
    plan: Literal["pro", "coach"]


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MeOut(BaseModel):
    id: int
    email: str
    plan: str
    consented: bool
    created_at: datetime


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class TextOut(BaseModel):
    label: str
    probabilities: dict[str, float]
    top_emotions: list[dict] | None = None
    note: str


class UsageOut(BaseModel):
    plan: str
    used_seconds: int
    limit_seconds: int


class ContactIn(BaseModel):
    email: EmailStr
    name: str | None = Field(default=None, max_length=120)
    message: str = Field(min_length=5, max_length=3000)


class PromptIn(BaseModel):
    text: str = Field(min_length=5, max_length=200)


class SpeechIn(BaseModel):
    words: int = Field(ge=0, le=20000)
    speech_seconds: float = Field(ge=0, le=7200)
    fillers: dict[str, int] = Field(default_factory=dict, max_length=20)


class JoinIn(BaseModel):
    code: str = Field(min_length=6, max_length=32)


class ShareIn(BaseModel):
    share: bool


class PromptSetIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    prompts: list[str] = Field(min_length=1, max_length=30)
