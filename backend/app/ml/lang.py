"""Cheap, dependency-free guard for the English-only text model.

The GoEmotions model was trained on English Reddit comments. Feeding it Urdu script, Roman Urdu or other languages
returns confident nonsense, so we detect the clear cases and refuse instead. This is deliberately conservative: it
only rejects when there is positive evidence of another language, so short or unusual English still goes through.
"""
import re
import unicodedata

# Function words that are rare in English but very common in Roman Urdu / Hindi and a few European languages.
_FOREIGN = set("""
hai hain nahi nahin nhi mujhe mujhko tumhe aap kya kyun kyu lekin magar yeh woh wo abhi bohat bohot bahut acha accha achha
theek thik yaar kuch sab phir mera meri mere apna apni hoon hun tha thi thay raha rahi rahe karna karo kar
mein mai hoga hogi toh bhi aur ka ki ke ko ho se liye
el la los las una que y es en de por para con pero muy estoy tengo
le la les une des est pas je suis mais tres avec pour
der die das und ist nicht ich bin ein eine mit aber sehr
""".split())
_FOREIGN_RE = re.compile(r"[a-zA-Z']+")


def _non_latin_ratio(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    non_latin = sum(1 for ch in letters if "LATIN" not in unicodedata.name(ch, ""))
    return non_latin / len(letters)


def check_supported(text: str) -> str | None:
    """None if the text looks like English (or is too short to tell); otherwise 'non_latin_script' or 'not_english'."""
    if _non_latin_ratio(text) > 0.3:
        return "non_latin_script"
    words = [w.lower() for w in _FOREIGN_RE.findall(text)]
    if len(words) >= 4:
        hits = sum(1 for w in words if w in _FOREIGN)
        if hits / len(words) >= 0.25:
            return "not_english"
    return None
