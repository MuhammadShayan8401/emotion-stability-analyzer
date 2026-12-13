import hmac
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import Base, engine as db_engine, ensure_columns
from .ml import metrics
from .ml.engine import engine as ml_engine
from .routers import account, auth, coach, extras, realtime, sessions, text, waitlist

logging.basicConfig(level=logging.INFO)
settings = get_settings()
_warm_state = {"done": False, "error": None}


def _warm():
    try:
        ml_engine.warmup()
    except Exception as e:  # missing models etc.: app stays up, /readyz says why
        logging.getLogger("poise.ml").error("model warm-up failed: %s", e)
        _warm_state["error"] = str(e)
    finally:
        _warm_state["done"] = True


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(db_engine)
    ensure_columns()
    if settings.warmup_models:
        # Load + run every model once in the background so the first user is not slow; /readyz reports when done.
        threading.Thread(target=_warm, daemon=True, name="model-warmup").start()
    yield


app = FastAPI(title="Emotion Stability Analyzer", version="1.0.0", lifespan=lifespan,
              docs_url=None if settings.env == "production" else "/docs", redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/readyz")
def readyz():
    """Ready = models loaded and warmed. Point your load balancer / uptime check here (use /healthz for liveness)."""
    from fastapi.responses import JSONResponse

    if not settings.warmup_models:
        return {"status": "ok", "model": "warm-up disabled (models load on first request)"}
    if not _warm_state["done"]:
        return JSONResponse({"status": "warming_up"}, status_code=503)
    if _warm_state["error"]:
        return JSONResponse({"status": "models_unavailable", "detail": _warm_state["error"]}, status_code=503)
    return {"status": "ok", "model": ml_engine.version_tag}


@app.get("/api/models/metrics")
def model_metrics(request: Request):
    """Per-process model health: frame latency percentiles, share of frames skipped per reason. For your dashboards.
    In production it needs the X-Metrics-Token header matching METRICS_TOKEN (404 if no token is configured)."""
    if settings.env == "production":
        if not settings.metrics_token or not hmac.compare_digest(request.headers.get("x-metrics-token", ""), settings.metrics_token):
            raise HTTPException(404)
    return metrics.snapshot()


@app.get("/api/models")
def models():
    """Which pretrained/legacy models are active (shown in the UI for transparency)."""
    return ml_engine.describe()


for r in (auth.router, account.router, text.router, sessions.router, realtime.router, waitlist.router, extras.router, coach.router):
    app.include_router(r)
