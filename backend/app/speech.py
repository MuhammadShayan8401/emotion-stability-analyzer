"""Speech-pace and filler-word statistics. The browser transcribes locally and sends only counts; we never see the words."""

FILLERS = ("um", "uh", "like", "you know", "basically", "actually", "literally", "sort of", "kind of", "i mean")
MAX_COUNT = 500


def clean_fillers(raw: dict[str, int]) -> dict[str, int]:
    out = {}
    for k, v in raw.items():
        k = k.strip().lower()
        if k in FILLERS and isinstance(v, int) and v > 0:
            out[k] = min(v, MAX_COUNT)
    return out


def speech_summary(words, speech_seconds, fillers) -> dict | None:
    if not words or not speech_seconds:
        return None
    wpm = round(words / (speech_seconds / 60)) if speech_seconds >= 10 else None
    total = sum((fillers or {}).values())
    return {
        "words": words,
        "speech_seconds": round(speech_seconds),
        "wpm": wpm,
        "fillers": fillers or {},
        "filler_total": total,
        "filler_per_100_words": round(100 * total / words, 1),
    }
