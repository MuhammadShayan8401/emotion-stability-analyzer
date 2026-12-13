"""One-command diagnosis: "why is no emotion label showing?"

    python scripts/check_models.py                 # which backends would load, and any blocker (licence guard, missing files)
    python scripts/check_models.py --image me.jpg  # also run one photo through the exact server pipeline, stage by stage

Run it in the same environment as the server (same .env / ENV settings). It prints the cause in plain words.
"""
import argparse

from app_path import add_backend_to_path  # noqa: F401

import cv2

from app.config import get_settings
from app.ml.engine import FILES, EmotionUnavailable, engine


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image")
    args = ap.parse_args()
    s = get_settings()
    print(f"ENV={s.env}  models_dir={s.models_dir}  face_backend={s.face_backend}  quality_gate={s.quality_gate}  ack_model_licences={s.ack_model_licences}")
    for k, rel in FILES.items():
        print(f"  {'OK     ' if (s.models_dir / rel).exists() else 'MISSING'} {k:11s} {rel}")
    f, t = engine.choose()
    print(f"would use: face={f}  text={t}")
    try:
        engine.load()
    except EmotionUnavailable as e:
        print(f"\nBLOCKED ({e.code}): {e}")
        if e.code == "models_blocked":
            print("-> The production licence guard is on. Review the licences, then set ACK_MODEL_LICENCES=true (or ENV=development to test locally).")
        elif e.code == "models_missing":
            print("-> Run: python scripts/download_models.py")
        return
    print("models loaded:", engine.version_tag)
    if args.image:
        img = cv2.imread(args.image)
        if img is None:
            print("could not read", args.image)
            return
        res, reason = engine.analyze_frame(img)
        if res is None:
            print(f"no label: frame rejected -> {reason}")
        else:
            lab = engine.labels[int(res.probs.argmax())]
            print(f"label: {lab}  probs: {dict(zip(engine.labels, res.probs.round(3)))}  warning: {res.warning}  quality: { {k: round(v, 3) for k, v in res.quality.items()} }")


if __name__ == "__main__":
    main()
