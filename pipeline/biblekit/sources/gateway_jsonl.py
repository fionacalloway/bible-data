"""Parser: per-chapter JSONL dumps from BibleGateway.

One line per chapter:
    {"version": "KJV", "book": "Genesis", "chapter": 2, "verses": [{"verse": 1, "text": "..."}]}
"""

import json
import re



WORD = re.compile(r"(\d+)")


def verse_number(value):
    """Coerce source verse labels to int; '13-14' style labels keep the first number."""
    if isinstance(value, int):
        return int(value)
    match = WORD.match(str(value).strip())
    if not match:
        return None
    return int(match.group(1))


def iter_chapters(path):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            yield obj["book"], int(obj["chapter"]), obj.get("verses", [])
