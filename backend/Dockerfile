FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 TF_CPP_MIN_LOG_LEVEL=3 PORT=7860 WARMUP_MODELS=true
RUN useradd -m -u 1000 app
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=app:app app ./app
COPY --chown=app:app scripts ./scripts
COPY --chown=app:app models ./models
# Pretrained models (~130 MB, needs internet during build), verified against app/ml/manifest.json.
# MODEL_STRICT=1 (default): the build FAILS if any model is missing, unpinned or has a different sha256, so a broken or
# tampered model can never ship. First time: build once with --build-arg MODEL_STRICT=0, run
# `python scripts/download_models.py --lock`, review models/models.lock.json and pin the hashes in app/ml/manifest.json.
ARG MODEL_STRICT=1
RUN if [ "$MODEL_STRICT" = "1" ]; then python scripts/download_models.py --strict; else python scripts/download_models.py; fi
RUN mkdir -p /app/data && chown -R app:app /app/data /app/models
USER app

EXPOSE 7860
# /readyz = models loaded and warmed (503 while warming up or if models are unavailable); /healthz = process is alive
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"7860\")}/readyz')"
# One worker: models are loaded once in memory and inference is CPU bound
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
