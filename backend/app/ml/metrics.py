"""Tiny in-process model metrics (no extra dependency). Per worker; the app runs one worker, so this is the whole picture.

/api/models/metrics exposes it. If you add Prometheus later, call the same observe_* functions."""
import threading
from collections import Counter, deque

_lock = threading.Lock()
_lat = deque(maxlen=500)  # seconds per processed frame
_outcomes: Counter = Counter()  # "ok" or the skip reason


def observe_frame(seconds: float, ok: bool, reason: str | None):
    """ok + reason = a label was shown but with a quality warning (recorded as "warn:<reason>")."""
    with _lock:
        _lat.append(seconds)
        _outcomes[("warn:" + reason if reason else "ok") if ok else (reason or "unknown")] += 1


def snapshot() -> dict:
    with _lock:
        lat = sorted(_lat)
        total = sum(_outcomes.values())
        pct = lambda q: round(lat[min(len(lat) - 1, int(q * len(lat)))] * 1000, 1) if lat else None
        return {
            "frames": total,
            "latency_ms": {"p50": pct(0.5), "p95": pct(0.95), "max": round(lat[-1] * 1000, 1) if lat else None},
            "outcomes": dict(_outcomes),
            "usable_rate": round(sum(v for k, v in _outcomes.items() if k == "ok" or k.startswith("warn:")) / total, 3) if total else None,
        }
