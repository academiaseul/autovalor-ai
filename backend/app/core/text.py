import re
import unicodedata


def norm(s: str | None) -> str:
    """lowercase, strip accents, collapse non-alphanumerics to single spaces."""
    if not s:
        return ""
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9.]+", " ", s).strip()
