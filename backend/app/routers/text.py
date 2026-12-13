import asyncio

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_consent
from ..ml.engine import TextUnsupported, engine
from ..models import TextCheckin, User
from ..schemas import TextIn, TextOut

router = APIRouter(prefix="/api/text", tags=["text"])

NOTE = "Estimates the tone of your wording, in English. Not a diagnosis or clinical tool."
UNSUPPORTED = {
    "non_latin_script": "This looks like it is not written in English. The tone check currently supports English only.",
    "not_english": "This looks like Roman Urdu or another language. The tone check currently supports English only, so rewrite it in English to get a reading.",
}


@router.post("/analyze", response_model=TextOut)
async def analyze(body: TextIn, user: User = Depends(require_consent), db: Session = Depends(get_db)):
    try:
        await asyncio.to_thread(engine.load)
    except RuntimeError as e:
        if getattr(e, "code", "") == "models_blocked":
            raise HTTPException(503, "The analysis models are switched off on this server by the licence check (site owner: see server log).")
        raise HTTPException(503, "Text model not available")
    try:
        res = await asyncio.to_thread(engine.analyze_text, body.text)
    except TextUnsupported as e:  # honest refusal beats a confident wrong reading
        raise HTTPException(422, UNSUPPORTED.get(e.code, "Unsupported language"))
    named = {k: round(float(v), 4) for k, v in res.probs.items()}
    label = max(named, key=named.get)
    db.add(TextCheckin(user_id=user.id, label=label, probs=named))  # the text itself is never stored
    db.commit()
    return TextOut(label=label, probabilities=named, top_emotions=res.top, note=NOTE)
