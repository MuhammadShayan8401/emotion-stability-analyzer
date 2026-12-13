"""Turn the public GoEmotions dataset into the TSV files used by fit_calibration.py / evaluate_models.py.

    pip install -r requirements-train.txt
    python scripts/prepare_goemotions.py --out eval/          # writes eval/text_train.tsv and eval/text_test.tsv

Needs internet access to Hugging Face. Each example's 28 emotion labels are mapped to Happy / Neutral / Sad with the
same TEXT_GROUPS the server uses; examples whose labels fall in more than one group are dropped (ambiguous).
Caveats: these are Reddit comments labelled by crowd workers, so scores here are an optimistic proxy for your users'
check-ins. Fit on `train`, report on `test`, and still collect some real in-domain text before trusting the numbers.
"""
import argparse
from pathlib import Path

from app_path import add_backend_to_path  # noqa: F401  (puts backend/ on sys.path)

from app.ml.engine import TEXT_GROUPS  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="eval")
    ap.add_argument("--max", type=int, default=6000, help="cap per split")
    args = ap.parse_args()
    from datasets import load_dataset

    ds = load_dataset("google-research-datasets/go_emotions", "simplified")
    names = ds["train"].features["labels"].feature.names
    to_group = {n: g for g, ns in TEXT_GROUPS.items() for n in ns}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for split, fname in (("train", "text_train.tsv"), ("test", "text_test.tsv")):
        rows = []
        for r in ds[split]:
            groups = {to_group[names[i]] for i in r["labels"]}
            if len(groups) == 1:
                rows.append(f"{' '.join(r['text'].split())}\t{groups.pop().lower()}")
            if len(rows) >= args.max:
                break
        (out / fname).write_text("\n".join(rows), encoding="utf-8")
        print(f"{split}: {len(rows)} examples -> {out / fname}")


if __name__ == "__main__":
    main()
