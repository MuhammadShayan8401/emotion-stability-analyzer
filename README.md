# Poise: on-camera practice for interviews and public speaking

(Formerly "Emotion Stability Analyzer". "Poise" is a placeholder brand: check trademark and domain before using it. Change it in `frontend/src/brand.js`.)

**Marketing site and legal pages** (landing, about, privacy, terms, login, signup) live in `frontend/src/site/` and `frontend/src/pages/AuthPage.jsx`. Privacy and Terms are *draft templates*: fill every highlighted `[[placeholder]]` in `brand.js` and `site/Legal.jsx` and have a lawyer review them before launch. See `GO_TO_MARKET.md` for how to sell it.

## Growth features
- **Analytics:** optional Plausible events (signup, practice started, session finished, waitlist, contact). Set `VITE_PLAUSIBLE_DOMAIN`; nothing is sent otherwise.
- **Support:** `/contact` (stored in the `contact_messages` table, read it from your DB), `/help` and `/status` (polls `/api/health`).
- **Trends and export:** `/app/trends` (charts, CSV export, "Save as PDF" via the browser print dialog). Reports can also be saved as PDF.
- **Custom questions:** 5 on Free, 50 on Pro/Coach (`routers/extras.py`).
- **Coach plan:** invite codes, up to 10 learners, shared question sets. A learner must switch sharing on before a coach sees session summaries (never video, audio or timelines). Until billing exists, grant plans by hand: `python scripts/set_plan.py user@example.com coach` (or `pro`). Pro and Coach get a 2-hour daily camera limit (`PAID_DAILY_CAMERA_SECONDS`).
- **Speech pace and filler words:** off by default. Uses the browser's SpeechRecognition (Chrome, Edge, Safari); only totals are sent to the server. Chrome sends audio to Google's speech service, which the Privacy Policy and consent screen disclose. Browser recognisers usually drop "um" and "uh", so treat counts as a trend. This part cannot be tested headlessly: try it in a real browser with a microphone.

SPA hosting: `frontend/vercel.json` and `frontend/public/_redirects` rewrite all paths to `index.html`.

A privacy-first emotion-awareness SaaS for **individual self-reflection**: live webcam expression
analysis, text check-ins, and a history of trends. Built from the original Emotion Stability Analyzer prototype.

```
Browser (React/Vite) ──HTTPS──▶ FastAPI ──▶ SQL (SQLite / Postgres)
   webcam → 320px JPEG, ~4 fps            ├─ YuNet face detector → 5-point alignment → 7-expression model
   ◀──── WebSocket /ws/camera ────────────┤  + EMA smoothing, per-user quota, concurrency cap
                                          └─ text emotion model (28 GoEmotions labels)
```

## Pretrained models (free, CPU, no TensorFlow)
| Role | Model | Licence of code/weights | Notes |
|---|---|---|---|
| Face detection + landmarks | [YuNet 2023mar](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) (0.2 MB) | MIT | Runs through OpenCV, gives the 5 landmarks used for alignment |
| Facial expression | [OpenCV Zoo "Progressive Teacher" MobileFaceNet](https://github.com/opencv/opencv_zoo/tree/main/models/facial_expression_recognition) (4.8 MB) | Apache-2.0 (repo) | 7 expressions, 88.3% on RAF-DB (a curated benchmark, expect lower on webcams). Weights were trained on RAF-DB, whose licence is restricted to non-commercial research: **get that checked before charging users** |
| Text emotion | [SamLowe/roberta-base-go_emotions](https://huggingface.co/SamLowe/roberta-base-go_emotions-onnx) INT8 ONNX (125 MB) | MIT | 28 GoEmotions labels, multi-label, F1 about 0.45 at a 0.5 threshold. English only |
| Behavior (sleep/stress) | none | | No sound free model exists for this; it stays out of the product |

Detailed outputs are projected onto the three UI groups: Happy = happy; Neutral = neutral + surprised; Sad ("Low") = sad + angry + fearful + disgust. Text uses the same idea over the 28 labels.

```bash
cd backend && python scripts/download_models.py     # fetches the three models above (face ones come from GitHub, text from Hugging Face)
```
Backends are chosen automatically (`FACE_BACKEND` / `TEXT_BACKEND` = `auto|zoo|goemotions|legacy`). If the pretrained files are missing, the app falls back to your own Keras models when TensorFlow is installed (`pip install -r requirements-legacy.txt`), otherwise the endpoints report the models as unavailable. The Docker image no longer includes TensorFlow.

## Making the models production-ready

What is built in (all switchable in `backend/app/config.py`):

| Lever | What it does |
|---|---|
| **Quality gate** (`app/ml/quality.py`) | Frames that are blurry, too dark/bright or turned away are skipped with a message to the user (*"Too dark. Turn on a light"*) instead of producing a confident guess. |
| **Ensemble** | If both face models are present (`FACE_BACKEND=auto`), HSEmotion (AffectNet) and the OpenCV Zoo model (RAF-DB) are averaged. Different training data gives partly independent errors. |
| **Mirror averaging** (`FACE_TTA`) | Each prediction is averaged with its horizontally flipped face. |
| **Calibration** (`models/calibration.json`) | A fitted temperature per model, ensemble weights and, only if it wins on held-out people, a small 3-class head replacing the hand-made "sum the 7 expressions" mapping. Same for text. |
| **Stream stability** | EMA smoothing, label hysteresis (`LABEL_MARGIN`), reset after the face is lost, and an `uncertain` flag when no class is clearly ahead. |
| **Text** | Long text is split into windows and averaged instead of silently truncated; clearly non-English input (Urdu script, Roman Urdu, Spanish...) gets a 422 *"English only"* instead of a confident wrong reading. |
| **Supply chain** | `app/ml/manifest.json` pins every model by sha256; downloads are atomic and verified; the Docker build fails if a model is missing, unpinned or different (`--strict`). |
| **Licence guard** | With `ENV=production` the server refuses models flagged `commercial_ok: false` (RAF-DB and AffectNet weights) until you set `ACK_MODEL_LICENCES=true`. |
| **Ops** | `/readyz` (models loaded and warmed), `/api/models` (active models, licences, and whether they were **validated**), `/api/models/metrics` (latency percentiles, share of frames skipped per reason; needs `METRICS_TOKEN` in production). Heavy inference now runs in parallel across streams (only the OpenCV detector is serialised). |

**None of this proves accuracy.** Accuracy has to be measured on people like your users, so the repo ships the harness and a gate instead of a claim.

### No emotion label showing? Run the diagnostic
`cd backend && python scripts/check_models.py --image some_photo.jpg` (in the same environment/`.env` as the server). It says whether the models are missing,
blocked by the production licence guard (`ENV=production` without `ACK_MODEL_LICENCES=true`), or a photo is being rejected, and why.
The quality gate is **soft** by default (`QUALITY_GATE=soft`): a detected face always gets a label, poor lighting/blur only adds a hint. `strict` skips bad frames; `off` disables the checks.

### Collecting the test data (`/collect.html`)
The frontend ships a standalone capture page, `frontend/public/collect.html` (served at `/collect.html`, not linked anywhere in the app). It is built so that **nothing is uploaded**:
1. A volunteer reads the consent text, ticks the box and starts the camera.
2. They pick happy / neutral / sad; after a 3-2-1 countdown the page takes 8 photos while they hold the expression (aim: 3 rounds each, varying light or head angle). Photos use the same 320 px / JPEG 0.6 pipeline as the live app, so the data matches what the model sees in production.
3. They can delete any photo, then **download a zip** (photos, `labels.csv`, `consent.txt`) and send it to you. Their ID is random, not their name. Use `/collect.html?group=cohortA` to tag a cohort (e.g. a skin-tone band or camera type you track yourself); otherwise the lighting they chose is used as the `group`.
4. Merge everything: `cd backend && python scripts/merge_collections.py contrib/*.zip --out eval/ --check`. It treats the zips as untrusted (strict file-name allow-list, size caps, consent required, images re-encoded), drops photos with no detectable face, splits **by person** into `eval/train.csv` and `eval/test.csv`, and warns if you have too few people.
5. Fit on train, gate on test (commands below). Posed expressions are cleaner than real ones, so treat the result as an optimistic upper bound and add some natural, unposed captures if you can.
Keep the zips and `eval/` private (not in git), tell volunteers how long you keep them, and delete a person's folder and consent file if they ask (quote their ID).

### Expressions always read "Composed" (Neutral)?
The pretrained face models lean towards Neutral, and mild smiles or frowns often lose to it, especially in dim light. In a test on real webcam frames the model scored a mild smile as Happy +3.4 vs Neutral +5.3. Three settings in `backend/.env` help:
```
NEUTRAL_LOGIT_OFFSET=3.5   # lowers the Neutral score; 0 = off (default)
FACE_TEMPERATURE=1.5       # lower = more decisive (default 3.0)
LABEL_MARGIN=0.08          # how far ahead a new label must be before the shown label changes (default 0.12)
```
Restart the backend after changing them. Check on your own camera with `python scripts/check_models.py --image photo.jpg`. These values were tuned on three photos of one person, so they are a starting point, not a validated setting: too high and neutral faces start reading as Warm or Tense. The proper fix is data: `fit_calibration.py` stores a fitted value in `calibration.json` (`face.neutral_offset`) which overrides the setting.

### Release checklist
1. **Collect labelled data** (consent, privacy policy, delete after use): webcam captures labelled happy / neutral / sad. Name files `<person>__<n>.jpg` (or use a CSV `path,label,person,group`) so evaluation splits by *person*. Aim for 30+ people, 300+ images, and cover your users' range of skin tones, ages, lighting and cameras; put a label for it in the CSV `group` column so the gap between groups is measured. Keep a **separate test set** that is never used for fitting.
2. **Baseline:** `pip install -r requirements-train.txt && python scripts/evaluate_models.py --faces-csv eval/labels.csv --raw` shows per-model and ensemble macro-F1 (with a person-level 95% interval), per-class recall, calibration error (ECE), skipped-frame rate and per-group gap.
3. **Fit:** `python scripts/fit_calibration.py --faces-csv eval/train.csv --text-tsv eval/text_train.tsv` (text data: `python scripts/prepare_goemotions.py`). Every number it prints is out-of-fold. It refuses to write with too little data and only keeps the head if it clearly helps. Commit the resulting `models/calibration.json` (numbers only, no images or text).
4. **Gate on the held-out test set** (also usable in CI):
   `python scripts/evaluate_models.py --faces-csv eval/test.csv --text-tsv eval/text_test.tsv --min-people 30 --min-macro-f1 0.60 --min-class-recall 0.40 --max-ece 0.12 --max-skip 0.30 --max-group-gap 0.15` exits 1 if any bar is missed. The bars above are starting points, set yours from what the product promises.
5. **Pin the models:** `python scripts/download_models.py --lock`, review `models/models.lock.json`, copy the sha256 values into `app/ml/manifest.json`. (`yunet` and the OpenCV Zoo face model are already pinned.)
6. **Clear the licences** (see Honest limitations #6) and only then set `ACK_MODEL_LICENCES=true`.
7. Deploy, watch `/readyz` and `/api/models/metrics`; if `usable_rate` is low in the field, your lighting/camera assumptions are wrong, so tune the `MIN_*` thresholds with the evaluation script.

`/api/models` returns `"validated": false` until `calibration.json` carries held-out metrics, and the server logs a warning at start-up. Treat that as a launch blocker, not a detail.

### Face backends
`FACE_BACKEND=auto` uses the **ensemble** (YuNet + HSEmotion EfficientNet-B0 on AffectNet + OpenCV Zoo MobileFaceNet on RAF-DB) when both weight files exist, otherwise whichever one is present, otherwise the legacy CNN. Force one with `FACE_BACKEND=hse|zoo|ensemble|legacy`. Both pretrained models are trained on research-licensed datasets: see limitation #6 before charging users.

### Text model without HuggingFace access
`TEXT_BACKEND=auto` tries GoEmotions (needs `python scripts/download_models.py`, which fetches from HuggingFace), then **VADER** (`pip install vaderSentiment`, bundled lexicon, MIT, English). VADER measures positive/negative *sentiment*, not discrete emotions, so the "Answer tone" card shows no emotion chips with it. It is a working fallback, not a replacement for GoEmotions.

## What changed from the prototype
| Prototype | Now |
|---|---|
| Flask, no auth, `debug=True`, open CORS | FastAPI, JWT + argon2, rate-limited auth, restricted CORS, no debug |
| Upload a photo | Live camera over WebSocket with face box, smoothing, quota |
| MTCNN at inference, Haar in training (mismatch) | Pretrained YuNet + aligned 7-expression model (your Haar/CNN kept as fallback) |
| `pickle.load` of tokenizer at startup | Tokenizer converted to JSON, no pickle loaded by the server |
| No data model | Users, sessions, aggregated samples, consent, export and delete |
| Behavior Random Forest | **Removed from the product** (see below); kept in `legacy/` |

## Privacy by design
- Video/frames are decoded in memory and discarded. Only a few averaged emotion scores per ~2 s are stored.
- Typed text is not stored, only the model output.
- Explicit consent gate (server-enforced on camera and text endpoints), withdraw anytime.
- `GET /api/account/export` and `DELETE /api/account` for access and erasure.

## Run locally
```bash
# backend
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
python scripts/download_models.py
uvicorn app.main:app --reload          # http://localhost:8000/docs
python -m pytest -q                     # ~55 tests incl. a real face through the WebSocket (HSE/legacy tests skip if those models are absent)

# frontend
cd frontend && cp .env.example .env && npm install && npm run dev   # http://localhost:5173
```
Or `docker compose up --build` for API + Postgres. (Webcams need HTTPS or `localhost`.)

## Zero-cost deployment (as far as I know; check each provider's current free limits)
| Part | Free option | Notes |
|---|---|---|
| Frontend | Vercel, Netlify or Cloudflare Pages | Set `VITE_API_URL` to the API's https URL |
| API (needs ~1–2 GB RAM for TensorFlow) | **Hugging Face Spaces (Docker, CPU)** | Uses `backend/Dockerfile` (port 7860). Sleeps when idle. Oracle Cloud Always Free ARM VM is the alternative if you want it always on. Render/Fly free tiers are usually too small for TensorFlow |
| Database | Neon or Supabase free Postgres | Set `DATABASE_URL`; Spaces disk is ephemeral so do not use SQLite there |
| Domain/TLS | Provided by the hosts above | |

Set secrets on the host: `ENV=production`, `SECRET_KEY` (32+ random bytes), `DATABASE_URL`, `CORS_ORIGINS=https://your-frontend`.
The app refuses to start in production with the default secret. A free CPU handles only a few simultaneous streams,
so `MAX_CONCURRENT_STREAMS` (default 4) and the daily per-user quota (`FREE_DAILY_CAMERA_SECONDS`, default 15 min) protect it.

## WebSocket protocol (`/ws/camera`)
1. Client sends text `{"type":"auth","token":"<jwt>"}` (token is not put in the URL).
2. Server replies `{"type":"ready","model":"face=... text=... cal=validated|unvalidated",...}` or `{"type":"error","code":...}` / `{"type":"quota"}`.
3. Client sends binary JPEG frames, one at a time, waiting for each reply. Replies:
   `{"type":"result","face":true,"box":[x,y,w,h],"label":"Happy","uncertain":false,"probs":{...}}`, `{"type":"skipped"}`, or
   `{"type":"result","face":false,"reason":"no_face|too_small|turned_away|low_light|overexposed|blurry"}` (frame rejected by the quality gate).

## Honest limitations (read before launching)
1. **Model quality is the weakest part, even with the pretrained models and calibration.** Facial-expression models are inaccurate on real webcam images, vary by
   skin tone, lighting, age and culture, and expressions do not equal feelings. Three coarse classes only. The ensemble, mirror averaging, quality gate and
   calibration reduce errors but have **not been measured on real users in this repo**: no labelled webcam data ships with it. Run the release checklist, look at
   the per-group gap, and keep the "estimate, not diagnosis" wording. If the numbers are not good enough, the remaining route is training on more (licensed) data.
2. **Text model is English-only.** GoEmotions comes from Reddit comments. Non-English input is now refused with a clear message rather than misread, but Urdu, Roman Urdu or code-mixed text is simply not supported; that needs a multilingual model and your own labelled data. The old airline-tweet model remains only as a fallback.
3. **Behavior model removed.** `legacy/save_rf_model.py` derives the label from `stress_level` and also uses it as an input
   (label leakage), so its accuracy is meaningless. Rebuild with an independent target before shipping it.
4. **Haar detector** works best on frontal, well-lit faces. Swap in MediaPipe/YuNet later; keep training and serving preprocessing identical.
5. **Models not verified in this repo's last build.** The HSEmotion face model and the GoEmotions text model could not be downloaded where the latest model work was done (network allow-list), so their code paths are covered by the existing wiring tests but were not exercised on the real weights. Run `pytest` and `evaluate_models.py` once with them downloaded.
6. **Not yet built:** billing (Stripe; the `plan` field and quota are ready), email verification and password reset,
   Alembic migrations (tables are created at startup), Redis-backed rate limiting for multi-instance, httpOnly-cookie auth,
   monitoring. Tokens live in localStorage today.
7. **Legal and licences.** The face weights are trained on RAF-DB (OpenCV Zoo model) and AffectNet (HSEmotion): both datasets are research-licensed, so using the weights commercially needs the dataset owners' permission or replacing the models. The production guard enforces that you have thought about it. Emotion recognition is regulated (e.g. EU AI Act bans it in workplaces and schools; biometric/health-adjacent
   data rules such as GDPR and Illinois BIPA may apply). Keep the product to personal, opt-in use, add a privacy policy and
   terms, and get legal review before charging users or launching in the EU/US.
8. Not a medical device. Add crisis resources for your region in the UI before public launch.
