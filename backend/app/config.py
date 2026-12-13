from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_SECRET = "dev-only-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "development"  # set ENV=production when deployed
    secret_key: str = _DEFAULT_SECRET
    database_url: str = f"sqlite:///{BASE_DIR / 'data' / 'app.db'}"
    access_token_minutes: int = 60 * 24 * 7
    cors_origins: str = "http://localhost:5173"  # comma separated

    # Model files
    models_dir: Path = BASE_DIR / "models"
    # Backends: "auto" picks the pretrained models if their files are present, else the legacy models
    face_backend: str = "auto"  # auto | ensemble | hse | zoo | legacy | skip  (auto: ensemble if both pretrained models exist)
    text_backend: str = "auto"  # auto | goemotions | vader | legacy | skip | none
    face_temperature: float = 3.0  # fallback softmax temperature; scripts/fit_calibration.py stores fitted values in calibration.json
    neutral_logit_offset: float = 0.0  # subtracted from the "neutral" score before softmax. >0 makes the model readier to report Happy/Sad when it sees a mild expression (0 = off). Fit it with real data, see README
    face_tta: bool = True  # average the prediction with its horizontal mirror (small, consistent accuracy gain, ~2x face-model cost)
    calibration_file: str = "calibration.json"  # inside models_dir; produced by scripts/fit_calibration.py
    ack_model_licences: bool = False  # production guard: set true only after you cleared the licences of models flagged commercial_ok=false
    metrics_token: str = ""  # protects /api/models/metrics in production
    warmup_models: bool = False  # set true in production: load + warm models at start-up; /readyz reports progress
    min_face_px: int = 40  # smallest usable face width at detection scale
    # Frame quality gate (see app/ml/quality.py). Frames failing it are skipped with a reason shown to the user.
    quality_gate: str = "soft"  # soft: always show a label, attach a warning (only near-black frames are skipped) | strict: skip bad frames | off
    max_yaw: float = 0.6  # nose offset / eye distance; ~0 frontal
    min_brightness: float = 40.0  # mean gray of the face crop, 0-255
    max_brightness: float = 235.0
    min_contrast: float = 10.0  # std of gray values; very low = flat/dark image
    min_sharpness: float = 0.02  # Laplacian variance / contrast^2 on the 96 px crop (~0.15 sharp, ~0.05 soft webcam, <0.02 very blurry)
    min_confidence: float = 0.45  # top 3-class probability below this is flagged "uncertain" in results
    label_margin: float = 0.12  # a new label must beat the shown one by this much (stops flicker)
    text_max_tokens: int = 128  # model window; longer text is split into chunks and averaged
    text_max_chunks: int = 6
    emotion_labels: str = "Happy,Neutral,Sad"  # UI groups; legacy CNN class order (alphabetical dirs in training)
    text_labels: str = "Sad,Neutral,Happy"  # neg, neu, pos as trained

    # Camera / quota limits (protects a free-tier CPU)
    free_daily_camera_seconds: int = 900
    paid_daily_camera_seconds: int = 7200  # pro and coach plans
    max_frame_bytes: int = 150_000
    max_fps: float = 6.0
    max_concurrent_streams: int = 4
    sample_interval_seconds: float = 2.0
    smoothing_alpha: float = 0.4
    face_lost_reset_seconds: float = 3.0  # no face for this long -> restart smoothing

    # Auth abuse protection
    auth_attempts_per_minute: int = 10

    @model_validator(mode="after")
    def _check_secret(self):
        if self.env == "production" and self.secret_key == _DEFAULT_SECRET:
            raise ValueError("SECRET_KEY must be set in production")
        return self

    def daily_limit(self, plan: str) -> int:
        return self.paid_daily_camera_seconds if plan in ("pro", "coach") else self.free_daily_camera_seconds

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def db_url(self) -> str:
        url = self.database_url
        # Neon/Supabase/Heroku style URLs
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
