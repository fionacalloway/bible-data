"""Data model + normalization helpers shared by all sources and writers."""

import re
import unicodedata

from . import canon


def norm_key(name):
    """Normalize a book name for alias lookup: accents, case, spacing."""
    s = unicodedata.normalize("NFKD", str(name))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().strip()
    s = re.sub(r"^([123])\s*([a-z])", r"\1 \2", s)
    s = re.sub(r"\s+", " ", s)
    s = s.replace(".", "")
    return s


def build_alias_map():
    """Return normalized alias -> canonical book id."""
    alias = {}
    for bid, code, test, chapters, english in canon.BOOKS:
        alias[norm_key(english)] = bid
        alias[norm_key(code)] = bid
    for name, bid in canon.EXTRA_ALIASES.items():
        alias[norm_key(name)] = bid
    return alias


ALIASES = build_alias_map()


def resolve_book(name):
    key = norm_key(name)
    if key in ALIASES:
        return ALIASES[key]
    raise KeyError("unknown book name: %r (normalized %r)" % (name, key))


def display_names(language):
    """Localized 66 book names for output; falls back to English."""
    names = canon.LOCALIZED.get(language)
    if not names:
        return dict((b[0], b[4]) for b in canon.BOOKS)
    return dict((b[0], n) for b, n in zip(canon.BOOKS, names))

