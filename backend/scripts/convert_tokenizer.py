"""One-off: convert the legacy tokenizer.pkl to JSON so the server never unpickles files.

Run once, on a file you trust (it is your own training output):
    python scripts/convert_tokenizer.py models/text_model/tokenizer.pkl models/text_model/tokenizer.json
"""
import pickle
import sys

src, dst = sys.argv[1], sys.argv[2]
with open(src, "rb") as f:
    tok = pickle.load(f)  # noqa: S301 - trusted, own file
with open(dst, "w", encoding="utf-8") as f:
    f.write(tok.to_json())
print("wrote", dst, "vocab:", len(tok.word_index), "num_words:", tok.num_words)
