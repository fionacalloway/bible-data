#!/usr/bin/env python3
"""Scrape the remaining BibleGateway versions (chapter-range aware, resumable).

State lives in data/<CODE>.jsonl: one line per chapter. Existing lines are skipped,
so the job can be stopped and restarted at any time.

Usage:
    python3 scrape_all.py                # all pending versions in catalogue
    python3 scrape_all.py --only BRG,LSG  # subset
    python3 scrape_all.py --list         # show pending
    WORKERS=6 DELAY=0.25 python3 scrape_all.py
"""

import argparse
import json
import os
import random
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import rate_gate
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup

from pipeline.biblekit import canon

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CATALOG = "/root/biblegateway/bg_langs_full.json"
LOG = os.path.join(HERE, "scrape_all.log")

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                     "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
      "Accept-Language": "en"}
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

BOOKS = [(b[4], b[3]) for b in canon.BOOKS]
VERSE_CLASS = re.compile(r"^[A-Za-z0-9]+-(\d+)-(\d+)(?:-[A-Za-z0-9]+-\d+-(\d+))?$")
KILL = ["sup", "script", "style", "h1", "h2", "h3", "h4", "h5", "h6"]
KILL_CLASS = ["crossreference", "footnote", "publisher", "dropdown", "dropdown-display",
              "dropdown-content", "full-chapter", "copyright", "passage-other-trans",
              "chapternum", "cf", "il-text", "annotation", "passage-other-trans"]
LEAD = re.compile(u"^(\d{1,3})\s*(?:[\u2013\-]\s*(\d{1,3}))?\s+")

LOCK = threading.Lock()
WORKERS = int(os.environ.get("WORKERS", "6"))
DELAY = float(os.environ.get("DELAY", "0.25"))
CHUNK = int(os.environ.get("CHUNK", "16"))
DONE = set()
STATUS_LOCK = threading.Lock()
STATS = {"requests": 0, "chapters": 0, "errors": 0}


def logline(msg):
    with LOCK:
        line = time.strftime("%H:%M:%S") + " " + msg
        print(line, flush=True)
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def catalog_pending():
    raw = json.load(open(CATALOG, encoding="utf-8"))
    have = set()
    for name in os.listdir(DATA):
        if name.endswith(".jsonl"):
            have.add(name[:-6])
    done_dir = os.path.join(HERE, ".done")
    os.makedirs(done_dir, exist_ok=True)
    marked = set(os.listdir(done_dir))
    items = []
    for lang_label, versions in raw.items():
        for code, title in versions:
            if code in marked:
                continue
            items.append({"code": code, "name": title, "lang_label": lang_label})
    return items, len(have)


def http_get(url, tries=4):
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=75, context=CTX) as resp:
                return resp.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (429, 503, 502, 500, 504):
                time.sleep(4 * (attempt + 1) + random.random() * 2)
                continue
            if exc.code == 404:
                return None
            time.sleep(2 * (attempt + 1))
        except Exception as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("fetch failed: %s" % last)


def passage_url(version, book, a, b):
    search = book if a == b else "%s %d-%d" % (book, a, b)
    q = urllib.parse.urlencode({"search": search, "version": version, "interface": "url"})
    return "https://www.biblegateway.com/passage/?" + q


def norm_text(s):
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_passage(html):
    soup = BeautifulSoup(html, "lxml")
    div = soup.find("div", class_="passage-text")
    if not div:
        return {}

    for tag in div.find_all(KILL):
        tag.decompose()
    for tag in div.find_all(True):
        classes = tag.get("class") or []
        if any(c in KILL_CLASS for c in classes):
            tag.decompose()

    chapters = {}
    for span in div.find_all("span", class_=True):
        chapter = verse = last = None
        for cls in span.get("class") or []:
            match = VERSE_CLASS.match(cls)
            if match:
                chapter = int(match.group(1))
                verse = int(match.group(2))
                last = int(match.group(3)) if match.group(3) else verse
                break
        if chapter is None:
            continue
        if span.find_parent("span", class_=VERSE_CLASS) is not None:
            continue
        text = norm_text(span.get_text(" ", strip=True))
        lead = LEAD.match(text)
        if lead and int(lead.group(1)) == verse:
            text = text[lead.end():].strip()
        if not text:
            continue
        bucket = chapters.setdefault(chapter, {})
        for number in range(verse, last + 1):
            if number not in bucket:
                bucket[number] = text
    return chapters


def read_done(path):
    done = set()
    if not os.path.exists(path):
        return done
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if "book" in obj and "chapter" in obj:
                done.add((obj["book"], int(obj["chapter"])))
    return done


def append_chapters(path, version, book, parsed):
    with LOCK:
        with open(path, "a", encoding="utf-8") as fh:
            for chapter in sorted(parsed):
                verses = parsed[chapter]
                rows = [{"verse": n, "text": verses[n]} for n in sorted(verses)]
                fh.write(json.dumps({"version": version, "book": book,
                                     "chapter": chapter, "verses": rows},
                                    ensure_ascii=False) + "\n")
                STATS["chapters"] += 1


def scrape_book(version, book, nchap, path):
    """Fetch a book in windows; shrink the window when BG throttles. None = absent."""
    done = read_done(path)
    have = set(c for b, c in done if b == book)

    chapter = 1
    chunk = CHUNK
    while chapter <= nchap:
        end = min(chapter + chunk - 1, nchap)
        parsed = {}
        for attempt in range(1, 5):
            rate_gate.wait_slot()
            html = http_get(passage_url(version, book, chapter, end))
            STATS["requests"] += 1
            parsed = parse_passage(html) if html else {}
            if parsed:
                break
            time.sleep(3 * attempt)
            if end > chapter:
                end = chapter + max(1, (end - chapter) // 2)
        if not parsed:
            if chapter == 1 and not have:
                return None
            chapter += 1
            chunk = max(2, chunk // 2)
            continue
        fresh = dict((c, parsed[c]) for c in parsed if c not in have)
        if fresh:
            append_chapters(path, version, book, fresh)
            have |= set(fresh)
        last = max(parsed)
        chapter = last + 1 if last >= chapter else chapter + 1
        chunk = CHUNK
        time.sleep(DELAY)
    return have
