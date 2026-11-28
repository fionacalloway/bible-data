import argparse
import json
import os
import time

from concurrent.futures import ThreadPoolExecutor

import scrape_all as core


def scrape_version(item):
    code = item["code"]
    path = os.path.join(core.DATA, code + ".jsonl")
    started = time.time()
    done = core.read_done(path)
    unavailable = []
    results = []

    for book, nchap in core.BOOKS:
        covered = len([1 for b, c in done if b == book])
        if covered >= nchap:
            results.append((book, nchap))
            continue
        got = core.scrape_book(code, book, nchap, path)
        if got is None:
            unavailable.append(book)
        else:
            results.append((book, len(got)))

    done = core.read_done(path)
    missing = []
    for book, nchap in core.BOOKS:
        got = set(c for b, c in done if b == book)
        for chapter in range(1, nchap + 1):
            if chapter not in got:
                missing.append((book, chapter))

    # each missing chapter gets a single direct retry; a 404 means "not in this version"
    still_missing = []
    for book, chapter in missing:
        html = core.http_get(core.passage_url(code, book, chapter, chapter))
        core.STATS["requests"] += 1
        if not html:
            still_missing.append((book, chapter, "404"))
            continue
        parsed = core.parse_passage(html)
        if parsed:
            core.append_chapters(path, code, book, parsed)
        else:
            still_missing.append((book, chapter, "empty"))

    status = {
        "code": code,
        "name": item["name"],
        "lang_label": item["lang_label"],
        "books": len(results),
        "chapters": len(core.read_done(path)),
        "unavailable_books": unavailable,
        "missing": still_missing[:200],
        "missing_count": len(still_missing),
        "seconds": round(time.time() - started, 1),
    }
    core.logline("%-10s books=%2d chapters=%4d missing=%3d %s"
                 % (code, status["books"], status["chapters"], status["missing_count"],
                    "books-404:%d" % len(unavailable) if unavailable else ""))
    hard_fail = [m for m in still_missing if m[2] != "404"]
    if not hard_fail:
        os.makedirs(os.path.join(core.HERE, ".done"), exist_ok=True)
        open(os.path.join(core.HERE, ".done", code), "w").write("%d\n" % status["chapters"])

    return status


STATUS_PATH = "/root/bible/scrape_status.json"
STATUS_LOCK = None


def save_status(status):
    global STATUS_LOCK
    if STATUS_LOCK is None:
        import threading
        STATUS_LOCK = threading.Lock()
    with STATUS_LOCK:
        tmp = STATUS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(status, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, STATUS_PATH)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="comma separated version codes")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--workers", type=int, default=core.WORKERS)
    ap.add_argument("--books", default="", help="comma separated English book names (smoke test)")
    ap.add_argument("--limit", type=int, default=0, help="batch size: stop after N versions")
    args = ap.parse_args()

    items, have = core.catalog_pending()
    only = [c.strip().upper() for c in args.only.split(",") if c.strip()]
    if only:
        items = [i for i in items if i["code"].upper() in only]
    if args.limit:
        items = items[: args.limit]
    if args.books:
        wanted = set(b.strip() for b in args.books.split(",") if b.strip())
        core.BOOKS = [(b, n) for b, n in core.BOOKS if b in wanted]

    print("already scraped:", have, "| pending now:", len(items), flush=True)
    if args.list:
        for item in items:
            print(item["code"], "|", item["name"], "|", item["lang_label"])
        return 0

    core.logline("START pending=%d workers=%d delay=%s" % (len(items), args.workers, core.DELAY))
    status = {}
    if os.path.exists(STATUS_PATH):
        try:
            status = json.load(open(STATUS_PATH, encoding="utf-8"))
        except Exception:
            status = {}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(scrape_version, items):
            status[result["code"]] = result
            save_status(status)

    total = sum(v["chapters"] for v in status.values())
    logline = "DONE versions=%d chapters=%d" % (len(status), total)
    core.logline(logline)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

