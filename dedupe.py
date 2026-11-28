import glob
import json
import os

fixed = 0
for path in sorted(glob.glob("/root/bible/data/*.jsonl")):
    rows = []
    seen = set()
    dup = 0
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        key = (obj["book"], obj["chapter"])
        if key in seen:
            dup += 1
            continue
        seen.add(key)
        rows.append(obj)
    if dup:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
        fixed += 1
        print(os.path.basename(path), "removed", dup)

print("files deduped:", fixed)
