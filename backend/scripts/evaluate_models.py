"""Measure the models on YOUR labelled data and enforce a release gate.

    python scripts/evaluate_models.py --faces eval_faces
    python scripts/evaluate_models.py --faces-csv eval/labels.csv --text-tsv eval/text_test.tsv --out reports/eval.json \
        --min-macro-f1 0.60 --min-class-recall 0.40 --max-ece 0.12 --max-skip 0.30 --max-group-gap 0.15 --min-people 30

Reports per backend (hse / zoo / ensemble, plus legacy if TensorFlow is installed): accuracy, balanced accuracy,
macro-F1 with a person-level 95% interval, per-class recall/precision, log-loss, Brier, calibration error (ECE),
confusion matrix, skipped-frame rate by reason and (if the CSV has a `group` column) per-group macro-F1 and the gap.
The shipped calibration.json is applied, so this measures what users get. Use --raw to see the uncalibrated numbers.

Exit code 1 if any gate fails, so CI / the release checklist can block a bad model. With no gate flags it only reports.
Never evaluate on data you fitted calibration on: fit_calibration.py reports its own held-out (out-of-fold) numbers.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
from _evalkit import (CLASSES3, Calibration, bootstrap_ci, collect_face, collect_text, face_probs, load_face_items, load_text_items,  # noqa: E402
                      scores, subgroup_report)


def eval_faces(args) -> tuple[dict, list[str]]:
    items = load_face_items(Path(args.faces) if args.faces else None, Path(args.faces_csv) if args.faces_csv else None)
    data = collect_face(items, backend="auto", tta=not args.no_tta)
    e = data["engine"]
    cal = Calibration() if args.raw else e.cal
    n, total = len(data["y"]), data["total"]
    skip_rate = 1 - n / total
    people = len(set(data["person"]))
    print(f"\nFACES: {n}/{total} usable ({skip_rate:.0%} skipped: {data['skipped']}), {people} people, calibration: "
          f"{'RAW defaults' if args.raw else ('fitted' if e.cal.validated or e.cal.face_temperature else 'defaults (none fitted)')}")
    report = {"n": n, "total": total, "skipped": data["skipped"], "skip_rate": round(skip_rate, 4), "people": people, "backends": {}}
    variants = {k: [k] for k in data["logits"]}
    if len(data["logits"]) > 1:
        variants["ensemble"] = list(data["logits"])
    failures = []
    for name, models in variants.items():
        _, P = face_probs(data, models, cal)
        m = scores(data["y"], P)
        m["macro_f1_ci95_people"] = bootstrap_ci(data["y"], P, data["person"])
        sg = subgroup_report(data["y"], P, data["group"])
        if sg["groups"]:
            m["subgroups"] = sg
        report["backends"][name] = m
        print(f"\n== {name}: acc {m['accuracy']:.3f}  bal-acc {m['balanced_accuracy']:.3f}  macro-F1 {m['macro_f1']:.3f} "
              f"(95% CI {m['macro_f1_ci95_people'][0]:.2f}-{m['macro_f1_ci95_people'][1]:.2f})  log-loss {m['log_loss']:.3f}  ECE {m['ece']:.3f}")
        print("   recall", m["recall"], " precision", m["precision"])
        print("   confusion (rows=true, cols=pred)", CLASSES3, "\n  ", "\n   ".join(str(r) for r in m["confusion"]))
        if sg["groups"]:
            print("   per group macro-F1:", {g: v["macro_f1"] for g, v in sg["groups"].items()}, "gap", sg["gap"])
    # the gate applies to the backend the server would actually use
    live = "ensemble" if "ensemble" in variants else next(iter(variants))
    m = report["backends"][live]
    report["gated_backend"] = live
    if args.min_people and people < args.min_people:
        failures.append(f"only {people} people in the test set (< {args.min_people}): numbers are not trustworthy")
    if args.min_macro_f1 is not None and m["macro_f1"] < args.min_macro_f1:
        failures.append(f"{live} macro-F1 {m['macro_f1']:.3f} < {args.min_macro_f1}")
    if args.min_class_recall is not None:
        for c, r in m["recall"].items():
            if r < args.min_class_recall:
                failures.append(f"{live} recall for {c} {r:.3f} < {args.min_class_recall}")
    if args.max_ece is not None and m["ece"] > args.max_ece:
        failures.append(f"{live} ECE {m['ece']:.3f} > {args.max_ece} (confidence not calibrated)")
    if args.max_skip is not None and skip_rate > args.max_skip:
        failures.append(f"{skip_rate:.0%} of images skipped by detector/quality gate > {args.max_skip:.0%}")
    gap = m.get("subgroups", {}).get("gap")
    if args.max_group_gap is not None:
        if gap is None:
            failures.append("--max-group-gap set but the CSV has no `group` column with >= 2 groups of 20+ images")
        elif gap > args.max_group_gap:
            failures.append(f"subgroup macro-F1 gap {gap:.3f} > {args.max_group_gap}")
    return report, failures


def eval_text(args) -> tuple[dict, list[str]]:
    data = collect_text(load_text_items(Path(args.text_tsv)))
    n, total = len(data["y"]), data["total"]
    m = scores(data["y"], data["P"])
    m["macro_f1_ci95_people"] = bootstrap_ci(data["y"], data["P"], data["person"])
    print(f"\nTEXT ({data['engine'].text_backend}): {n}/{total} scored, skipped as unsupported language: {data['skipped']}")
    print(f"   acc {m['accuracy']:.3f}  bal-acc {m['balanced_accuracy']:.3f}  macro-F1 {m['macro_f1']:.3f}  log-loss {m['log_loss']:.3f}  ECE {m['ece']:.3f}")
    print("   recall", m["recall"], "\n   confusion", m["confusion"])
    failures = []
    if args.min_text_macro_f1 is not None and m["macro_f1"] < args.min_text_macro_f1:
        failures.append(f"text macro-F1 {m['macro_f1']:.3f} < {args.min_text_macro_f1}")
    return {"n": n, "total": total, "skipped": data["skipped"], "backend": data["engine"].text_backend, **m}, failures


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--faces", help="folder with happy/ neutral/ sad/ subfolders")
    ap.add_argument("--faces-csv", help="CSV path,label[,person,group]")
    ap.add_argument("--text-tsv", help="TSV text<TAB>label")
    ap.add_argument("--out", help="write the JSON report here")
    ap.add_argument("--raw", action="store_true", help="ignore calibration.json (defaults only)")
    ap.add_argument("--no-tta", action="store_true", help="disable mirror averaging")
    ap.add_argument("--min-macro-f1", type=float)
    ap.add_argument("--min-class-recall", type=float)
    ap.add_argument("--max-ece", type=float)
    ap.add_argument("--max-skip", type=float)
    ap.add_argument("--max-group-gap", type=float)
    ap.add_argument("--min-people", type=int)
    ap.add_argument("--min-text-macro-f1", type=float)
    args = ap.parse_args()
    if not (args.faces or args.faces_csv or args.text_tsv):
        ap.error("give --faces / --faces-csv and/or --text-tsv")

    report, failures = {"created": datetime.now(timezone.utc).isoformat(timespec="seconds")}, []
    if args.faces or args.faces_csv:
        report["face"], f = eval_faces(args)
        failures += f
    if args.text_tsv:
        report["text"], f = eval_text(args)
        failures += f
    report["gate"] = {"passed": not failures, "failures": failures}
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(report, indent=2))
        print("\nreport written to", args.out)
    print("\nGATE:", "PASSED" if not failures else "FAILED\n  - " + "\n  - ".join(failures))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
