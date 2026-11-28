import collections
import glob
import gzip
import json
import os

SRC = "/root/bible/data"
files = sorted(glob.glob(os.path.join(SRC, "*.jsonl")))
files = [f for f in files if "versions_60" not in f]
print("jsonl files:", len(files))
print("sample path:", files[0])

catalog = json.load(open(os.path.join(SRC, "versions_60.json")))
print("catalog entries:", len(catalog))
print("langs:", sorted(collections.Counter(e["lang"] for e in catalog).items()))
print("catalog sample:", json.dumps(catalog[:2], ensure_ascii=False))

# structural keys per file
key_sets = collections.Counter()
verse_key_sets = collections.Counter()
books = collections.Counter()
per_version_books = {}
bad_verse_types = collections.Counter()
empty_text = 0
vs_zero = 0
total_verses = 0
total_lines = 0

for path in files:
    ver = os.path.basename(path).replace(".jsonl", "")
    bl = set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            total_lines += 1
            obj = json.loads(line)
            key_sets[tuple(sorted(obj.keys()))] += 1
            books[obj["book"]] += 1
            bl.add(obj["book"])
            for v in obj["verses"]:
                total_verses += 1
                verse_key_sets[tuple(sorted(v.keys()))] += 1
                if not isinstance(v["verse"], int):
                    bad_verse_types[type(v["verse"]).__name__] += 1
                elif v["verse"] == 0:
                    vs_zero += 1
                if not str(v.get("text", "")).strip():
                    empty_text += 1
    per_version_books[ver] = len(bl)

print("lines:", total_lines, "verses:", total_verses)
print("obj key sets:", key_sets)
print("verse key sets:", verse_key_sets)
print("distinct book names:", len(books), "| books/version:", sorted(set(per_version_books.values())))
print("non-int verse:", bad_verse_types, "verse==0:", vs_zero, "empty text:", empty_text)
print("book names:", sorted(books))
