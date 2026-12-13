"""Live camera analysis over WebSocket.

Protocol
  client -> {"type":"auth","token":"<jwt>"}           (text, first message, within 10 s)
  server -> {"type":"ready","remaining_seconds":N,"max_fps":F}  or {"type":"error","code":...}
  client -> <binary JPEG frame>                       (send the next frame after each reply)
  server -> {"type":"result","face":bool,"box":[x,y,w,h],"label":..,"probs":{..}}
            {"type":"skipped"}   frame arrived faster than max_fps
            {"type":"quota"}     daily camera time used up; socket then closes

Frames are processed in memory and discarded. Only aggregated emotion samples
(a few numbers every couple of seconds) are written to the database.
"""
import asyncio
import json
import logging
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import update

from ..config import get_settings
from ..db import SessionLocal
from ..ml.engine import FACE7, EmaSmoother, StableLabel, engine
from ..ml import metrics
from ..models import CamSession, EmotionSample, User, utcnow
from ..security import decode_token
from .sessions import used_seconds_today

router = APIRouter()
_active = 0


def _open_session(user_id: int, label: str | None) -> tuple[int, float, bool, int]:
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if not user:
            return 0, 0.0, False, 0
        if not user.consent_at:
            return 0, 0.0, False, 0
        used = used_seconds_today(db, user_id)
        s = CamSession(user_id=user_id, label=label)
        db.add(s)
        db.commit()
        return s.id, used, True, get_settings().daily_limit(user.plan)


def _flush(session_id: int, rows: list[tuple], seconds: float, frames: int, face_frames: int, final: bool):
    with SessionLocal() as db:
        db.add_all([EmotionSample(session_id=session_id, t=t, happy=h, neutral=n, sad=s) for t, h, n, s in rows])
        values = {"seconds": seconds, "frames": frames, "face_frames": face_frames}
        if final:
            values["ended_at"] = utcnow()
        db.execute(update(CamSession).where(CamSession.id == session_id).values(**values))
        db.commit()


async def _send(ws: WebSocket, payload: dict):
    await ws.send_text(json.dumps(payload))


@router.websocket("/ws/camera")
async def camera(ws: WebSocket):
    global _active
    s = get_settings()
    await ws.accept()

    # 1. authenticate
    try:
        msg = json.loads(await asyncio.wait_for(ws.receive_text(), timeout=10))
        user_id = decode_token(msg.get("token", "")) if msg.get("type") == "auth" else None
        label = str(msg.get("label") or "").strip()[:120] or None
    except (asyncio.TimeoutError, json.JSONDecodeError, WebSocketDisconnect, RuntimeError):
        user_id, label = None, None
    if not user_id:
        await _send(ws, {"type": "error", "code": "unauthorized"})
        return await ws.close(code=4401)

    # 2. admission: consent, quota, capacity
    if _active >= s.max_concurrent_streams:
        await _send(ws, {"type": "error", "code": "busy"})
        return await ws.close(code=4503)
    session_id, used_before, ok, limit = await asyncio.to_thread(_open_session, user_id, label)
    if not ok:
        await _send(ws, {"type": "error", "code": "consent_required"})
        return await ws.close(code=4403)
    if used_before >= limit:
        await _send(ws, {"type": "quota"})
        return await ws.close(code=4429)

    _active += 1
    started = time.monotonic()
    last_frame_at = 0.0
    last_sample_t = 0.0
    frames = 0
    face_frames = 0
    pending: list[tuple] = []
    acc: list = []
    smoother = EmaSmoother(s.smoothing_alpha)
    detail_smoother = EmaSmoother(s.smoothing_alpha)
    stable = StableLabel(s.label_margin)
    last_face_at = 0.0
    labels = None
    try:
        try:
            await asyncio.to_thread(engine.load)
        except RuntimeError as e:  # EmotionUnavailable is a RuntimeError: missing/corrupt models, licence guard
            logging.getLogger("poise.ml").error("camera: models unavailable: %s", e)
            await _send(ws, {"type": "error", "code": getattr(e, "code", "models_unavailable") if getattr(e, "code", "") == "models_blocked" else "models_unavailable"})
            return
        labels = engine.labels
        await _send(ws, {"type": "ready", "session_id": session_id, "remaining_seconds": int(limit - used_before), "max_fps": s.max_fps, "model": engine.version_tag})
        while True:
            try:
                data = await asyncio.wait_for(ws.receive_bytes(), timeout=30)
            except asyncio.TimeoutError:
                break
            now = time.monotonic()
            elapsed = now - started
            if used_before + elapsed >= limit:
                await _send(ws, {"type": "quota"})
                break
            if len(data) > s.max_frame_bytes:
                await _send(ws, {"type": "error", "code": "frame_too_large"})
                continue
            if now - last_frame_at < 1.0 / s.max_fps:
                await _send(ws, {"type": "skipped"})
                continue
            last_frame_at = now

            t0 = time.perf_counter()
            img = await asyncio.to_thread(engine.decode, data)
            res, reason = await asyncio.to_thread(engine.analyze_frame, img) if img is not None else (None, "no_face")
            metrics.observe_frame(time.perf_counter() - t0, res is not None, res.warning if res is not None else reason)
            frames += 1
            if res is None:
                await _send(ws, {"type": "result", "face": False, "reason": reason})
            else:
                face_frames += 1
                if now - last_face_at > s.face_lost_reset_seconds:  # person left and came back: do not blend with the old expression
                    smoother.reset()
                    detail_smoother.reset()
                    stable.reset()
                last_face_at = now
                sm = smoother.update(res.probs)
                top = stable.update(sm)
                acc.append(sm)
                payload = {
                    "type": "result",
                    "face": True,
                    "box": [round(v, 4) for v in res.box],
                    "label": labels[top],
                    "uncertain": bool(float(sm.max()) < s.min_confidence or res.warning),  # no class clearly ahead: show as "unclear", do not over-read it
                    "probs": {l: round(float(p), 4) for l, p in zip(labels, sm)},
                    "remaining_seconds": int(limit - used_before - elapsed),
                }
                if res.warning:
                    payload["warning"] = res.warning  # shown as a small hint under the label; the label is still given
                if res.detail is not None:
                    dm = detail_smoother.update(res.detail)
                    payload["detail"] = {n: round(float(p), 4) for n, p in zip(FACE7, dm)}
                    payload["detail_label"] = FACE7[int(dm.argmax())]
                await _send(ws, payload)
            if acc and elapsed - last_sample_t >= s.sample_interval_seconds:
                m = sum(acc) / len(acc)
                pending.append((round(elapsed, 1), float(m[0]), float(m[1]), float(m[2])))
                acc.clear()
                last_sample_t = elapsed
                await asyncio.to_thread(_flush, session_id, pending, elapsed, frames, face_frames, False)
                pending = []
    except WebSocketDisconnect:
        pass
    finally:
        _active -= 1
        elapsed = time.monotonic() - started
        try:
            # synchronous on purpose: a tiny write that must not be skipped if the task is cancelled on disconnect
            _flush(session_id, pending, elapsed, frames, face_frames, True)
        except Exception:  # never let bookkeeping errors surface to the client
            pass
        try:
            await ws.close()
        except Exception:
            pass
