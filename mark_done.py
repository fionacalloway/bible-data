import json
import os

HERE = "/root/bible"
DATA = os.path.join(HERE, "data")
DONE = os.path.join(HERE, ".done")
os.makedirs(DONE, exist_ok=True)

catalog = json.load(open(os.path.join(DATA, "versions_all.json"), encoding="utf-8"))
marked = 0
partial = []
for item in catalog:
    code = item["code"]
    path = os.path.join(DATA, code + ".jsonl")
    if not os.path.exists(path):
        continue
    lines = sum(1 for line in open(path, encoding="utf-8") if line.strip())
    if lines >= 1189 or lines == 260:
        open(os.path.join(DONE, code), "w").write("%d\n" % lines)
        marked += 1
    else:
        partial.append((code, lines))

print("marked:", marked)
print("partial:", len(partial), partial[:20])
