"""Shared helpers for evaluate_models.py and fit_calibration.py. Not part of the server (needs scikit-learn only for fitting).

Data layouts accepted
  faces : folder  eval_faces/{happy,neutral,sad}/<person>__<anything>.jpg     (prefix before "__" = person id)
          or CSV  path,label[,person,group]                                    (label: happy|neutral|sad)
  text  : TSV     <text><TAB><happy|neutral|sad>   one example per line

WHY person ids matter: frames of the same person are near-duplicates. If they land in both the fitting and the test
side, accuracy looks great and means nothing. Everything here splits and bootstraps by person.
"""
import csv
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.ml.calibration import Calibration  # noqa: E402
from app.ml.engine import CLASSES3, FACE7, FACE_GROUPS, EmotionEngine  # noqa: E402

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


# ---------------------------------------------------------------- loading
def load_face_items(root: Path | None, csv_path: Path | None) -> list[dict]:
    items = []
    if csv_path and not csv_path.exists():
        raise SystemExit(f"{csv_path} does not exist. Create it first: collect photos with frontend/public/collect.html, then run\n"
                         f"  python scripts/merge_collections.py <zips...> --out {csv_path.parent}   (writes train.csv and test.csv)")
    if root is not None and not root.is_dir():
        raise SystemExit(f"{root} is not a folder. Expected {root}/happy, {root}/neutral and {root}/sad with images in them.")
    if csv_path:
        base = csv_path.parent
        with csv_path.open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                lab = r["label"].strip().capitalize()
                if lab not in CLASSES3:
                    raise SystemExit(f"bad label {r['label']!r}: use happy / neutral / sad")
                p = Path(r["path"])
                p = p if p.is_absolute() else base / p
                items.append({"path": p, "y": CLASSES3.index(lab), "person": (r.get("person") or p.stem).strip(), "group": (r.get("group") or "").strip()})
    else:
        for ci, c in enumerate(CLASSES3):
            for p in sorted((root / c.lower()).glob("*")):
                if p.suffix.lower() in IMG_EXT:
                    items.append({"path": p, "y": ci, "person": p.stem.split("__")[0] if "__" in p.stem else p.stem, "group": ""})
    if not items:
        raise SystemExit("no labelled images found")
    if len({i["person"] for i in items}) == len(items) and len(items) > 20:
        print("WARNING: every image has its own person id. If several images show the same person, name files <person>__n.jpg "
              "(or add a person column), otherwise results are optimistic.")
    return items


def load_text_items(tsv: Path) -> list[dict]:
    items = []
    for i, line in enumerate(tsv.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        text, _, lab = line.rpartition("\t")
        lab = lab.strip().capitalize()
        if lab not in CLASSES3:
            raise SystemExit(f"line {i + 1}: bad label {lab!r}")
        items.append({"text": text, "y": CLASSES3.index(lab), "person": str(i), "group": ""})
    if not items:
        raise SystemExit("no text examples found")
    return items


# ---------------------------------------------------------------- collecting model outputs
def make_engine(**over) -> EmotionEngine:
    e = EmotionEngine()
    e.s = e.s.model_copy(update=over)
    return e


def collect_face(items: list[dict], backend: str = "auto", tta: bool = True) -> dict:
    """Run the SERVER's own face pipeline (same resize, detector, quality gate) on every image.
    Returns raw logits per model so temperatures/weights can be searched without re-running the networks."""
    e = make_engine(face_backend=backend, text_backend="skip", face_tta=tta)
    e.load()
    keep, logits, skipped = [], {}, Counter()
    for it in items:
        img = cv2.imread(str(it["path"]))
        if img is None:
            skipped["unreadable"] += 1
            continue
        raw, reason = e.face_logits(e.downscale(img))
        if raw is None:
            skipped[reason] += 1
            continue
        keep.append(it)
        for k, lg in raw["logits"].items():
            logits.setdefault(k, []).append(lg)
    return {
        "engine": e,
        "items": keep,
        "y": np.array([i["y"] for i in keep], dtype=int),
        "person": np.array([i["person"] for i in keep]),
        "group": np.array([i["group"] for i in keep]),
        "logits": {k: np.array(v) for k, v in logits.items()},
        "skipped": dict(skipped),
        "total": len(items),
    }


def face_probs(data: dict, models: list[str], cal: Calibration) -> tuple[np.ndarray, np.ndarray]:
    """(P7, P3) for every collected image using only `models`, exactly the server's combine step."""
    e = data["engine"]
    p7, p3 = [], []
    for i in range(len(data["y"])):
        d, p = e.from_logits({k: data["logits"][k][i] for k in models}, cal)
        p7.append(d)
        p3.append(p)
    return np.array(p7), np.array(p3)


def collect_text(items: list[dict]) -> dict:
    e = make_engine(face_backend="skip", text_backend="goemotions")
    e.load()
    e.cal = Calibration()  # raw model, no fitted head
    keep, P, skipped = [], [], Counter()
    from app.ml.engine import TextUnsupported

    for it in items:
        try:
            r = e.analyze_text(it["text"])
        except TextUnsupported as ex:
            skipped[ex.code] += 1
            continue
        keep.append(it)
        P.append([r.probs[c] for c in CLASSES3])
    return {"engine": e, "items": keep, "y": np.array([i["y"] for i in keep], dtype=int), "person": np.array([i["person"] for i in keep]),
            "group": np.array([i["group"] for i in keep]), "P": np.array(P), "skipped": dict(skipped), "total": len(items)}


# ---------------------------------------------------------------- metrics
def ece(y: np.ndarray, P: np.ndarray, bins: int = 10) -> float:
    conf, hit = P.max(1), (P.argmax(1) == y)
    edges, out = np.linspace(0, 1, bins + 1), 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            out += m.mean() * abs(hit[m].mean() - conf[m].mean())
    return float(out)


def macro_f1_from_pred(y: np.ndarray, pred: np.ndarray) -> float:
    f = []
    for c in range(3):
        tp = np.sum((pred == c) & (y == c))
        p, r = tp / max(np.sum(pred == c), 1), tp / max(np.sum(y == c), 1)
        f.append(2 * p * r / (p + r) if p + r else 0.0)
    return float(np.mean(f))


def scores(y: np.ndarray, P: np.ndarray) -> dict:
    pred = P.argmax(1)
    cm = np.zeros((3, 3), int)
    for a, b in zip(y, pred):
        cm[a, b] += 1
    rec = [cm[i, i] / max(cm[i].sum(), 1) for i in range(3)]
    prec = [cm[i, i] / max(cm[:, i].sum(), 1) for i in range(3)]
    f1 = [2 * p * r / (p + r) if p + r else 0.0 for p, r in zip(prec, rec)]
    Y = np.eye(3)[y]
    return {
        "n": int(len(y)),
        "accuracy": round(float(np.mean(pred == y)), 4),
        "balanced_accuracy": round(float(np.mean(rec)), 4),
        "macro_f1": round(float(np.mean(f1)), 4),
        "recall": dict(zip(CLASSES3, (round(float(x), 4) for x in rec))),
        "precision": dict(zip(CLASSES3, (round(float(x), 4) for x in prec))),
        "log_loss": round(float(-np.mean(np.log(np.clip(P[np.arange(len(y)), y], 1e-9, 1)))), 4),
        "brier": round(float(np.mean(np.sum((P - Y) ** 2, axis=1))), 4),
        "ece": round(ece(y, P), 4),
        "confusion": cm.tolist(),
    }


def bootstrap_ci(y: np.ndarray, P: np.ndarray, persons: np.ndarray, reps: int = 500, seed: int = 0) -> list[float]:
    """95% interval for macro-F1, resampling PEOPLE (not images). Wide interval = you need more people."""
    rng = np.random.default_rng(seed)
    uniq = np.unique(persons)
    idx_by = {u: np.where(persons == u)[0] for u in uniq}
    pred, vals = P.argmax(1), []
    for _ in range(reps):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        ii = np.concatenate([idx_by[u] for u in pick])
        vals.append(macro_f1_from_pred(y[ii], pred[ii]))
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def subgroup_report(y: np.ndarray, P: np.ndarray, groups: np.ndarray, min_n: int = 20) -> dict:
    """Macro-F1 per group label from the CSV `group` column (e.g. skin-tone band, age band, lighting). Gap = best - worst."""
    out = {}
    for g in sorted(set(groups) - {""}):
        m = groups == g
        if m.sum() >= min_n:
            out[g] = {"n": int(m.sum()), "macro_f1": round(macro_f1_from_pred(y[m], P[m].argmax(1)), 4)}
    vals = [v["macro_f1"] for v in out.values()]
    return {"groups": out, "gap": round(max(vals) - min(vals), 4) if len(vals) > 1 else None}


# ---------------------------------------------------------------- fitting (needs scikit-learn)
def fit_temperature(logits: np.ndarray, y: np.ndarray, to_p7, grid=None) -> float:
    """Temperature minimising 3-class log-loss for one model. to_p7(logits, T) -> (n,7) probabilities."""
    grid = grid if grid is not None else np.arange(0.5, 8.01, 0.25)
    idx = [[FACE7.index(k) for k in FACE_GROUPS[g]] for g in CLASSES3]
    best, best_t = 1e9, 1.0
    for t in grid:
        p7 = to_p7(logits, t)
        p3 = np.stack([p7[:, i].sum(1) for i in idx], 1)
        nll = -np.mean(np.log(np.clip(p3[np.arange(len(y)), y], 1e-9, 1)))
        if nll < best:
            best, best_t = nll, float(t)
    return best_t


def fit_head(P_feat: np.ndarray, y: np.ndarray, persons: np.ndarray, balanced: bool = True):
    """Multinomial logistic regression on log-probabilities. C picked by person-grouped inner CV. Returns (W, b, C)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold

    X = np.log(np.clip(P_feat, 1e-6, 1.0))
    cw = "balanced" if balanced else None
    n_groups = len(np.unique(persons))
    best_c, best_ll = 1.0, 1e9
    if n_groups >= 6:
        for C in (0.03, 0.1, 0.3, 1.0, 3.0):
            ll = []
            for tr, va in GroupKFold(n_splits=min(3, n_groups)).split(X, y, persons):
                if len(np.unique(y[tr])) < 3:
                    continue
                m = LogisticRegression(C=C, class_weight=cw, max_iter=2000).fit(X[tr], y[tr])
                pr = np.clip(m.predict_proba(X[va])[np.arange(len(va)), np.searchsorted(m.classes_, y[va])], 1e-9, 1)
                ll.append(-np.mean(np.log(pr)))
            if ll and np.mean(ll) < best_ll:
                best_c, best_ll = C, float(np.mean(ll))
    else:
        best_c = 0.3  # too few people to tune: stay strongly regularised
    m = LogisticRegression(C=best_c, class_weight=cw, max_iter=2000).fit(X, y)
    if list(m.classes_) != [0, 1, 2]:
        raise ValueError("every class (happy, neutral, sad) needs examples to fit a head")
    return m.coef_.copy(), m.intercept_.copy(), best_c
