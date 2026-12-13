"""Model loading and inference, shared by all requests.

Pretrained backends (free, run on CPU, no TensorFlow needed):
  face   : YuNet detector (MIT) -> quality gate -> 7/8-expression model(s), optionally ensembled, mirror-averaged,
           temperature-calibrated, projected to Happy / Neutral / Sad
  text   : SamLowe/roberta-base-go_emotions (MIT), INT8 ONNX, 28 GoEmotions labels, long text chunked, English only
Legacy backends (your own trained Keras models) stay available as a fallback.

Accuracy levers that need no retraining (all switchable in config.py):
  * quality gate  - bad frames (blur, dark, turned away) are skipped instead of guessed
  * ensemble      - HSEmotion (AffectNet) + OpenCV Zoo (RAF-DB) averaged; different data, partly independent errors
  * mirror TTA    - prediction averaged with the horizontally flipped face
  * calibration   - temperatures / weights / optional 3-class head fitted on YOUR labelled data (calibration.json)
  * stability     - EMA smoothing + label hysteresis in the stream
"""
import json
import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import cv2
import numpy as np

from ..config import get_settings
from .calibration import Calibration, softmax
from .lang import check_supported
from .quality import face_quality, quality_reason

log = logging.getLogger("poise.ml")

DETECT_MAX_WIDTH = 320
TEXT_MAXLEN = 100  # legacy Keras text model only

CLASSES3 = ["Happy", "Neutral", "Sad"]
FACE7 = ["angry", "disgust", "fearful", "happy", "neutral", "sad", "surprised"]  # order of the Zoo model output
FACE_GROUPS = {"Happy": ["happy"], "Neutral": ["neutral", "surprised"], "Sad": ["sad", "angry", "fearful", "disgust"]}
# HSEmotion (AffectNet, 8 classes) output order -> our 7-class FACE7 order; contempt is folded into disgust
HSE8 = ["angry", "contempt", "disgust", "fearful", "happy", "neutral", "sad", "surprised"]
TEXT_GROUPS = {
    "Happy": ["admiration", "amusement", "approval", "caring", "desire", "excitement", "gratitude", "joy", "love", "optimism", "pride", "relief"],
    "Neutral": ["neutral", "confusion", "curiosity", "realization", "surprise"],
    "Sad": ["anger", "annoyance", "disappointment", "disapproval", "disgust", "embarrassment", "fear", "grief", "nervousness", "remorse", "sadness"],
}
# reference landmarks of a 112x112 aligned face (eyes, nose, mouth corners), as used to train the model
STD_POINTS = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]], np.float32)
_IMNET_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
_IMNET_STD = np.array([0.229, 0.224, 0.225], np.float32)

MANIFEST_PATH = Path(__file__).with_name("manifest.json")
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["models"]
FILES = {k: v["path"] for k, v in MANIFEST.items()}  # key -> path relative to models_dir


def _fold_hse(p8: np.ndarray) -> np.ndarray:
    """HSEmotion 8 classes (HSE8 order) -> FACE7 order; 'contempt' is added to 'disgust'."""
    d = dict(zip(HSE8, p8))
    d["disgust"] += d.pop("contempt")
    return np.array([d[k] for k in FACE7], dtype=float)


class SimpleTokenizer:
    """Keras Tokenizer + pad_sequences('pre') behaviour from tokenizer.json (legacy text model only)."""

    def __init__(self, cfg: dict):
        self.word_index: dict[str, int] = json.loads(cfg["word_index"])
        self.num_words = cfg.get("num_words")
        self.lower = cfg.get("lower", True)
        self.split = cfg.get("split", " ")
        self.oov_index = self.word_index.get(cfg["oov_token"]) if cfg.get("oov_token") else None
        self._table = str.maketrans({c: self.split for c in cfg.get("filters", "")})

    @classmethod
    def from_file(cls, path):
        return cls(json.loads(Path(path).read_text(encoding="utf-8"))["config"])

    def encode(self, text: str, maxlen: int) -> np.ndarray:
        if self.lower:
            text = text.lower()
        ids = []
        for w in text.translate(self._table).split(self.split):
            if not w:
                continue
            i = self.word_index.get(w)
            if i is not None and (not self.num_words or i < self.num_words):
                ids.append(i)
            elif self.oov_index is not None:
                ids.append(self.oov_index)
        ids = ids[-maxlen:]
        out = np.zeros((1, maxlen), dtype="int32")
        if ids:
            out[0, -len(ids):] = ids
        return out


@dataclass
class FaceResult:
    box: tuple[float, float, float, float]  # normalised x, y, w, h (0-1) in the original image
    probs: np.ndarray  # Happy, Neutral, Sad (order of engine.labels)
    detail: np.ndarray | None = None  # 7 expressions (pretrained backends only), order FACE7
    quality: dict | None = None  # sharpness / brightness / contrast / yaw / roll of the face crop
    warning: str | None = None  # quality problem (blurry, low_light, ...) when the gate is "soft": result is still returned

    @property
    def confidence(self) -> float:
        return float(np.max(self.probs))


@dataclass
class TextResult:
    probs: dict[str, float]  # Happy / Neutral / Sad
    top: list[dict] | None = None  # most likely fine-grained emotions (GoEmotions backend only)


class EmotionUnavailable(RuntimeError):
    """Models missing, corrupt, or blocked by a production guard. .code: models_missing | models_blocked | bad_calibration"""

    def __init__(self, msg: str, code: str = "models_missing"):
        super().__init__(msg)
        self.code = code


class TextUnsupported(ValueError):
    """Input is not in a language the active text model supports. .code is machine readable."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class EmotionEngine:
    def __init__(self):
        self.s = get_settings()
        self.labels = [x.strip() for x in self.s.emotion_labels.split(",")]
        self.text_labels = [x.strip() for x in self.s.text_labels.split(",")]
        # Locks guard only the non-thread-safe objects (OpenCV detector / dnn net, Keras). ONNX Runtime sessions are
        # thread-safe, so several streams can run the heavy models in parallel.
        self._load_lock = threading.Lock()
        self._det_lock = threading.Lock()
        self._zoo_lock = threading.Lock()
        self._legacy_lock = threading.Lock()
        self._loaded = False
        self.face_backend = self.text_backend = None
        self.cal = Calibration()

    # ---- which backend is active ---------------------------------------
    def _have(self, *keys) -> bool:
        return all((self.s.models_dir / FILES[k]).exists() for k in keys)

    def _legacy_ok(self, rel: str) -> bool:
        import importlib.util

        return (self.s.models_dir / rel).exists() and importlib.util.find_spec("keras") is not None

    @staticmethod
    def _vader_ok() -> bool:
        import importlib.util

        return importlib.util.find_spec("vaderSentiment") is not None

    def choose(self) -> tuple[str, str]:
        """Pick backends. 'none' means no usable model files (run scripts/download_models.py)."""
        f = self.s.face_backend  # "skip" (scripts/tests): do not load that half at all
        if f == "auto":
            hse, zoo = self._have("yunet", "hse"), self._have("yunet", "fer")
            f = "ensemble" if hse and zoo else "hse" if hse else "zoo" if zoo else ("legacy" if self._legacy_ok("cnn_model/facial_cnn.h5") else "none")
        t = self.s.text_backend
        if t == "auto":
            if self._have("text_model", "text_tok", "text_cfg"):
                t = "goemotions"
            elif self._vader_ok():
                t = "vader"
            else:
                t = "legacy" if self._legacy_ok("text_model/text_model.h5") else "none"
        return f, t

    @staticmethod
    def _face_models(backend: str) -> list[str]:
        return {"ensemble": ["hse", "zoo"], "hse": ["hse"], "zoo": ["zoo"]}.get(backend, [])

    def _licence_keys(self, f: str, t: str) -> list[str]:
        keys = []
        if f in ("hse", "zoo", "ensemble"):
            keys += ["yunet"] + [{"hse": "hse", "zoo": "fer"}[m] for m in self._face_models(f)]
        if t == "goemotions":
            keys += ["text_model"]
        return keys

    def describe(self) -> dict:
        f, t = self.choose()
        info = {
            "ensemble": "YuNet face detector (MIT) + HSEmotion EfficientNet-B0 (AffectNet) and OpenCV Zoo MobileFaceNet (RAF-DB), averaged, mirror-TTA",
            "hse": "YuNet face detector (MIT) + HSEmotion EfficientNet-B0 (Apache-2.0 code, AffectNet-trained), 8 expressions",
            "zoo": "YuNet face detector (MIT) + OpenCV Zoo Progressive Teacher MobileFaceNet, 7 expressions",
            "legacy": "Project's own Haar detector + 3-class CNN",
            "vader": "VADER lexicon sentiment (MIT), pip-installed, English; sentiment only, not emotions",
            "goemotions": "SamLowe/roberta-base-go_emotions INT8 ONNX (MIT), 28 emotions",
            "none": "unavailable (run scripts/download_models.py)",
            "skip": "not loaded",
        }
        cal = self.cal if self._loaded else self._peek_calibration()
        return {
            "face": {"backend": f, "model": info[f]},
            "text": {"backend": t, "model": info[t] if t != "legacy" else info["legacy"].replace("Haar detector + 3-class CNN", "3-class text model")},
            "validation": {
                "validated": cal.validated,
                "calibration": "fitted" if (cal.face_temperature or cal.face_head or cal.text_head) else "default",
                "created": cal.created,
                "metrics": cal.metrics,  # held-out numbers written by scripts/fit_calibration.py, empty if never validated
            },
            "licences": {k: MANIFEST[k]["licence"] for k in self._licence_keys(f, t)},
        }

    def _peek_calibration(self) -> Calibration:
        try:
            return Calibration.load(self.s.models_dir / self.s.calibration_file)
        except Exception:
            return Calibration()

    @property
    def version_tag(self) -> str:
        return f"face={self.face_backend} text={self.text_backend} cal={'validated' if self.cal.validated else 'unvalidated'}"

    # ---- loading -------------------------------------------------------
    def load(self):
        if self._loaded:
            return
        with self._load_lock:
            if self._loaded:
                return
            d = self.s.models_dir
            f, t = self.choose()
            if "none" in (f, t):
                raise EmotionUnavailable("Model files missing. Run: python scripts/download_models.py")
            self._licence_guard(f, t)
            try:
                self.cal = Calibration.load(d / self.s.calibration_file)
            except Exception as e:  # corrupt calibration must be loud, not silently ignored
                raise EmotionUnavailable(f"Bad {self.s.calibration_file}: {e}", code="bad_calibration") from e

            if f == "skip":
                pass
            elif f in ("zoo", "hse", "ensemble"):
                self.det = cv2.FaceDetectorYN.create(str(d / FILES["yunet"]), "", (DETECT_MAX_WIDTH, 240), 0.7, 0.3, 50)
                models = self._face_models(f)
                if "zoo" in models:
                    self.fer = cv2.dnn.readNet(str(d / FILES["fer"]))
                if "hse" in models:
                    self.hse = self._ort(d / FILES["hse"])
            else:
                import keras

                self.face_model = keras.models.load_model(d / "cnn_model" / "facial_cnn.h5", compile=False)
                self.cascade = cv2.CascadeClassifier(str(d / "detector" / "haarcascade_frontalface_default.xml"))
                if self.cascade.empty():
                    raise EmotionUnavailable("Face detector cascade failed to load")

            if t == "skip":
                pass
            elif t == "vader":
                from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

                self.vader = SentimentIntensityAnalyzer()
            elif t == "goemotions":
                from tokenizers import Tokenizer

                self.tok = Tokenizer.from_file(str(d / FILES["text_tok"]))
                self.tok.no_truncation()  # we chunk long text ourselves instead of silently dropping the tail
                self.tok.no_padding()
                self.sess = self._ort(d / FILES["text_model"])
                self.sess_inputs = {i.name for i in self.sess.get_inputs()}
                cfg = json.loads((d / FILES["text_cfg"]).read_text(encoding="utf-8"))
                self.go_labels = [cfg["id2label"][str(i)] for i in range(len(cfg["id2label"]))]
            else:
                import keras

                self.text_model = keras.models.load_model(d / "text_model" / "text_model.h5", compile=False)
                self.tokenizer = SimpleTokenizer.from_file(d / "text_model" / "tokenizer.json")
                bs = self.text_model.input_shape[0]
                self.text_batch = bs if isinstance(bs, int) else 1
            self.face_backend, self.text_backend = f, t
            self._loaded = True
            if not self.cal.validated:
                log.warning("Models are UNVALIDATED: no held-out metrics in %s. Run scripts/evaluate_models.py and scripts/fit_calibration.py "
                            "on labelled data of your own users' cameras before relying on the output.", self.s.calibration_file)
            log.info("Models loaded: %s", self.version_tag)

    @staticmethod
    def _ort(path):
        import onnxruntime as ort

        so = ort.SessionOptions()
        so.intra_op_num_threads = 2
        return ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])

    def _licence_guard(self, f: str, t: str):
        """In production, refuse models whose training-data licence forbids commercial use unless explicitly acknowledged."""
        if self.s.env != "production" or self.s.ack_model_licences:
            return
        bad = [k for k in self._licence_keys(f, t) if not MANIFEST[k].get("commercial_ok", False)]
        if bad:
            raise EmotionUnavailable(
                "Production guard: these models have non-commercial or unreviewed licences: "
                + "; ".join(f"{k} ({MANIFEST[k]['licence']})" for k in bad)
                + ". Clear the licences (or swap the models), then set ACK_MODEL_LICENCES=true.",
                code="models_blocked",
            )

    def warmup(self):
        """Load and run every model once so the first real user does not pay the start-up cost."""
        self.load()
        if self.face_backend in ("zoo", "hse", "ensemble"):
            if hasattr(self, "hse"):
                self.hse.run(None, {"input": np.zeros((1, 3, 224, 224), np.float32)})
            if hasattr(self, "fer"):
                with self._zoo_lock:
                    self.fer.setInput(cv2.dnn.blobFromImage(np.zeros((112, 112, 3), np.float32)), "data")
                    self.fer.forward(["label"])
        try:
            self.analyze_text("This is a short warm up sentence.")
        except Exception:  # warm-up must never block start-up
            log.exception("text warm-up failed")

    # ---- faces ---------------------------------------------------------
    def decode(self, jpeg: bytes):
        return cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)

    @staticmethod
    def downscale(img: np.ndarray) -> np.ndarray:
        """Same resize the server applies before detection (evaluation scripts must use it too: train == serve)."""
        h0, w0 = img.shape[:2]
        if w0 > DETECT_MAX_WIDTH:
            return cv2.resize(img, (DETECT_MAX_WIDTH, int(h0 * DETECT_MAX_WIDTH / w0)), interpolation=cv2.INTER_AREA)
        return img

    def analyze_frame(self, img: np.ndarray) -> tuple[FaceResult | None, str | None]:
        """Returns (result, reason). reason is set when no result:
        no_face | too_small | turned_away | low_light | overexposed | blurry."""
        if img is None or img.size == 0:
            return None, "no_face"
        img = self.downscale(img)
        if self.face_backend in ("zoo", "hse", "ensemble"):
            return self._pretrained_frame(img)
        with self._legacy_lock:
            return self._legacy_frame(img)

    def _pretrained_frame(self, img):
        raw, reason = self.face_logits(img)
        if raw is None:
            return None, reason
        detail, probs = self.from_logits(raw["logits"])
        return FaceResult(box=raw["box"], probs=probs, detail=detail, quality=raw["quality"], warning=raw.get("warning")), None

    def face_logits(self, img) -> tuple[dict | None, str | None]:
        """Detect, quality-gate and run the face model(s). Returns ({'box','quality','logits':{'hse':8,'zoo':7}}, None)
        or (None, reason); 'warning' is set when the soft gate let a poor frame through. Logits are mirror-averaged but NOT yet temperature-scaled, so scripts/fit_calibration.py can
        search temperatures over the exact same numbers the server uses."""
        h, w = img.shape[:2]
        with self._det_lock:  # FaceDetectorYN keeps its input size as state, so detection is serialised; inference below is not
            self.det.setInputSize((w, h))
            _, faces = self.det.detect(img)
        if faces is None or len(faces) == 0:
            return None, "no_face"
        f = max(faces, key=lambda r: r[2] * r[3])
        if f[2] < self.s.min_face_px:
            return None, "too_small"
        x0, y0, fw, fh = (float(max(0, v)) for v in f[:4])
        xa, ya, xb, yb = int(x0), int(y0), int(min(w, x0 + fw)), int(min(h, y0 + fh))
        if xb - xa < 8 or yb - ya < 8:
            return None, "no_face"
        lm = f[4:14].reshape(5, 2).astype(np.float32)
        q = face_quality(cv2.cvtColor(img[ya:yb, xa:xb], cv2.COLOR_BGR2GRAY), lm)
        reason = None if self.s.quality_gate == "off" else quality_reason(q, self.s)
        warning = None
        if reason:
            # soft (default): a face was found, so always give the user a label and just attach the warning. Only near-black
            # or flat frames, where the model output would be noise, are skipped. strict: skip every frame that fails.
            if self.s.quality_gate == "strict" or q["brightness"] < 20 or q["contrast"] < 5:
                return None, reason
            warning = reason

        logits: dict[str, np.ndarray] = {}
        if hasattr(self, "hse") and self.face_backend in ("hse", "ensemble"):
            lg = self._hse_logits(img, f)
            if lg is not None:
                logits["hse"] = lg
        if hasattr(self, "fer") and self.face_backend in ("zoo", "ensemble"):
            lg = self._zoo_logits(img, lm)
            if lg is not None:
                logits["zoo"] = lg
        if not logits:
            return None, "no_face"
        box = (x0 / w, y0 / h, min(fw, w - x0) / w, min(fh, h - y0) / h)
        return {"box": box, "quality": q, "logits": logits, "warning": warning}, None

    def from_logits(self, logits: dict[str, np.ndarray], cal: Calibration | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Raw logits per model -> (7-expression probabilities, Happy/Neutral/Sad probabilities in self.labels order).
        Applies temperature, ensemble weights and the optional head from `cal` (default: the loaded calibration)."""
        cal = cal or self.cal
        offset = self.s.neutral_logit_offset if cal.face_neutral_offset is None else cal.face_neutral_offset
        parts = {}
        for k, lg in logits.items():
            if offset:  # pretrained expression models lean towards 'neutral'; this lowers its score so mild smiles/frowns can win
                lg = np.array(lg, dtype=float)
                lg[(HSE8 if k == "hse" else FACE7).index("neutral")] -= offset
            p = softmax(lg, cal.temperature(k, self.s.face_temperature))
            parts[k] = _fold_hse(p) if k == "hse" else p
        weights = {k: cal.weight(k) for k in parts}
        tot = sum(weights.values()) or 1.0
        detail = sum(weights[k] / tot * parts[k] for k in parts)
        detail = detail / detail.sum()
        return detail, self._to_classes(detail, cal)

    def _to_classes(self, p7: np.ndarray, cal: Calibration | None = None) -> np.ndarray:
        """7 expressions -> Happy/Neutral/Sad in the order of self.labels. Uses the fitted head if calibration.json has one."""
        cal = cal or self.cal
        if cal.face_head is not None:
            by3 = dict(zip(CLASSES3, cal.face_head(p7)))
        else:
            by = dict(zip(FACE7, p7))
            by3 = {g: sum(by[k] for k in FACE_GROUPS[g]) for g in CLASSES3}
        return np.array([by3[g] for g in self.labels], dtype=float)

    def _mirrored(self, x_fn, img_face):
        """Mean of the model output on the face and on its mirror image (when face_tta is on)."""
        outs = [x_fn(img_face)]
        if self.s.face_tta:
            outs.append(x_fn(img_face[:, ::-1]))
        return np.mean(outs, axis=0)

    def _hse_logits(self, img, f):
        """Crop the detected face (with a little margin), run EfficientNet-B0 (mirror-averaged logits, 8 classes, HSE8 order)."""
        h, w = img.shape[:2]
        x0, y0, fw, fh = (float(v) for v in f[:4])
        mx, my = fw * 0.1, fh * 0.1
        xa, ya, xb, yb = int(max(0, x0 - mx)), int(max(0, y0 - my)), int(min(w, x0 + fw + mx)), int(min(h, y0 + fh + my))
        if xb - xa < 8 or yb - ya < 8:
            return None
        face = cv2.resize(cv2.cvtColor(img[ya:yb, xa:xb], cv2.COLOR_BGR2RGB), (224, 224)).astype(np.float32) / 255.0

        def run(fc):
            x = ((np.ascontiguousarray(fc) - _IMNET_MEAN) / _IMNET_STD).transpose(2, 0, 1)[None].astype(np.float32)
            return self.hse.run(None, {"input": x})[0][0].astype(float)

        return self._mirrored(run, face)

    def _zoo_logits(self, img, lm):
        m, _ = cv2.estimateAffinePartial2D(lm, STD_POINTS, method=cv2.LMEDS)
        if m is None:
            return None
        aligned = cv2.cvtColor(cv2.warpAffine(img, m, (112, 112)), cv2.COLOR_BGR2RGB)

        def run(fc):
            x = (np.ascontiguousarray(fc).astype(np.float32) / 255.0 - 0.5) / 0.5
            with self._zoo_lock:  # cv2.dnn nets keep input state
                self.fer.setInput(cv2.dnn.blobFromImage(x), "data")
                return self.fer.forward(["label"])[0][0].astype(float)

        return self._mirrored(run, aligned)

    def _legacy_frame(self, img):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        h, w = gray.shape[:2]
        faces = self.cascade.detectMultiScale(gray, scaleFactor=1.3, minNeighbors=5, minSize=(self.s.min_face_px, self.s.min_face_px))
        if len(faces) == 0:
            return None, "no_face"
        x, y, fw, fh = max(faces, key=lambda b: b[2] * b[3])
        face = cv2.resize(gray[y : y + fh, x : x + fw], (48, 48)).astype("float32") / 255.0
        probs = np.asarray(self.face_model.predict(face[None, :, :, None], verbose=0)[0], dtype=float)
        return FaceResult(box=(x / w, y / h, fw / w, fh / h), probs=probs), None

    # ---- text ----------------------------------------------------------
    def analyze_text(self, text: str) -> TextResult:
        """Raises TextUnsupported for clearly non-English input (the models are English only)."""
        if self.text_backend in ("vader", "goemotions"):
            why = check_supported(text)
            if why:
                raise TextUnsupported(why)
        if self.text_backend == "vader":
            c = float(self.vader.polarity_scores(text)["compound"])  # -1..1
            g = {"Happy": max(c, 0.0), "Neutral": 1.0 - abs(c), "Sad": max(-c, 0.0)}
            tot = sum(g.values()) or 1.0
            return TextResult(probs={k: v / tot for k, v in g.items()}, top=[])
        if self.text_backend == "goemotions":
            scores = self._go_scores(text)
            by = dict(zip(self.go_labels, scores))
            g = {name: float(sum(by.get(k, 0.0) for k in keys)) for name, keys in TEXT_GROUPS.items()}
            tot = sum(g.values()) or 1.0
            g = {k: v / tot for k, v in g.items()}
            if self.cal.text_head is not None:
                g = dict(zip(CLASSES3, self.cal.text_head(np.array([g[c] for c in CLASSES3]))))
            order = np.argsort(-scores)[:3]
            return TextResult(probs=g, top=[{"label": self.go_labels[i], "score": round(float(scores[i]), 3)} for i in order])
        seq = self.tokenizer.encode(text, maxlen=TEXT_MAXLEN)
        batch = np.repeat(seq, self.text_batch, axis=0) if self.text_batch > 1 else seq
        with self._legacy_lock:
            p = np.asarray(self.text_model.predict(batch, verbose=0)[0], dtype=float)
        return TextResult(probs=dict(zip(self.text_labels, p)))

    def _chunks(self, text: str) -> list[list[int]]:
        """Token id windows that fit the model. Short text -> one chunk. Long text is split, not truncated."""
        enc = self.tok.encode(text)
        ids, mask = enc.ids, enc.special_tokens_mask
        n_pre = next((i for i, m in enumerate(mask) if not m), 0)
        n_suf = next((i for i, m in enumerate(reversed(mask)) if not m), 0)
        pre, body, suf = ids[:n_pre], ids[n_pre : len(ids) - n_suf], ids[len(ids) - n_suf :]
        step = max(8, self.s.text_max_tokens - len(pre) - len(suf))
        if len(body) <= step:
            return [ids]
        return [pre + body[i : i + step] + suf for i in range(0, len(body), step)][: self.s.text_max_chunks]

    def _go_scores(self, text: str) -> np.ndarray:
        """Per-emotion sigmoid scores (multi-label), length-weighted mean over chunks."""
        chunks = self._chunks(text)
        acc, wsum = np.zeros(len(self.go_labels)), 0.0
        for ids in chunks:
            feed = {"input_ids": np.array([ids], dtype=np.int64), "attention_mask": np.ones((1, len(ids)), dtype=np.int64)}
            feed = {k: v for k, v in feed.items() if k in self.sess_inputs}
            logits = self.sess.run(None, feed)[0][0] / self.cal.text_temperature
            acc += len(ids) / (1.0 + np.exp(-logits))
            wsum += len(ids)
        return acc / wsum


class EmaSmoother:
    """Exponential moving average so the displayed emotion does not flicker frame to frame."""

    def __init__(self, alpha: float):
        self.alpha = alpha
        self.value: np.ndarray | None = None

    def update(self, p: np.ndarray) -> np.ndarray:
        self.value = p if self.value is None else self.alpha * p + (1 - self.alpha) * self.value
        return self.value

    def reset(self):
        self.value = None


class StableLabel:
    """Hysteresis: the shown label only changes when a rival beats it by `margin` (avoids Neutral<->Sad flicker)."""

    def __init__(self, margin: float):
        self.margin = margin
        self.cur: int | None = None

    def update(self, p: np.ndarray) -> int:
        top = int(np.argmax(p))
        if self.cur is None or top == self.cur or p[top] - p[self.cur] > self.margin:
            self.cur = top
        return self.cur

    def reset(self):
        self.cur = None


engine = EmotionEngine()
