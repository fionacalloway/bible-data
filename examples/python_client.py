#!/usr/bin/env python3
"""Reference client for the bible-data CDN (stdlib only).

Examples:
    python3 python_client.py catalog
    python3 python_client.py index nkjv
    python3 python_client.py chapter nkjv GEN 1
    python3 python_client.py bundle nkjv --out nkjv.db
"""

import argparse
import gzip
import hashlib
import io
import json
import os
import sqlite3
import sys
import urllib.request

DEFAULT_BASE = "https://bible-data-eob.pages.dev"


def get_json(base, path):
    req = urllib.request.Request(base.rstrip("/") + "/" + path.lstrip("/"),
                                 headers={"User-Agent": "bible-data-reference-client/1"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_bytes(base, path):
    req = urllib.request.Request(base.rstrip("/") + "/" + path.lstrip("/"),
                                 headers={"User-Agent": "bible-data-reference-client/1"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        return resp.read()


def find_translation(catalog, code):
    for item in catalog["translations"]:
        if item["code"].lower() == code.lower() or item["abbreviation"].lower() == code.lower():
            return item
    raise KeyError("translation not found: %s" % code)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def cmd_catalog(base, args):
    catalog = get_json(base, "translations.json")
    print("schema_version", catalog["schema_version"], "updated_at", catalog["updated_at"])
    print("%-12s %-6s %-5s %6s %7s %9s %s" % ("code", "abbr", "lang", "books", "chapters", "verses", "name"))
    for item in catalog["translations"]:
        print("%-12s %-6s %-5s %6d %7d %9d %s" % (
            item["code"], item["abbreviation"], item["language"],
            item["books_count"], item["chapters_count"], item["verses_count"], item["name"]))
    print("total:", len(catalog["translations"]))


def cmd_index(base, args):
    meta = find_translation(get_json(base, "translations.json"), args.version)
    index = get_json(base, meta["index_file"])
    print(meta["code"], meta["abbreviation"], "|", len(index["books"]), "books |", index["updated_at"])
    for book in index["books"]:
        print("  %3d %-4s %-24s %-2s %3d chapters %8d bytes" % (
            book["id"], book["code"], book["name"], book["testament"],
            book["chapters"], book["size_bytes"]))


def cmd_chapter(base, args):
    meta = find_translation(get_json(base, "translations.json"), args.version)
    code = args.book.upper()
    path = "%s/books/%s.json" % (meta["code"], code)
    book = get_json(base, path)
    chapter = next(c for c in book["chapters"] if c["chapter"] == args.chapter)
    for verse in chapter["verses"]:
        print("%s %d:%d  %s" %(meta["abbreviation"], args.chapter, verse["verse"], verse["text"]))


def import_bundle(base, meta, out_path):
    raw = get_bytes(base, meta["offline_bundle"])
    print("bundle bytes:", len(raw), "sha256:", sha256_bytes(raw))

    con = sqlite3.connect(out_path)
    con.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS verses(
      translation_code TEXT, book_id INTEGER, code TEXT, book_name TEXT,
      testament TEXT, chapter INTEGER, verse INTEGER, text TEXT,
      PRIMARY KEY(translation_code, book_id, chapter, verse));
    CREATE INDEX IF NOT EXISTS idx_lookup ON verses(translation_code, book_id, chapter, verse);
    """)
    con.execute("DELETE FROM verses WHERE translation_code = ?", (meta["code"],))

    rows = []
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
        for line in io.TextIOWrapper(gz, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            chapter = json.loads(line)
            for number, text in chapter["verses"]:
                rows.append((chapter["translation_code"], chapter["book_id"], chapter["code"],
                             chapter["name"], chapter["testament"], chapter["chapter"],
                             number, text))
            if len(rows) >= 5000:
                con.executemany("INSERT OR REPLACE INTO verses VALUES(?,?,?,?,?,?,?,?)", rows)
                rows = []
    if rows:
        con.executemany("INSERT OR REPLACE INTO verses VALUES(?,?,?,?,?,?,?,?)", rows)
    con.commit()
    total = con.execute("SELECT COUNT(*) FROM verses").fetchone()[0]
    print("rows in db:", total, "->", out_path)
    con.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("BIBLE_BASE", DEFAULT_BASE))
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("catalog")

    p = sub.add_parser("index")
    p.add_argument("version")

    p = sub.add_parser("chapter")
    p.add_argument("version")
    p.add_argument("book")
    p.add_argument("chapter", type=int)

    p = sub.add_parser("bundle")
    p.add_argument("version")
    p.add_argument("--out", default="bible.db")

    args = ap.parse_args()
    if args.cmd == "catalog":
        return cmd_catalog(args.base, args)
    if args.cmd == "index":
        return cmd_index(args.base, args)
    if args.cmd == "chapter":
        return cmd_chapter(args.base, args)
    if args.cmd == "bundle":
        meta = find_translation(get_json(args.base, "translations.json"), args.version)
        return import_bundle(args.base, meta, args.out)
    return 1


if __name__ == "__main__":
    sys.exit(main() or 0)
