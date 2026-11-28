# DEPLOY — bible-data ke Cloudflare

Panduan menerbitkan folder `dist/` (hasil pipeline) sebagai CDN statis yang dibaca
aplikasi Android. Dua jalur: **Cloudflare Pages** (direkomendasikan) atau **Workers
Static Assets** (kalau mau menempel di worker yang sudah ada).

Semua perintah dijalankan dari akar repo `/root/bible`, setelah token ada di
`/root/.cloudflare/env` (`CF_API_TOKEN`, `CF_ACCOUNT_ID`).

---

## 0. Sebelum deploy — wajib

```bash
# 1. build ulang dari sumber (jangan deploy dist/ lama)
rm -rf dist
python3 -m pipeline.biblekit.build --src data --out dist --report dist/_report.json

# 2. audit: hash per kitab, urutan pasal/ayat, hitungan katalog, integritas GZIP
python3 pipeline/verify_dist.py      # harus "problems: 0"

# 3. tambah _headers, robots.txt, manifest.json
python3 pipeline/prepare_deploy.py dist
```

Cek ukuran & jumlah file sebelum upload:

```bash
du -sh dist
find dist -type f | wc -l
ls -lh dist/*/full.jsonl.gz | sort -k5 -h | tail -3
```

Batas Cloudflare yang relevan: **20.000 file per deployment/versi worker**,
**25 MiB per file**. Dataset 233 versi ≈ 15.900 file (66 kitab × 233 + 233 index +
233 bundel + katalog), jadi masih masuk — tapi jangan menambah aset besar tanpa
menghitung ulang.

---

## 1. Jalur A — Cloudflare Pages (disarankan)

Kelebihan: batas 20.000 file per deployment, tidak makan kuota request Worker,
`_headers` dihormati apa adanya, rollback per-deployment di dashboard.

```bash
source /root/.cloudflare/env

# sekali saja: buat project (production branch main)
npx -y wrangler@4 pages project create bible-data --production-branch main

# setiap kali rilis
npx -y wrangler@4 pages deploy dist --project-name bible-data --branch main \
  --commit-dirty=true
```

Hasil: `https://bible-data.pages.dev` (production) dan URL unik per deployment
(`https://<hash>.bible-data.pages.dev`) yang bisa dipakai untuk uji sebelum promosi.

Alur rilis aman:

1. `pages deploy` ke branch `staging` → dapat URL preview.
2. Uji URL preview (bagian 3).
3. `pages deploy dist --project-name bible-data --branch main` → promosi.

### Custom domain

Dashboard → Pages → `bible-data` → **Custom domains** → tambah `bible.anyadata.dev`
(atau subdomain lain). Cloudflare membuat CNAME otomatis kalau zone-nya di akun yang
sama. HTTPS aktif sendiri, HTTP/3 aktif otomatis.

---

## 2. Jalur B — Workers Static Assets

Kalau lebih suka satu worker yang juga memegang API kecil (mis. `/api/chapter?`):

`/root/deploy/bible/wrangler.jsonc`:

```jsonc
{
  "name": "bible-lookup",
  "main": "worker.js",
  "compatibility_date": "2026-11-01",
  "assets": {
    "directory": "../bible/dist",
    "binding": "ASSETS",
    "not_found_handling": "none",
    "run_worker_first": ["/api/*"]
  }
}
```

Lalu dari folder itu:

```bash
CLOUDFLARE_API_TOKEN=$CF_API_TOKEN CLOUDFLARE_ACCOUNT_ID=$CF_ACCOUNT_ID \
  npx -y wrangler@4 deploy
```

Catatan worker besar: upload ribuan file memakan waktu; kalau `wrangler` gagal di
tengah, ulangi — aset yang sudah terunggah tidak di-upload dua kali (hash sama).
Kalau jumlah file melewati batas, pecah per bahasa (satu worker per bahasa, katalog
tetap di worker utama) atau pindah ke Pages.

---

## 3. Verifikasi setelah deploy

```bash
BASE=https://bible-data.pages.dev

# katalog
curl -s $BASE/translations.json | jq '.translations | length'
curl -s $BASE/manifest.json | jq '{translations, chapters, verses, bytes}'

# satu index + satu kitab
curl -s $BASE/nkjv/index.json | jq '.books | length, .books[0]'
curl -s $BASE/nkjv/books/GEN.json | jq '.chapters[0].verses[0]'

# hash cocok antara index dan file yang diunduh
SHA=$(curl -s $BASE/nkjv/index.json | jq -r '.books[0].sha256')
curl -s $BASE/nkjv/books/GEN.json | sha256sum | cut -d' ' -f1
# dua baris harus identik

# bundel offline utuh (GZIP valid + jumlah baris = jumlah pasal)
curl -s $BASE/nkjv/full.jsonl.gz | gunzip | wc -l

# header cache & CORS
curl -sI $BASE/nkjv/books/GEN.json | grep -iE 'cache-control|access-control'
```

Yang harus benar:

- `translations` == jumlah versi yang di-scrape
- `books` == 66 (atau 27 untuk versi PB-saja)
- `sha256` sama dengan hasil unduhan
- `gunzip | wc -l` == `chapters_count` di katalog
- `Access-Control-Allow-Origin: *` muncul
- `ETag` muncul; request ulang dengan `If-None-Match` menjawab **304** (tanpa body).
  Pages **tidak** menghormati `Cache-Control` kustom di `_headers` untuk aset
  statis — ia selalu mengirim `public, max-age=0, must-revalidate`. Karena itu
  cache di sisi aplikasi memakai `sha256` per kitab, bukan umur header.

---

## 4. Rollback

Pages menyimpan setiap deployment:

```bash
npx -y wrangler@4 pages deployment list --project-name bible-data
```

Buka dashboard → pilih deployment lama → **Rollback to this deployment** (instan,
tanpa upload ulang). Untuk Workers: `wrangler versions list` lalu `wrangler rollback`.

---

## 5. Biaya

- Pages: request tak terbatas, bandwidth tak terbatas, gratis untuk proyek publik;
  deployment gratis. Batas praktis: 20.000 file dan 25 MiB per file per deployment.
- Ukuran dataset 233 versi ± 1,4–1,6 GB (kitab JSON + bundel) — masih di bawah
  batas, tapi setiap kali menambah seluruh Alkitab baru, hitung ulang jumlah file.

Audio **tidak** ikut di-deploy: 2,9 GB dan lisensinya pemakaian pribadi (℗ FCBH).
Kalau nanti perlu audio publik, host terpisah (R2/Pages project lain) dan hanya
untuk rekaman domain publik.
