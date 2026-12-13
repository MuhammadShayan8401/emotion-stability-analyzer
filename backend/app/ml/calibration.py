"""Calibration that turns raw model outputs into the three UI classes (Happy / Neutral / Sad).

Out of the box the engine sums the 7 expression probabilities into three groups. That mapping is a guess. With a
labelled set of *your* camera captures, scripts/fit_calibration.py learns:
  * a softmax temperature per face model (raw scores are overconfident),
  * ensemble weights between face models,
  * an optional small linear "head" mapping log-probabilities to the 3 classes (only kept if it beats the plain
    group sum on held-out people),
  * the same head idea for text.
The result is models/calibration.json. This file stores NO images or text, only a few numbers and the measured
metrics, so /api/models can say honestly whether the shipped models were validated.

Inference here is numpy only. Fitting (scikit-learn) lives in scripts/.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

SCHEMA_VERSION = 1


def softmax(x: np.ndarray, t: float = 1.0) -> np.ndarray:
    z = np.asarray(x, dtype=float) / t
    z = np.exp(z - z.max())
    return z / z.sum()


@dataclass
class Head:
    """p3 = softmax(W @ f + b) where f = log(clip(features))."""

    W: np.ndarray  # (3, n_features)
    b: np.ndarray  # (3,)

    def __call__(self, feats: np.ndarray) -> np.ndarray:
        f = np.log(np.clip(np.asarray(feats, dtype=float), 1e-6, 1.0))
        return softmax(self.W @ f + self.b)

    def to_json(self) -> dict:
        return {"W": np.asarray(self.W).tolist(), "b": np.asarray(self.b).tolist()}

    @classmethod
    def from_json(cls, d: dict | None, n_features: int) -> "Head | None":
        if not d:
            return None
        W, b = np.asarray(d["W"], dtype=float), np.asarray(d["b"], dtype=float)
        if W.shape != (3, n_features) or b.shape != (3,) or not np.isfinite(W).all() or not np.isfinite(b).all():
            raise ValueError(f"calibration head has wrong shape {W.shape}/{b.shape}, expected (3, {n_features})")
        return cls(W, b)


@dataclass
class Calibration:
    face_temperature: dict[str, float] = field(default_factory=dict)  # per backend: hse, zoo
    face_weights: dict[str, float] = field(default_factory=dict)  # ensemble weights
    face_head: Head | None = None  # features: ensembled 7-class probabilities
    face_neutral_offset: float | None = None  # overrides settings.neutral_logit_offset when fitted
    text_temperature: float = 1.0  # divides GoEmotions logits before the sigmoid
    text_head: Head | None = None  # features: 3 group scores
    metrics: dict = field(default_factory=dict)  # held-out metrics recorded by the fit script
    created: str | None = None

    @property
    def validated(self) -> bool:
        """True only if a fit script measured held-out metrics for this calibration."""
        return bool(self.metrics.get("face") or self.metrics.get("text"))

    def temperature(self, backend: str, default: float) -> float:
        return float(self.face_temperature.get(backend, default))

    def weight(self, backend: str) -> float:
        return float(self.face_weights.get(backend, 1.0))

    # ---- (de)serialisation ------------------------------------------------
    def to_json(self) -> dict:
        return {
            "schema": SCHEMA_VERSION,
            "created": self.created,
            "face": {
                "temperature": self.face_temperature,
                "weights": self.face_weights,
                "head": self.face_head.to_json() if self.face_head else None,
                "neutral_offset": self.face_neutral_offset,
            },
            "text": {"temperature": self.text_temperature, "head": self.text_head.to_json() if self.text_head else None},
            "metrics": self.metrics,
        }

    @classmethod
    def from_json(cls, d: dict) -> "Calibration":
        if d.get("schema") != SCHEMA_VERSION:
            raise ValueError(f"unsupported calibration schema {d.get('schema')!r}")
        face, text = d.get("face", {}), d.get("text", {})
        temps = {k: float(v) for k, v in face.get("temperature", {}).items()}
        weights = {k: float(v) for k, v in face.get("weights", {}).items()}
        no = face.get("neutral_offset")
        if no is not None and not (0.0 <= float(no) <= 10.0):
            raise ValueError("calibration has out-of-range neutral offset")
        if any(not (0.05 <= t <= 50) for t in temps.values()) or any(w < 0 for w in weights.values()):
            raise ValueError("calibration has out-of-range temperature or weight")
        tt = float(text.get("temperature", 1.0))
        if not (0.05 <= tt <= 50):
            raise ValueError("calibration has out-of-range text temperature")
        return cls(
            face_temperature=temps,
            face_weights=weights,
            face_head=Head.from_json(face.get("head"), 7),
            face_neutral_offset=(None if face.get("neutral_offset") is None else float(face["neutral_offset"])),
            text_temperature=tt,
            text_head=Head.from_json(text.get("head"), 3),
            metrics=d.get("metrics", {}),
            created=d.get("created"),
        )

    @classmethod
    def load(cls, path: Path) -> "Calibration":
        """Missing file -> defaults (unvalidated). A present but corrupt file raises, so a bad deploy is loud."""
        path = Path(path)
        if not path.exists():
            return cls()
        return cls.from_json(json.loads(path.read_text(encoding="utf-8")))

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_json(), indent=2), encoding="utf-8")
        tmp.replace(path)
