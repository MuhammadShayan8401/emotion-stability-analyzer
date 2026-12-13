"""Fit calibration on YOUR labelled data and write models/calibration.json. Needs scikit-learn (requirements-train.txt).

    python scripts/fit_calibration.py --faces-csv eval/labels.csv --text-tsv eval/text_train.tsv
    python scripts/fit_calibration.py --faces eval_faces            # folder layout, files named <person>__n.jpg

What it learns (see app/ml/calibration.py):  face: a temperature per model, ensemble weights, and an optional 3-class
head;  text: an optional 3-class head.  Nothing is trusted blindly:
  * every number you see is OUT-OF-FOLD: the model is fitted on some people and scored on people it never saw (5 folds
    grouped by person), then compared with the uncalibrated defaults;
  * the head is only kept if it beats the plain calibrated group-sum by --min-gain macro-F1 AND does not worsen log-loss;
  * it refuses to write with too little data (--min-images / --min-people) unless --force, because a calibration fitted
    on a handful of people is worse than none.
The held-out metrics are stored in calibration.json, which is what lets /api/models say "validated".
Do not reuse this data as your final test set: keep a separate set for evaluate_models.py.
"""
import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
from _evalkit import (CLASSES3, FACE7, FACE_GROUPS, Calibration, collect_face, collect_text, face_probs, fit_head, fit_temperature,  # noqa: E402
                      load_face_items, load_text_items, make_engine, scores)

from app.ml.calibration import Head, softmax  # noqa: E402
from app.ml.engine import _fold_hse  # noqa: E402


def _p7(model: str):
    def f(logits: np.ndarray, t: float) -> np.ndarray:
        out = np.array([softmax(row, t) for row in logits])
        return np.array([_fold_hse(r) for r in out]) if model == "hse" else out
    return f


def _fit_face(data: dict) -> Calibration:
    """Fit everything on the given arrays (no evaluation here)."""
    y, persons, logits = data["y"], data["person"], data["logits"]
    cal = Calibration()
    for k, lg in logits.items():
        cal.face_temperature[k] = fit_temperature(lg, y, _p7(k))
    models = list(logits)
    if len(models) == 2:  # weight of the first model, grid search on log-loss
        a, b = models
        pa, pb = _p7(a)(logits[a], cal.face_temperature[a]), _p7(b)(logits[b], cal.face_temperature[b])
        best = (1e9, 0.5)
        for w in np.arange(0.0, 1.01, 0.1):
            p7 = w * pa + (1 - w) * pb
            idx = [[FACE7.index(x) for x in FACE_GROUPS[g]] for g in CLASSES3]
            p3 = np.stack([p7[:, i].sum(1) for i in idx], 1)
            nll = -np.mean(np.log(np.clip(p3[np.arange(len(y)), y], 1e-9, 1)))
            best = min(best, (nll, float(w)))
        cal.face_weights = {a: round(best[1], 2), b: round(1 - best[1], 2)}
    return cal


def _subset(data: dict, idx: np.ndarray) -> dict:
    return {**data, "y": data["y"][idx], "person": data["person"][idx], "logits": {k: v[idx] for k, v in data["logits"].items()}}


def _score_with(data: dict, cal: Calibration, idx: np.ndarray) -> np.ndarray:
    return face_probs(_subset(data, idx), list(data["logits"]), cal)[1]


def fit_face(items: list[dict], tta: bool, min_gain: float, n_folds: int = 5):
    from sklearn.model_selection import GroupKFold

    data = collect_face(items, backend="auto", tta=tta)
    y, persons = data["y"], data["person"]
    n_people = len(set(persons))
    print(f"faces: {len(y)}/{data['total']} usable ({data['skipped']}), {n_people} people, models: {list(data['logits'])}")
    if len(set(y)) < 3:
        raise SystemExit("need examples of all three classes")
    k = min(n_folds, n_people)
    if k < 2:
        raise SystemExit("need at least 2 different people to measure held-out performance")
    oof = {"default": np.zeros((len(y), 3)), "temp_only": np.zeros((len(y), 3)), "head": np.zeros((len(y), 3))}
    for tr, te in GroupKFold(n_splits=k).split(np.zeros(len(y)), y, persons):
        cal = _fit_face(_subset(data, tr))
        oof["default"][te] = _score_with(data, Calibration(), te)
        oof["temp_only"][te] = _score_with(data, cal, te)
        try:
            p7_tr, _ = _p7_all(data, cal, tr)
            W, b, _ = fit_head(p7_tr, y[tr], persons[tr])
            cal.face_head = Head(W, b)
        except ValueError:  # a fold's training people lack a class: that fold simply has no head
            pass
        oof["head"][te] = _score_with(data, cal, te)
    res = {name: scores(y, P) for name, P in oof.items()}
    for name, m in res.items():
        print(f"  held-out {name:9s} macro-F1 {m['macro_f1']:.3f}  bal-acc {m['balanced_accuracy']:.3f}  log-loss {m['log_loss']:.3f}  ECE {m['ece']:.3f}  recall {m['recall']}")
    use_head = res["head"]["macro_f1"] >= res["temp_only"]["macro_f1"] + min_gain and res["head"]["log_loss"] <= res["temp_only"]["log_loss"]
    chosen = "head" if use_head else "temp_only"
    if res[chosen]["macro_f1"] < res["default"]["macro_f1"] and res[chosen]["log_loss"] >= res["default"]["log_loss"]:
        print("  WARNING: calibration does not beat the uncalibrated defaults on held-out people; check your labels and data size")
    final = _fit_face(data)
    if use_head:
        p7_all, _ = _p7_all(data, final, np.arange(len(y)))
        W, b, _ = fit_head(p7_all, y, persons)
        final.face_head = Head(W, b)
    print(f"  -> chosen: {'3-class head' if use_head else 'temperatures + weights only (head did not clear the bar)'}; temps {final.face_temperature} weights {final.face_weights}")
    metrics = {"n": int(len(y)), "people": int(n_people), "folds": int(k), "chosen": chosen, "held_out": res[chosen], "held_out_defaults": res["default"],
               "skipped": data["skipped"], "models": list(data["logits"])}
    return final, metrics


def _p7_all(data: dict, cal: Calibration, idx: np.ndarray):
    """(P7, P3) with this calibration's temperatures and weights but NO head: the head's own input features."""
    return face_probs(_subset(data, idx), list(data["logits"]), Calibration(face_temperature=cal.face_temperature, face_weights=cal.face_weights))


def fit_text(items: list[dict], min_gain: float, n_folds: int = 5):
    from sklearn.model_selection import StratifiedKFold

    data = collect_text(items)
    y, P = data["y"], data["P"]
    print(f"text: {len(y)}/{data['total']} usable ({data['skipped']})")
    if len(set(y)) < 3:
        raise SystemExit("need examples of all three classes")
    oof = np.zeros_like(P)
    for tr, te in StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=0).split(P, y):
        W, b, _ = fit_head(P[tr], y[tr], np.array([str(i) for i in tr]))
        h = Head(W, b)
        oof[te] = np.array([h(r) for r in P[te]])
    base, head = scores(y, P), scores(y, oof)
    print(f"  held-out default macro-F1 {base['macro_f1']:.3f} log-loss {base['log_loss']:.3f} | head macro-F1 {head['macro_f1']:.3f} log-loss {head['log_loss']:.3f}")
    use = head["macro_f1"] >= base["macro_f1"] + min_gain and head["log_loss"] <= base["log_loss"]
    W = b = None
    if use:
        W, b, _ = fit_head(P, y, np.array([str(i) for i in range(len(y))]))
    print("  -> text head", "kept" if use else "not kept (did not clear the bar)")
    return (Head(W, b) if use else None), {"n": int(len(y)), "chosen": "head" if use else "default", "held_out": head if use else base, "held_out_defaults": base, "skipped": data["skipped"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--faces")
    ap.add_argument("--faces-csv")
    ap.add_argument("--text-tsv")
    ap.add_argument("--no-tta", action="store_true")
    ap.add_argument("--min-gain", type=float, default=0.015, help="macro-F1 a head must add before it is kept")
    ap.add_argument("--min-images", type=int, default=300)
    ap.add_argument("--min-people", type=int, default=30)
    ap.add_argument("--force", action="store_true", help="write even with too little data (NOT recommended)")
    ap.add_argument("--out", help="calibration file (default: models/calibration.json)")
    args = ap.parse_args()
    if not (args.faces or args.faces_csv or args.text_tsv):
        ap.error("give --faces / --faces-csv and/or --text-tsv")

    probe = make_engine(face_backend="skip", text_backend="skip")
    out = Path(args.out) if args.out else probe.s.models_dir / probe.s.calibration_file
    cal = Calibration.load(out)  # keep the half we are not refitting

    if args.faces or args.faces_csv:
        items = load_face_items(Path(args.faces) if args.faces else None, Path(args.faces_csv) if args.faces_csv else None)
        people = len({i["person"] for i in items})
        if (len(items) < args.min_images or people < args.min_people) and not args.force:
            raise SystemExit(f"too little face data to calibrate safely ({len(items)} images, {people} people; need {args.min_images}/{args.min_people}). Use --force to override.")
        fitted, m = fit_face(items, not args.no_tta, args.min_gain)
        cal.face_temperature, cal.face_weights, cal.face_head = fitted.face_temperature, fitted.face_weights, fitted.face_head
        cal.metrics["face"] = m
    if args.text_tsv:
        items = load_text_items(Path(args.text_tsv))
        if len(items) < args.min_images and not args.force:
            raise SystemExit(f"too little text data to calibrate safely ({len(items)} examples; need {args.min_images}). Use --force to override.")
        head, m = fit_text(items, args.min_gain)
        cal.text_head = head
        cal.metrics["text"] = m
    cal.created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cal.save(out)
    print("\nwrote", out, "(contains numbers only: no images, no text)")


if __name__ == "__main__":
    main()
