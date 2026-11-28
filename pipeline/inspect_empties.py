import glob
import gzip
import json
import os

SRC = "/root/bible/data"
files = sorted(glob.glob(os.path.join(SRC, "*.jsonl")))
files = [f for f in files if "versions_60" not in f]

empties = []
for path in files:
    ver = os.path.basename(path).replace(".jsonl", "")
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            for v in obj["verses"]:
                if not str(v["text"]).strip():
                    empties.append((ver, obj["book"], obj["chapter"], v["verse"]))
print("empty verses:", len(empties))
for e in empties[:20]:
    print("  ", e)

# gz sample structure differences
PUB = "/root/deploy/bible/public"
gz = sorted(f for f in os.listdir(PUB) if f.endswith(".json.gz"))
print("gz files:", len(gz))
for name in ["KJV.json.gz", "RVR1960.json.gz", "CCB.json.gz", "AMD.json.gz"]:
    p = os.path.join(PUB, name)
    if not os.path.exists(p):
        continue
    d = json.load(gzip.open(p))
    print(name, "top:", list(d.keys()), "books:", len(d["books"]), "first:", d["books"][0]["name"])
