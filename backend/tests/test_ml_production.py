"""Production-hardening tests for the model layer: manifest/hash checks, quality gate, calibration, language guard,
licence guard, chunking, stream stability, fitting maths, and the HTTP surface. None of these measure real-world
accuracy (that needs labelled data: scripts/evaluate_models.py); they make sure the machinery around the models is correct."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.ml import calibration as calmod
from app.ml.calibration import Calibration, Head, softmax
from app.ml.engine import (CLASSES3, FACE7, FACE_GROUPS, FILES, MANIFEST, EmaSmoother, EmotionEngine, EmotionUnavailable, StableLabel,
                           TextUnsupported, _fold_hse)
from app.ml.lang import check_supported
from app.ml.quality import face_quality, quality_reason

from .test_models import GO_LABELS, fake_goemotions, make_engine  # noqa: F401  (fixture re-used)

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


# ------------------------------------------------------------------ manifest and downloads
def test_manifest_matches_engine_files_and_is_complete():
    assert {k: v["path"] for k, v in MANIFEST.items()} == FILES
    for k, m in MANIFEST.items():
        assert m["url"].startswith("https://"), k
        assert m["licence"] and isinstance(m["commercial_ok"], bool), k
        assert m["sha256"] is None or len(m["sha256"]) == 64, k


def test_pinned_hashes_match_files_on_disk():
    root = EmotionEngine().s.models_dir
    for k, m in MANIFEST.items():
        f = root / m["path"]
        if m["sha256"] and f.exists():
            assert hashlib.sha256(f.read_bytes()).hexdigest() == m["sha256"], f"{k} on disk differs from its pinned hash"


def test_non_commercial_weights_are_flagged():
    # RAF-DB / AffectNet weights are research-only: the manifest must say so, the production guard depends on it
    assert MANIFEST["fer"]["commercial_ok"] is False and MANIFEST["hse"]["commercial_ok"] is False
    assert MANIFEST["yunet"]["commercial_ok"] is True


@pytest.fixture()
def dl(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("download_models_under_test", SCRIPTS / "download_models.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    f = tmp_path / "m" / "a.onnx"
    f.parent.mkdir()
    f.write_bytes(b"hello")
    monkeypatch.setattr(mod, "MODELS", tmp_path)
    monkeypatch.setattr(mod, "MANIFEST", {"a": {"path": "m/a.onnx", "sha256": None}})
    return mod


def test_download_check_pinned_unpinned_mismatch(dl):
    good = hashlib.sha256(b"hello").hexdigest()
    dl.MANIFEST["a"]["sha256"] = good
    assert dl.check("a", strict=True)[0] is True
    dl.MANIFEST["a"]["sha256"] = "0" * 64
    ok, msg = dl.check("a", strict=False)
    assert ok is False and "MISMATCH" in msg
    dl.MANIFEST["a"]["sha256"] = None
    assert dl.check("a", strict=False)[0] is True  # tolerated in dev ...
    ok, msg = dl.check("a", strict=True)
    assert ok is False and "UNPINNED" in msg  # ... refused when the image is built with --strict


# ------------------------------------------------------------------ quality gate
class _S:  # the thresholds from config defaults
    max_yaw, min_brightness, max_brightness, min_contrast, min_sharpness = 0.6, 40.0, 235.0, 10.0, 0.02


def _measure(e, img):
    """Quality numbers for the real detected face, computed exactly like the server does."""
    img = e.downscale(img)
    h, w = img.shape[:2]
    e.det.setInputSize((w, h))
    f = max(e.det.detect(img)[1], key=lambda r: r[2] * r[3])
    x, y, fw, fh = (int(max(0, v)) for v in f[:4])
    lm = f[4:14].reshape(5, 2).astype(np.float32)
    return face_quality(cv2.cvtColor(img[y : y + fh, x : x + fw], cv2.COLOR_BGR2GRAY), lm), lm


def test_quality_gate_flags_each_problem(face_jpeg):
    e = make_engine(face_backend="zoo", text_backend="skip")
    e.load()
    img = e.decode(face_jpeg)
    q, lm = _measure(e, img)
    assert quality_reason(q, _S) is None, q
    assert quality_reason(_measure(e, cv2.GaussianBlur(img, (0, 0), 6))[0], _S) == "blurry"
    assert quality_reason(_measure(e, cv2.convertScaleAbs(img, alpha=0.25))[0], _S) == "low_light"
    assert quality_reason(_measure(e, cv2.convertScaleAbs(img, alpha=1.0, beta=120))[0], _S) == "overexposed"
    turned = lm.copy()
    turned[2, 0] += 1.2 * np.linalg.norm(lm[0] - lm[1])  # nose pushed far to one side of the eye midpoint
    assert quality_reason(face_quality(np.full((96, 96), 128, np.uint8) + np.random.default_rng(0).integers(0, 60, (96, 96), dtype=np.uint8), turned), _S) == "turned_away"


def test_strict_gate_skips_blurry_and_dark_frames_with_reason(face_jpeg):
    e = make_engine(face_backend="zoo", text_backend="vader", quality_gate="strict")
    e.load()
    img = e.decode(face_jpeg)
    assert e.analyze_frame(img)[1] is None
    assert e.analyze_frame(cv2.GaussianBlur(img, (0, 0), 6)) == (None, "blurry")
    assert e.analyze_frame(cv2.convertScaleAbs(img, alpha=0.25)) == (None, "low_light")


def test_soft_gate_default_always_gives_a_label_with_a_warning(face_jpeg):
    """Regression: a hard gate made the UI show no emotion at all on dim/soft webcams. Default must still label."""
    e = make_engine(face_backend="zoo", text_backend="vader")  # quality_gate defaults to soft
    e.load()
    img = e.decode(face_jpeg)
    for bad, warn in [(cv2.GaussianBlur(img, (0, 0), 6), "blurry"), (cv2.convertScaleAbs(img, alpha=0.25), "low_light")]:
        res, reason = e.analyze_frame(bad)
        assert res is not None and reason is None and res.warning == warn and abs(res.probs.sum() - 1) < 1e-6
    assert e.analyze_frame(img)[0].warning is None
    # only near-black frames, where output would be noise, are skipped even in soft mode
    assert e.analyze_frame(cv2.convertScaleAbs(img, alpha=0.05))[0] is None


def test_dim_soft_webcam_frames_are_not_rejected_as_blurry(face_jpeg):
    e = make_engine(face_backend="zoo", text_backend="vader", quality_gate="strict")
    e.load()
    img = e.decode(face_jpeg)
    for alpha in (1.0, 0.7, 0.5):  # dimmer room, same sharpness: must not be called blurry
        res, reason = e.analyze_frame(cv2.convertScaleAbs(img, alpha=alpha))
        assert reason in (None, "low_light"), (alpha, reason)


# ------------------------------------------------------------------ calibration
def test_calibration_roundtrip_and_validation(tmp_path):
    cal = Calibration(face_temperature={"hse": 2.5, "zoo": 4.0}, face_weights={"hse": 0.7, "zoo": 0.3},
                      face_head=Head(np.eye(3, 7), np.zeros(3)), text_head=Head(np.eye(3), np.zeros(3)),
                      metrics={"face": {"n": 10}}, created="2026-01-01")
    p = tmp_path / "c.json"
    cal.save(p)
    back = Calibration.load(p)
    assert back.validated and back.face_temperature == cal.face_temperature and np.allclose(back.face_head.W, cal.face_head.W)
    assert Calibration.load(tmp_path / "missing.json").validated is False  # no file -> defaults, flagged unvalidated
    bad = json.loads(p.read_text())
    bad["face"]["temperature"]["hse"] = 0.0
    with pytest.raises(ValueError):
        Calibration.from_json(bad)
    bad = json.loads(p.read_text())
    bad["face"]["head"]["W"] = [[1, 2]]
    with pytest.raises(ValueError):
        Calibration.from_json(bad)
    bad["schema"] = 99
    with pytest.raises(ValueError):
        Calibration.from_json(bad)


def test_corrupt_calibration_is_loud_not_silent(tmp_path):
    (tmp_path / "calibration.json").write_text("{not json")
    src = EmotionEngine().s.models_dir
    e = make_engine(face_backend="zoo", text_backend="vader", models_dir=tmp_path)
    for k in ("yunet", "fer"):
        dest = tmp_path / FILES[k]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((src / FILES[k]).read_bytes())
    with pytest.raises(EmotionUnavailable, match="calibration"):
        e.load()


def _logits_for(label: str, strength=6.0):
    lg = np.zeros(7)
    lg[FACE7.index(label)] = strength
    return lg


def test_from_logits_grouping_temperature_weights_and_head():
    e = make_engine(face_backend="zoo", text_backend="skip")
    for label, group in [("happy", "Happy"), ("neutral", "Neutral"), ("surprised", "Neutral"), ("sad", "Sad"), ("angry", "Sad"), ("fearful", "Sad")]:
        _, p = e.from_logits({"zoo": _logits_for(label)}, Calibration())
        assert e.labels[int(p.argmax())] == group and abs(p.sum() - 1) < 1e-9
    hot = e.from_logits({"zoo": _logits_for("happy")}, Calibration(face_temperature={"zoo": 1.0}))[1].max()
    cool = e.from_logits({"zoo": _logits_for("happy")}, Calibration(face_temperature={"zoo": 6.0}))[1].max()
    assert cool < hot  # higher temperature -> less confident
    # ensemble weights decide a disagreement
    parts = {"zoo": _logits_for("happy"), "hse": np.r_[0, 0, 0, 0, 0, 0, 6.0, 0]}  # HSE8 order: index 6 = sad
    w_zoo = e.from_logits(parts, Calibration(face_weights={"zoo": 0.9, "hse": 0.1}, face_temperature={"zoo": 1, "hse": 1}))[1]
    w_hse = e.from_logits(parts, Calibration(face_weights={"zoo": 0.1, "hse": 0.9}, face_temperature={"zoo": 1, "hse": 1}))[1]
    assert e.labels[int(w_zoo.argmax())] == "Happy" and e.labels[int(w_hse.argmax())] == "Sad"
    # a head can override the grouping (here: map expression 'surprised' to Happy)
    W = np.zeros((3, 7))
    W[0, FACE7.index("surprised")] = 5.0
    W[1, FACE7.index("neutral")] = 5.0
    W[2, FACE7.index("sad")] = 5.0
    _, p = e.from_logits({"zoo": _logits_for("surprised")}, Calibration(face_head=Head(W, np.zeros(3))))
    assert e.labels[int(p.argmax())] == "Happy"


def test_hse_contempt_is_folded_into_disgust():
    p8 = np.zeros(8)
    p8[1] = 0.4  # contempt
    p8[2] = 0.1  # disgust
    p8[4] = 0.5  # happy
    p7 = _fold_hse(p8)
    assert p7[FACE7.index("disgust")] == pytest.approx(0.5) and p7[FACE7.index("happy")] == pytest.approx(0.5) and len(p7) == 7


def test_labels_order_follows_config():
    e = make_engine(face_backend="zoo", text_backend="skip")
    e.labels = ["Sad", "Happy", "Neutral"]  # as if EMOTION_LABELS were reordered
    _, p = e.from_logits({"zoo": _logits_for("happy")}, Calibration())
    assert e.labels[int(p.argmax())] == "Happy"


# ------------------------------------------------------------------ licence guard and describe
def test_production_licence_guard():
    e = make_engine(face_backend="zoo", text_backend="vader", env="production", ack_model_licences=False)
    with pytest.raises(EmotionUnavailable, match="non-commercial") as ei:
        e.load()
    assert ei.value.code == "models_blocked"
    ok = make_engine(face_backend="zoo", text_backend="vader", env="production", ack_model_licences=True)
    ok.load()  # explicitly acknowledged -> allowed


def test_describe_reports_validation_honestly():
    d = make_engine(face_backend="zoo", text_backend="vader").describe()
    assert d["validation"]["validated"] is False and d["validation"]["metrics"] == {}
    assert "yunet" in d["licences"] and "fer" in d["licences"]


# ------------------------------------------------------------------ stream stability
def test_stable_label_hysteresis_and_ema_reset():
    s = StableLabel(0.12)
    assert s.update(np.array([0.5, 0.3, 0.2])) == 0
    assert s.update(np.array([0.42, 0.45, 0.13])) == 0  # rival ahead by 0.03 < margin: keep showing the old label
    assert s.update(np.array([0.2, 0.6, 0.2])) == 1  # clearly ahead: switch
    s.reset()
    assert s.cur is None
    ema = EmaSmoother(0.5)
    ema.update(np.array([1.0, 0, 0]))
    ema.reset()
    assert ema.update(np.array([0, 1.0, 0]))[1] == 1.0  # no blending with the pre-reset value


# ------------------------------------------------------------------ text guard and chunking
@pytest.mark.parametrize("text,expected", [
    ("I feel really nervous about the interview tomorrow", None),
    ("Presentation anxiety, public speaking fear, sweaty palms, racing heartbeat", None),  # keyword-style English must pass
    ("Great", None),
    ("mujhe interview ka bohat dar hai aur main nahi jaanta kya karna hai", "not_english"),
    ("میں آج بہت پریشان ہوں", "non_latin_script"),
    ("estoy muy nervioso por la entrevista de mañana y no tengo tiempo", "not_english"),
])
def test_language_guard(text, expected):
    assert check_supported(text) == expected


def test_text_unsupported_raises_before_inference():
    e = make_engine(face_backend="skip", text_backend="vader")
    e.load()
    with pytest.raises(TextUnsupported) as ei:
        e.analyze_text("mujhe bohat acha laga aur main khush hoon yaar")
    assert ei.value.code == "not_english"


def test_long_text_is_chunked_not_truncated(fake_goemotions):
    e = make_engine(text_backend="goemotions", face_backend="skip", models_dir=fake_goemotions, text_max_tokens=32)
    e.load()
    long_text = "ok " * 200 + "great"  # the signal sits beyond the first 32 tokens
    assert len(e._chunks(long_text)) > 1 and all(len(c) <= 32 for c in e._chunks(long_text))
    assert len(e._chunks("ok great")) == 1
    r = e.analyze_text(long_text)
    assert abs(sum(r.probs.values()) - 1) < 1e-6
    capped = make_engine(text_backend="goemotions", face_backend="skip", models_dir=fake_goemotions, text_max_tokens=32, text_max_chunks=3)
    capped.load()
    assert len(capped._chunks("ok " * 500)) == 3  # bounded work per request


# ------------------------------------------------------------------ fitting maths (scripts/_evalkit.py)
@pytest.fixture()
def kit():
    pytest.importorskip("sklearn")
    sys.path.insert(0, str(SCRIPTS))
    import _evalkit

    return _evalkit


def test_fit_temperature_recovers_overconfidence(kit):
    rng = np.random.default_rng(0)
    z = rng.normal(size=(4000, 7)) * 1.2  # true logits
    true_p = np.array([softmax(r) for r in z])
    y3 = []
    idx = [[FACE7.index(k) for k in FACE_GROUPS[g]] for g in CLASSES3]
    p3 = np.stack([true_p[:, i].sum(1) for i in idx], 1)
    for row in p3:
        y3.append(rng.choice(3, p=row))
    overconfident = z * 3.0  # the model reports logits 3x too sharp
    t = kit.fit_temperature(overconfident, np.array(y3), lambda lg, tt: np.array([softmax(r, tt) for r in lg]))
    assert 2.5 <= t <= 3.5


def test_fit_head_matches_serving_head_and_beats_group_sum(kit):
    rng = np.random.default_rng(1)
    n = 900
    y = rng.integers(0, 3, n)
    # Truth here: 'surprised' is a Happy-ish expression in this population, which the default grouping gets wrong
    p7 = rng.dirichlet(np.ones(7) * 0.4, n)
    for i in range(n):
        base = {0: "happy", 1: "neutral", 2: "sad"}[y[i]]
        if y[i] == 0 and rng.random() < 0.5:
            base = "surprised"
        p7[i] = 0.2 * p7[i]
        p7[i, FACE7.index(base)] += 0.8
        p7[i] /= p7[i].sum()
    persons = np.array([str(i // 5) for i in range(n)])
    W, b, _ = kit.fit_head(p7, y, persons)
    head = Head(W, b)
    P = np.array([head(r) for r in p7])
    idx = [[FACE7.index(k) for k in FACE_GROUPS[g]] for g in CLASSES3]
    P0 = np.stack([p7[:, i].sum(1) for i in idx], 1)
    assert kit.scores(y, P)["macro_f1"] > kit.scores(y, P0)["macro_f1"] + 0.1
    # the numpy head used at serving time must reproduce scikit-learn's predict_proba exactly
    from sklearn.linear_model import LogisticRegression

    W, b, C = kit.fit_head(p7, y, persons)
    ref = LogisticRegression(C=C, class_weight="balanced", max_iter=2000).fit(np.log(np.clip(p7, 1e-6, 1)), y)
    served = np.array([Head(W, b)(r) for r in p7[:50]])
    assert np.allclose(served, ref.predict_proba(np.log(np.clip(p7[:50], 1e-6, 1))), atol=1e-6)


def test_metrics_known_values(kit):
    y = np.array([0, 0, 1, 1, 2, 2])
    perfect = np.eye(3)[y]
    m = kit.scores(y, perfect * 0.98 + 0.01)
    assert m["accuracy"] == 1.0 and m["macro_f1"] == 1.0 and m["confusion"] == [[2, 0, 0], [0, 2, 0], [0, 0, 2]]
    assert kit.ece(y, perfect * 0.98 + 0.01) == pytest.approx(0.01, abs=1e-6)
    wrong = np.eye(3)[(y + 1) % 3]
    assert kit.scores(y, wrong * 0.9 + 0.05)["accuracy"] == 0.0
    ci = kit.bootstrap_ci(y, perfect, np.array(list("aabbcc")), reps=50)
    assert ci[0] <= ci[1]
    sg = kit.subgroup_report(np.r_[y, y], np.vstack([perfect, wrong]), np.array(["a"] * 6 + ["b"] * 6), min_n=5)
    assert sg["gap"] == 1.0


# ------------------------------------------------------------------ HTTP surface
def test_models_endpoint_and_readyz(client):
    j = client.get("/api/models").json()
    assert j["validation"]["validated"] is False and "licences" in j and j["face"]["backend"] in {"zoo", "hse", "ensemble", "legacy"}
    r = client.get("/readyz")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert client.get("/healthz").json() == {"status": "ok"}


def test_text_non_english_gets_a_clear_422(client, auth):
    client.post("/api/me/consent", headers=auth["headers"])
    r = client.post("/api/text/analyze", json={"text": "mujhe interview ka bohat dar hai aur main nahi jaanta kya karna hai"}, headers=auth["headers"])
    assert r.status_code == 422 and "English" in r.json()["detail"]
    assert client.get("/api/checkins", headers=auth["headers"]).json() == []  # nothing stored for a refused input


def test_camera_labels_blurry_frame_with_warning(client, auth, face_jpeg):
    import json as _json

    client.post("/api/me/consent", headers=auth["headers"])
    blurry = cv2.imencode(".jpg", cv2.GaussianBlur(cv2.imdecode(np.frombuffer(face_jpeg, np.uint8), 1), (0, 0), 6))[1].tobytes()
    with client.websocket_connect("/ws/camera") as ws:
        ws.send_text(_json.dumps({"type": "auth", "token": auth["token"]}))
        ready = ws.receive_json()
        assert ready["type"] == "ready" and ready["model"].startswith("face=")
        ws.send_bytes(blurry)
        r = ws.receive_json()
        assert r["face"] is True and r["label"] in {"Happy", "Neutral", "Sad"} and r["warning"] == "blurry" and r["uncertain"] is True
        ws.send_bytes(face_jpeg)
        r = ws.receive_json()
        assert r["face"] is True and "warning" not in r and isinstance(r["uncertain"], bool)


def test_metrics_endpoint_counts_frames(client, auth, face_jpeg):
    import json as _json

    client.post("/api/me/consent", headers=auth["headers"])
    with client.websocket_connect("/ws/camera") as ws:
        ws.send_text(_json.dumps({"type": "auth", "token": auth["token"]}))
        assert ws.receive_json()["type"] == "ready"
        ws.send_bytes(face_jpeg)
        ws.receive_json()
    m = client.get("/api/models/metrics").json()
    assert m["frames"] >= 1 and m["latency_ms"]["p50"] is not None and "ok" in m["outcomes"]


def test_neutral_offset_lets_a_mild_smile_win_without_flipping_neutral_faces():
    """Logits measured on real webcam frames: a mild smile (happy +3.4 vs neutral +5.3) and two neutral faces."""
    smile = np.array([-1.3, -3.2, -3.6, 3.4, 5.3, -2.4, 2.0])
    neutral = np.array([-1.1, -1.4, -4.3, -0.1, 7.4, -3.8, 2.7])
    base = make_engine(face_backend="zoo", text_backend="skip", face_temperature=1.5)
    tuned = make_engine(face_backend="zoo", text_backend="skip", face_temperature=1.5, neutral_logit_offset=3.5)
    cal = Calibration()
    assert base.labels[int(base.from_logits({"zoo": smile}, cal)[1].argmax())] == "Neutral"  # default behaviour unchanged
    assert tuned.labels[int(tuned.from_logits({"zoo": smile}, cal)[1].argmax())] == "Happy"
    assert tuned.labels[int(tuned.from_logits({"zoo": neutral}, cal)[1].argmax())] == "Neutral"
    # a fitted calibration value wins over the setting, and the offset is persisted
    c2 = Calibration(face_neutral_offset=0.0)
    assert tuned.labels[int(tuned.from_logits({"zoo": smile}, c2)[1].argmax())] == "Neutral"
    assert Calibration.from_json(Calibration(face_neutral_offset=2.5).to_json()).face_neutral_offset == 2.5
    with pytest.raises(ValueError):
        bad = Calibration(face_neutral_offset=2.5).to_json()
        bad["face"]["neutral_offset"] = 99
        Calibration.from_json(bad)
    # HSE logits have 'neutral' at a different index; the offset must hit the right one
    hse = np.zeros(8)
    hse[5] = 4.0  # neutral in HSE8 order
    hse[4] = 3.0  # happy
    _, p = tuned.from_logits({"hse": hse}, cal)
    assert tuned.labels[int(p.argmax())] == "Happy"
