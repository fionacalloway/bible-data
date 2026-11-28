"""Parser: frontend .json.gz bundles.

Shape:
    {"books": [{"name": "Genesis", "chapters": {"1": [[1, "text"], ...]}}]}
"""

import gzip
import json




def iter_chapters(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        doc = json.load(fh)
    for book in doc.get("books", []):
        book_name = book["name"]
        chapters = book.get("chapters", {})
        for key in sorted(chapters, key=lambda k: int(k)):
            pairs = chapters[key]
            verses = [{"verse": p[0], "text": p[1]} for p in pairs]
            yield book_name, int(key), verses
