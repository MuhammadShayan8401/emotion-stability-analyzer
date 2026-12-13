"""Download the pretrained models into backend/models, verified against app/ml/manifest.json (idempotent).

    python scripts/download_models.py             # fetch everything, verify pinned hashes
    python scripts/download_models.py --face      # face models only (GitHub, small)
    python scripts/download_models.py --verify    # no network: check files already on disk
    python scripts/download_models.py --lock      # also write models/models.lock.json with the sha256 of every file
                                                  # (do this once, review, then copy the hashes into manifest.json)
    python scripts/download_models.py --strict    # exit 1 unless every wanted file is present AND hash-pinned AND matching
                                                  # (the Dockerfile uses this so a bad image can never ship)

Safety: files are written to a temp name, size/hash checked, then renamed, so a cut-off download never leaves a
half file that the app would try to load. A hash mismatch deletes the file and fails.
Sources and licences are in the manifest (check the training-data terms too, see README).
"""
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
MANIFEST = json.loads((ROOT / "app" / "ml" / "manifest.json").read_text(encoding="utf-8"))["models"]
FACE_KEYS = ["yunet", "hse", "fer"]
TEXT_KEYS = ["text_model", "text_tok", "text_cfg"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check(key: str, strict: bool) -> tuple[bool, str]:
    """(ok, message) for a file that exists on disk."""
    m, dest = MANIFEST[key], MODELS / MANIFEST[key]["path"]
    got = sha256(dest)
    if m.get("sha256"):
        if got != m["sha256"]:
            return False, f"HASH MISMATCH {key}: expected {m['sha256'][:12]}..., got {got[:12]}..."
        return True, f"ok (verified) {key} sha256 {got[:12]}"
    if strict:
        return False, f"UNPINNED {key}: manifest has no sha256 (run --lock, review, then pin it). Found {got}"
    return True, f"ok (unpinned) {key} sha256 {got}"


def fetch(key: str, strict: bool, retries: int = 3) -> bool:
    m, dest = MANIFEST[key], MODELS / MANIFEST[key]["path"]
    if dest.exists() and dest.stat().st_size > 0:
        ok, msg = check(key, strict)
        if ok or "MISMATCH" not in msg:
            print(msg)
            return ok
        print(msg, "- re-downloading")
        dest.unlink()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(m["url"], headers={"User-Agent": "poise-model-fetch/1"})
            with urllib.request.urlopen(req, timeout=60) as r, tmp.open("wb") as out:
                while chunk := r.read(1 << 20):
                    out.write(chunk)
            if tmp.stat().st_size == 0:
                raise IOError("empty download")
            tmp.replace(dest)
            break
        except Exception as e:  # network blocked, file moved, ...
            tmp.unlink(missing_ok=True)
            print(f"attempt {attempt}/{retries} failed for {key}: {e}")
            if attempt == retries:
                print("FAILED", key)
                return False
            time.sleep(2 * attempt)
    ok, msg = check(key, strict)
    print("downloaded", msg)
    if not ok:
        dest.unlink(missing_ok=True)  # never leave a file that failed verification
    return ok


if __name__ == "__main__":
    args = set(sys.argv[1:])
    strict = "--strict" in args
    keys = FACE_KEYS if "--face" in args else FACE_KEYS + TEXT_KEYS
    if "--verify" in args:
        results = []
        for k in keys:
            if (MODELS / MANIFEST[k]["path"]).exists():
                results.append(check(k, strict))
            else:
                results.append((not MANIFEST[k].get("required") and not strict, f"missing {k}"))
        for _, msg in results:
            print(msg)
        sys.exit(0 if all(ok for ok, _ in results) else 1)

    results = {k: fetch(k, strict) for k in keys}
    if "--lock" in args:
        lock = {k: {"path": MANIFEST[k]["path"], "sha256": sha256(MODELS / MANIFEST[k]["path"]), "bytes": (MODELS / MANIFEST[k]["path"]).stat().st_size}
                for k in keys if (MODELS / MANIFEST[k]["path"]).exists()}
        (MODELS / "models.lock.json").write_text(json.dumps(lock, indent=2))
        print("wrote models/models.lock.json - review it, then pin these hashes in app/ml/manifest.json")
    failed = [k for k, ok in results.items() if not ok]
    if strict:
        # strict = the image must contain a complete, pinned, verified set
        sys.exit(1 if failed else 0)
    # non-strict: only the detector is mandatory; the rest degrade gracefully to other backends
    sys.exit(1 if any(MANIFEST[k].get("required") for k in failed) else 0)
