"""Merge the zips produced by frontend/public/collect.html into one dataset, split by PERSON into train/test.

    python scripts/merge_collections.py contrib/*.zip --out eval/ [--check] [--test-fraction 0.3]

Writes  eval/images/*.jpg, eval/all.csv, eval/train.csv, eval/test.csv, eval/consents/*.txt  and prints a summary.
Then:   python scripts/fit_calibration.py --faces-csv eval/train.csv
        python scripts/evaluate_models.py  --faces-csv eval/test.csv --min-people 30 ...

Zips come from other people, so they are treated as untrusted: only images/*.jpg, labels.csv and consent.txt are read,
names are validated (no path tricks), sizes are capped, JPEGs must decode, labels must be happy|neutral|sad.
--check runs the server's own face detector and drops photos with no usable face (and reports why).
Every contributor needs a consent.txt; people without one are excluded.
"""
import argparse
import csv
import hashlib
import io
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

from app_path import add_backend_to_path  # noqa: F401

import cv2
import numpy as np

LABELS = {"happy", "neutral", "sad"}
NAME_RE = re.compile(r"^images/([0-9a-f]{8})__(happy|neutral|sad)_\d{3}\.jpg$")
MAX_IMG, MAX_IMAGES_PER_ZIP, MAX_CSV = 400_000, 2000, 2_000_000
SAFE = re.compile(r"[^A-Za-z0-9_-]")


def read_zip(path: Path, rows: list, consents: dict, skipped: Counter):
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        skipped[f"{path.name}: not a valid zip"] += 1
        return
    with zf:
        names = {i.filename: i for i in zf.infolist()}
        if "labels.csv" not in names or "consent.txt" not in names:
            skipped[f"{path.name}: missing labels.csv or consent.txt"] += 1
            return
        if names["labels.csv"].file_size > MAX_CSV or sum(1 for n in names if n.startswith("images/")) > MAX_IMAGES_PER_ZIP:
            skipped[f"{path.name}: too large"] += 1
            return
        consent = zf.read("consent.txt")[:5000].decode("utf-8", "replace")
        if "agreed_at:" not in consent or "person_id:" not in consent:
            skipped[f"{path.name}: consent.txt incomplete"] += 1
            return
        pid_c = re.search(r"person_id:\s*([0-9a-f]{8})", consent)
        for r in csv.DictReader(io.StringIO(zf.read("labels.csv").decode("utf-8", "replace"))):
            name, label = (r.get("path") or "").strip(), (r.get("label") or "").strip()
            m = NAME_RE.match(name)  # strict allow-list: also blocks absolute paths and ../
            if not m or m.group(2) != label or label not in LABELS or name not in names:
                skipped[f"{path.name}: bad row {name[:40]!r}"] += 1
                continue
            info = names[name]
            if info.file_size > MAX_IMG:
                skipped["image too large"] += 1
                continue
            person = m.group(1)
            if not pid_c or pid_c.group(1) != person:
                skipped[f"{path.name}: person id does not match consent"] += 1
                continue
            img = cv2.imdecode(np.frombuffer(zf.read(name), np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                skipped["undecodable image"] += 1
                continue
            rows.append({"person": person, "label": label, "group": SAFE.sub("", r.get("group", ""))[:32], "lighting": SAFE.sub("", r.get("lighting", ""))[:16],
                         "img": img, "src": f"{path.name}:{name}"})
        consents[pid_c.group(1)] = consent


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zips", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true", help="drop photos where the face detector finds no usable face")
    ap.add_argument("--test-fraction", type=float, default=0.3)
    args = ap.parse_args()

    rows, consents, skipped = [], {}, Counter()
    for z in args.zips:
        read_zip(z, rows, consents, skipped)

    if args.check and rows:
        from _evalkit import make_engine

        e = make_engine(face_backend="auto", text_backend="skip")
        e.load()
        kept = []
        for r in rows:
            raw, reason = e.face_logits(e.downscale(r["img"]))
            if raw is None and reason in ("no_face", "too_small"):
                skipped[f"face check: {reason}"] += 1
                continue
            r["quality_warning"] = (raw or {}).get("warning") or reason
            kept.append(r)
        rows = kept

    if not rows:
        print("no usable photos found")
        for k, v in skipped.items():
            print(" skipped", v, k)
        sys.exit(1)

    # split by person: a stable hash, so adding more contributors later never moves existing people between sets
    def is_test(person: str) -> bool:
        return int(hashlib.sha256(person.encode()).hexdigest(), 16) % 1000 < args.test_fraction * 1000

    (args.out / "images").mkdir(parents=True, exist_ok=True)
    (args.out / "consents").mkdir(exist_ok=True)
    for pid, text in consents.items():
        (args.out / "consents" / f"{pid}.txt").write_text(text, encoding="utf-8")
    counters, out = Counter(), {"all": [], "train": [], "test": []}
    for r in rows:
        counters[(r["person"], r["label"])] += 1
        rel = f"images/{r['person']}__{r['label']}_{counters[(r['person'], r['label'])]:03d}.jpg"
        cv2.imwrite(str(args.out / rel), r["img"], [cv2.IMWRITE_JPEG_QUALITY, 95])  # re-encoded from decoded pixels: no foreign bytes kept
        line = {"path": rel, "label": r["label"], "person": r["person"], "group": r["group"] or r["lighting"]}
        out["all"].append(line)
        out["test" if is_test(r["person"]) else "train"].append(line)
    for name, lines in out.items():
        with (args.out / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["path", "label", "person", "group"])
            w.writeheader()
            w.writerows(lines)

    print(f"\n{len(rows)} photos, {len(consents)} people -> {args.out}")
    for name in ("train", "test"):
        L = out[name]
        print(f"  {name}: {len(L)} photos, {len({x['person'] for x in L})} people, per class {dict(Counter(x['label'] for x in L))}, groups {dict(Counter(x['group'] for x in L))}")
    for k, v in skipped.items():
        print(f"  skipped {v}: {k}")
    warn = []
    if len(consents) < 30:
        warn.append(f"only {len(consents)} people (aim for 30+): results will be noisy")
    if len(out["test"]) < 100:
        warn.append("test set under 100 photos: gate numbers will be unreliable")
    for lab in LABELS:
        if sum(1 for x in out["all"] if x["label"] == lab) < 100:
            warn.append(f"fewer than 100 '{lab}' photos")
    for w_ in warn:
        print("  WARNING:", w_)


if __name__ == "__main__":
    main()
