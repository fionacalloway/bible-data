"""Source parsers: one module per input format, all yielding (book_id, chapter, verses)."""

import os

from . import gateway_jsonl, frontend_gz

PARSERS = {
    ".jsonl": gateway_jsonl,
    ".json.gz": frontend_gz,
}


def parse_path(path):
    """Yield (book_id, chapter_number, [(verse_no, text), ...]) from one file."""
    for suffix, mod in PARSERS.items():
        if path.lower().endswith(suffix):
            return list(mod.iter_chapters(path))
    raise ValueError("no parser for %s (supported: %s)" % (path, ", ".join(PARSERS)))


def collect(src_dir):
    """Return {source_filename: [(book_id, chapter, verses)]} for known formats."""
    result = {}
    for name in sorted(os.listdir(src_dir)):
        path = os.path.join(src_dir, name)
        if not os.path.isfile(path):
            continue
        for suffix in PARSERS:
            if name.lower().endswith(suffix):
                result[name] = parse_path(path)
                break
    return result
