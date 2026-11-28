#!/usr/bin/env python3
"""Bible dataset normalizer: source dumps -> Android-ready JSON contract.

Usage:
    python3 -m pipeline.biblekit.build --src data --out dist
    python3 -m pipeline.biblekit.build --src data --out dist --pretty --only kjv,esv

Contract: see SCHEMA.md (schema_version 1).
"""

import argparse
import collections
import datetime
import gzip
import hashlib
import io
import json
import os
import re

from . import canon
from .model import display_names, resolve_book
from .sources import frontend_gz, gateway_jsonl

SCHEMA_VERSION = 1
BOOK_ORDER = [b[0] for b in canon.BOOKS]
CODE = {b[0]: b[1] for b in canon.BOOKS}
TEST = {b[0]: b[2] for b in canon.BOOKS}
NCH = {b[0]: b[3] for b in canon.BOOKS}
NUM = re.compile(r"(\d+)")
TODAY = datetime.date.today().isoformat()


def verse_int(value):
    if isinstance(value, int):
        return int(value)
    m = NUM.match(str(value).strip())
    return int(m.group(1)) if m else None


class Translation(object):
    def __init__(self, code, abbreviation, name, language):
        self.code = code.lower()
        self.abbreviation = abbreviation
        self.name = name
        self.language = language
        self.books = {}
        self.warnings = []
        self.errors = []
        self.dropped_empty = 0
        self.merged_fragments = 0

    def add(self, book_id, chapter, verses):
        self.books.setdefault(book_id, {}).setdefault(chapter, []).extend(verses)


def parse_source(trans, path):
    rows = frontend_gz.iter_chapters(path) if path.lower().endswith(".json.gz") else gateway_jsonl.iter_chapters(path)
    seen_chapter = set()
    for book_name, chapter, verses in rows:
        try:
            book_id = resolve_book(book_name)
        except KeyError as exc:
            trans.errors.append(str(exc))
            continue
        if (book_id, chapter) in seen_chapter:
            trans.errors.append("duplicate chapter %s %d" % (CODE[book_id], chapter))
            continue
        seen_chapter.add((book_id, chapter))
        clean = []
        merged = {}
        order = []
        for item in verses:
            number = verse_int(item.get("verse"))
            if number is None:
                trans.errors.append("bad verse number %s %d" % (CODE[book_id], chapter))
                continue
            text = str(item.get("text") or "").strip()
            if not text:
                trans.dropped_empty += 1
                continue
            if number in merged:
                merged[number] = join_text(merged[number], text)
                trans.merged_fragments += 1
                continue
            merged[number] = text
            order.append(number)
        for number in order:
            clean.append([number, merged[number]])
        clean.sort(key=lambda pair: pair[0])
        trans.add(book_id, chapter, clean)


def join_text(left, right):
    """Merge source fragments of one verse without duplicating overlaps."""
    if left == right:
        return left
    if right.startswith(left):
        return right
    if left.startswith(right):
        return left
    if right[:40] == left[:40]:
        return right if len(right) >= len(left) else left
    return left + " " + right



def validate(trans):
    chapters = 0
    verses = 0
    for book_id in sorted(trans.books):
        got = trans.books[book_id]
        want = NCH[book_id]
        if len(got) != want:
            missing = [c for c in range(1, want + 1) if c not in got]
            trans.warnings.append("%s: %d/%d chapters, missing %s" % (CODE[book_id], len(got), want, missing[:12]))
        for chapter in sorted(got):
            row = got[chapter]
            if not row:
                trans.warnings.append("%s %d: no verses" % (CODE[book_id], chapter))
            chapters += 1
            verses += len(row)
    missing_books = [b for b in BOOK_ORDER if b not in trans.books]
    if missing_books:
        trans.warnings.append("books absent: %s" % [CODE[b] for b in missing_books])
    return chapters, verses


def to_bytes(obj, pretty):
    if pretty:
        text = json.dumps(obj, ensure_ascii=False, indent=2)
    else:
        text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return (text + "\n").encode("utf-8")


def write_file(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)
    return len(data), hashlib.sha256(data).hexdigest()


def book_payload(trans, book_id, names):
    chapters = []
    for chapter in sorted(trans.books[book_id]):
        verses = [{"verse": n, "text": t} for n, t in trans.books[book_id][chapter]]
        chapters.append({"chapter": chapter, "verses": verses})
    return {
        "translation_code": trans.code,
        "book_id": book_id,
        "code": CODE[book_id],
        "name": names.get(book_id) or CODE[book_id],
        "testament": TEST[book_id],
        "chapters": chapters,
    }


def bundle_lines(trans, names):
    for book_id in sorted(trans.books):
        name = names.get(book_id) or CODE[book_id]
        for chapter in sorted(trans.books[book_id]):
            verses = [[n, t] for n, t in trans.books[book_id][chapter]]
            yield {
                "translation_code": trans.code,
                "book_id": book_id,
                "code": CODE[book_id],
                "name": name,
                "testament": TEST[book_id],
                "chapter": chapter,
                "verses": verses,
            }


def build_translation(trans, out_dir, pretty, names, write_bundle=True):
    tdir = os.path.join(out_dir, trans.code)
    os.makedirs(os.path.join(tdir, "books"), exist_ok=True)
    chapters_total, verses_total = validate(trans)

    entries = []
    for book_id in sorted(trans.books):
        payload = book_payload(trans, book_id, names)
        size_bytes, sha = write_file(
            os.path.join(tdir, "books", CODE[book_id] + ".json"), to_bytes(payload, pretty)
        )
        entries.append({
            "id": book_id,
            "code": CODE[book_id],
            "name": payload["name"],
            "testament": TEST[book_id],
            "chapters": len(payload["chapters"]),
            "file": "books/%s.json" % CODE[book_id],
            "size_bytes": size_bytes,
            "sha256": sha,
        })

    index_doc = {
        "translation_code": trans.code,
        "abbreviation": trans.abbreviation,
        "language": trans.language,
        "schema_version": SCHEMA_VERSION,
        "updated_at": TODAY,
        "books": entries,
    }
    write_file(os.path.join(tdir, "index.json"), to_bytes(index_doc, pretty))

    offline_size = None
    if write_bundle:
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as gz:
            for record in bundle_lines(trans, names):
                line = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
                gz.write((line + "\n").encode("utf-8"))
        data = buf.getvalue()
        write_file(os.path.join(tdir, "full.jsonl.gz"), data)
        offline_size = len(data)

    return {
        "code": trans.code,
        "abbreviation": trans.abbreviation,
        "name": trans.name,
        "language": trans.language,
        "canon": "protestant",
        "index_file": "%s/index.json" % trans.code,
        "offline_bundle": "%s/full.jsonl.gz" % trans.code,
        "offline_size_bytes": offline_size,
        "books_count": len(trans.books),
        "chapters_count": chapters_total,
        "verses_count": verses_total,
        "warnings": trans.warnings,
        "errors": trans.errors,
        "dropped_empty": trans.dropped_empty,
        "merged_fragments": trans.merged_fragments,
    }


def load_catalog(src_dir):
    """Read versions_60.json (or translations.json) into an ordered list of dicts."""
    for name in ("versions_all.json", "versions_60.json", "translations.json", "catalog.json"):
        path = os.path.join(src_dir, name)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
            if isinstance(doc, dict):
                doc = doc.get("translations", doc.get("versions", []))
            return doc
    raise FileNotFoundError("no catalog file in %s" % src_dir)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Normalize Bible sources into the Android JSON contract.")
    ap.add_argument("--src", default="data")
    ap.add_argument("--out", default="dist")
    ap.add_argument("--pretty", action="store_true", help="indent JSON for inspection")
    ap.add_argument("--only", default="", help="comma separated translation codes")
    ap.add_argument("--no-bundle", action="store_true", help="skip full.jsonl.gz")
    ap.add_argument("--report", default="", help="write build report JSON here")
    args = ap.parse_args(argv)

    only = [c.strip().lower() for c in args.only.split(",") if c.strip()]
    catalog = load_catalog(args.src)
    os.makedirs(args.out, exist_ok=True)

    entries = []
    report = {}
    for item in catalog:
        code = str(item["code"]).lower()
        if only and code not in only:
            continue
        lang = canon.LANG_CODES.get(item.get("lang", ""), item.get("lang", "").lower())
        trans = Translation(code, item["code"], item.get("name", code), lang)
        path = os.path.join(args.src, item["code"] + ".jsonl")
        if not os.path.exists(path):
            report[code] = {"status": "missing-source", "path": path}
            continue
        parse_source(trans, path)
        names = display_names(lang)
        info = build_translation(trans, args.out, args.pretty, names, not args.no_bundle)
        report[code] = info
        entries.append({k: v for k, v in info.items() if k not in ("warnings", "errors", "dropped_empty", "merged_fragments")})
        print(
            "%-10s books=%-2d chapters=%-5d verses=%-6d warn=%d err=%d empty=%d"
            % (code, info["books_count"], info["chapters_count"], info["verses_count"],
               len(info["warnings"]), len(info["errors"]), info["dropped_empty"]),
            flush=True,
        )

    doc = {
        "schema_version": SCHEMA_VERSION,
        "updated_at": TODAY,
        "translations": sorted(entries, key=lambda e: e["code"]),
    }
    write_file(os.path.join(args.out, "translations.json"), to_bytes(doc, args.pretty))

    if args.report:
        write_file(args.report, to_bytes(report, True))

    bad = [c for c, r in report.items() if r.get("errors")]
    print("total translations: %d | with errors: %d" % (len(report), len(bad)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


