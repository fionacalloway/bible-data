import collections
import json
import os

BASE = "/root/bible"
versions = json.load(open("/root/deploy/bible/public/versions_60.json"))

rows = []
langs = collections.Counter()
grand = 0

for entry in versions:
    code = entry["code"]
    path = os.path.join(BASE, "data", code + ".jsonl")
    chapters = 0
    verses = 0
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                chapters += 1
                verses += len(obj.get("verses", []))
    grand += verses
    langs[entry["lang"]] += 1
    rows.append((code, entry["name"], entry["lang"], chapters, verses))

out = []
out.append("# Bible Data - 60 versi (scrape BibleGateway)")
out.append("")
out.append("Teks Alkitab lengkap untuk 60 terjemahan, discrape per-pasal dari BibleGateway.com.")
out.append("")
out.append("- Versi: 60")
out.append("- Bahasa: " + str(len(langs)))
out.append("- Pasal: " + str(sum(r[3] for r in rows)))
out.append("- Ayat: " + str(grand))
out.append("")
out.append("## Versi")
out.append("")
out.append("| Kode | Nama | Bahasa | Pasal | Ayat |")
out.append("|---|---|---|---:|---:|")
for code, name, lang, chapters, verses in rows:
    out.append("| %s | %s | %s | %d | %d |" % (code, name, lang, chapters, verses))
out.append("")
out.append("## Isi")
out.append("- `data/<KODE>.jsonl` - satu baris per pasal: `{\"version\",\"book\",\"chapter\",\"verses\":[{\"verse\",\"text\"}]}`")
out.append("- `frontend/<KODE>.json.gz` - versi kompak untuk Cloudflare Worker: `{version, books:[{name, chapters:{\"<n>\":[[verse,text],...]}}]}` (chapters berupa objek, bukan array)")
out.append("- `data/versions_60.json` - katalog kode, nama, bahasa")
out.append("- `scrape_bible_bg.py` - downloader seluruh Alkitab (checkpoint per pasal)")
out.append("- `biblegateway.py` - scraper per-ayat / keyword (format mengikuti kontrak Actor Apify)")
out.append("")
out.append("## Catatan hak cipta")
out.append("Hak cipta teks tiap terjemahan milik penerbitnya masing-masing. Data disimpan untuk keperluan riset, pengembangan, dan pemakaian pribadi.")
out.append("")
out.append("## Bahasa")
for lang, count in langs.most_common():
    out.append("- %s: %d versi" % (lang, count))

with open(os.path.join(BASE, "README.md"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out) + "\n")

print("README lines:", len(out))
print("total verses:", grand)
print("langs:", len(langs))
print("chapters:", sum(r[3] for r in rows))
