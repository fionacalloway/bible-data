# bible-data

Dataset Alkitab multi-terjemahan untuk aplikasi **Android** (dan klien lain), diambil
dari BibleGateway satu pasal per request, lalu dinormalisasi ke satu kontrak JSON yang
siap di-*host* di CDN.

Repo ini berisi **data + pipeline**; aplikasi Android-nya tidak ada di sini.
Dokumentasi:

- [`SCHEMA.md`](SCHEMA.md) — kontrak JSON (field, tipe, urutan, validasi)
- [`USAGE.md`](USAGE.md) — referensi pemakaian untuk klien + contoh kode
- [`DEPLOY.md`](DEPLOY.md) — prosedur deploy CDN, verifikasi, rollback
- [`examples/`](examples/) — klien Python, JavaScript, Kotlin/Android

---

## Peta repositori

```text
data/                  # SUMBER (commit ini)
├── <KODE>.jsonl       # satu baris per pasal: {version,book,chapter,verses[]}
├── versions_all.json  # katalog 233 versi BibleGateway + kode bahasa
└── ...                # versi lain menyusul

frontend/              # ekspor lama untuk worker HTML (chapters = objek)
bibles_bg/             # dump mentah pertama (di .gitignore)
audio/                 # KJV + NKJV MP3 (pemakaian pribadi, di .gitignore)

pipeline/              # KONVERSI
├── biblekit/
│   ├── canon.py       # 66 kitab: id, USFM, testament, pasal, alias, nama id/es
│   ├── model.py       # normalisasi nama kitab + resolver
│   ├── sources/       # PARSER INPUT per format
│   │   ├── gateway_jsonl.py
│   │   └── frontend_gz.py
│   └── build.py       # NORMALISASI + VALIDASI + GENERATOR + CLI
├── verify_dist.py     # audit hasil: hash, urutan, hitungan, integritas GZIP
└── prepare_deploy.py  # tambah _headers, robots.txt, manifest.json ke dist/

scrape_all.py          # inti scraper (parse DOM, range pasal, append resume)
scrape_versions.py     # CLI scraper katalog 233 versi
pipeline/queue_daemon.sh  # crawl sopan + rebuild + redeploy + commit per batch
scrape_versions.py     # CLI: scrape semua versi yang belum ada di data/
repair_fetch.py        # util re-fetch satu pasal (dipakai saat repair data)
```

`dist/` dan `bibles_bg/` tidak di-commit: keduanya artefak yang bisa dibuat ulang.

---

## Build dataset

Butuh Python 3.8+ (tanpa dependensi untuk pipeline; `bs4`+`lxml` hanya untuk scraper).

```bash
# semua terjemahan yang ada di data/
python3 -m pipeline.biblekit.build --src data --out dist --report dist/_report.json

# sebagian, JSON cantik untuk inspeksi
python3 -m pipeline.biblekit.build --src data --out dist --pretty --only kjv,esv

# tanpa bundel offline
python3 -m pipeline.biblekit.build --src data --out dist --no-bundle

# audit hasil (harus "problems: 0")
python3 pipeline/verify_dist.py

# siapkan file deploy (_headers, robots.txt, manifest.json)
python3 pipeline/prepare_deploy.py dist
```

Output:

```text
dist/
├── translations.json          # katalog semua terjemahan
├── manifest.json              # ringkasan build (file, byte, pasal, ayat)
├── _headers                   # cache-control untuk CDN
├── robots.txt
└── {code}/
    ├── index.json             # daftar kitab + size_bytes + sha256
    ├── books/{CODE}.json      # isi kitab (pasal & ayat terurut)
    └── full.jsonl.gz          # bundel offline, 1 baris per pasal
```

Detail kontrak (field, tipe, aturan urutan, strategi cache Android): **`SCHEMA.md`**.

---

## Scrape / menambah versi

```bash
# lihat versi yang belum ada di data/
python3 scrape_versions.py --list

# scrape semua sisanya (6 worker, jeda 0.25 dtk per potongan)
WORKERS=6 DELAY=0.25 python3 scrape_versions.py

# satu versi saja
python3 scrape_versions.py --only NIV,NKJV
```

Cara kerja:

- Tiap request meminta **rentang hingga 16 pasal** (`search=Genesis 1-16`), jadi satu
  Alkitab penuh ≈ 70–90 request, bukan 1.189. BibleGateway memotong di ±500 ayat,
  scraper melanjutkan otomatis dari pasal terakhir yang didapat.
- Kitab yang tidak ada di versi itu akan 404 → dicatat `unavailable_books`, bukan error.
- Hasil **di-append** ke `data/<KODE>.jsonl` per pasal; kalau proses mati, jalankan
  ulang perintah yang sama dan ia melanjutkan dari pasal yang belum ada.
- Kecepatan: `WORKERS` (paralel per versi), `DELAY` (jeda per potongan).

Setelah scrape selesai → `pipeline.biblekit.build` → `verify_dist.py` → deploy.

---

## Deploy

Lihat [`DEPLOY.md`](DEPLOY.md). Ringkas:

```bash
python3 -m pipeline.biblekit.build --src data --out dist --report dist/_report.json
python3 pipeline/verify_dist.py
python3 pipeline/prepare_deploy.py dist
npx wrangler pages deploy dist --project-name bible-data
```

Live sekarang: **https://bible-data-eob.pages.dev** (74/233 versi, sisanya di-crawl
bertahap oleh `pipeline/queue_daemon.sh` yang juga rebuild + redeploy tiap batch).
App memakai `https://<domain>/translations.json` sebagai entrypoint; semua path lain
relatif terhadapnya.

---

## Hak cipta

Teks tiap terjemahan berhak cipta milik penerbitnya masing-masing; yang domain publik
(KJV, ASV, WEB, YLT, DARBY, WYC, DRA) bebas. Dataset ini di-*scrape* untuk keperluan
riset/pengembangan dan dipakai sebagai sumber data aplikasi baca pribadi.

Rekaman audio KJV/NKJV di `audio/` adalah ℗ Hosanna/Faith Comes By Hearing, lisensi
**pemakaian pribadi** — tidak boleh di-*host* ulang untuk banyak pengguna, tidak masuk
repo ini.
