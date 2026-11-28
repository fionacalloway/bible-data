import glob
import gzip
import hashlib
import json
import os
import re

DIST = "/root/bible/dist"
rep = json.load(open(os.path.join(DIST, "_report.json")))
cat = json.load(open(os.path.join(DIST, "translations.json")))

print("translations:", len(cat["translations"]))
print("sum chapters:", sum(t["chapters_count"] for t in cat["translations"]))
print("sum verses:", sum(t["verses_count"] for t in cat["translations"]))
print("sum offline bytes:", sum(t["offline_size_bytes"] or 0 for t in cat["translations"]))
print("merged fragments total:", sum(v.get("merged_fragments", 0) for v in rep.values()))
print("dropped empty total:", sum(v.get("dropped_empty", 0) for v in rep.values()))

# checks per translation
problems = []
for t in cat["translations"]:
    code = t["code"]
    idx = json.load(open(os.path.join(DIST, code, "index.json")))
    ch_total = 0
    v_total = 0
    for b in idx["books"]:
        p = os.path.join(DIST, code, b["file"])
        size = os.path.getsize(p)
        with open(p, "rb") as fh:
            raw = fh.read()
        sha = hashlib.sha256(raw).hexdigest()
        if size != b["size_bytes"] or sha != b["sha256"]:
            problems.append((code, b["code"], "index mismatch"))
        doc = json.loads(raw.decode("utf-8"))
        if doc["book_id"] != b["id"] or doc["code"] != b["code"]:
            problems.append((code, b["code"], "book header mismatch"))
        numbers = [c["chapter"] for c in doc["chapters"]]
        if numbers != sorted(numbers) or len(numbers) != len(set(numbers)):
            problems.append((code, b["code"], "chapter order/dup"))
        for c in doc["chapters"]:
            vv = [v["verse"] for v in c["verses"]]
            if vv != sorted(vv) or len(vv) != len(set(vv)):
                problems.append((code, b["code"], "verse order/dup %d" % c["chapter"]))
            if any(not v["text"].strip() for v in c["verses"]):
                problems.append((code, b["code"], "blank verse %d" % c["chapter"]))
            ch_total += 1
            v_total += len(vv)
    # bundle check
    bp = os.path.join(DIST, t["offline_bundle"])
    lines = 0
    with gzip.open(bp, "rt", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            lines += 1
    if lines != ch_total:
        problems.append((code, "-", "bundle lines %d vs chapters %d" % (lines, ch_total)))
    if ch_total != t["chapters_count"] or v_total != t["verses_count"]:
        problems.append((code, "-", "catalog counts differ"))
    if os.path.getsize(bp) != t["offline_size_bytes"]:
        problems.append((code, "-", "bundle size differs"))

print("problems:", len(problems))
for p in problems[:15]:
    print("  ", p)
print("dist bytes:", sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(DIST) for f in fs))
