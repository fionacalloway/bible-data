# USAGE — referensi pemakaian dataset bible-data

Dokumen untuk **klien** (aplikasi Android, web, skrip). Menjelaskan cara mengambil data,
arti tiap field, dan pola integrasi yang sudah teruji. Kontrak lengkap ada di
[`SCHEMA.md`](SCHEMA.md); cara deploy ada di [`DEPLOY.md`](DEPLOY.md).

---

## 1. Ringkas

- Tidak ada API key, tidak ada autentikasi, tidak ada rate limit yang dijanjikan.
- Semua data **statis**: satu berkas = satu objek. URL tidak berubah kecuali build baru.
- Dua mode konsumsi: **on-demand per kitab** (hemat kuota, cepat) dan **offline bundel**
  (satu file per terjemahan, untuk impor ke SQLite/Room).
- Urutan data dijamin: kitab kanonik → pasal menaik → ayat menaik.
- Bahasa data: teks asli terjemahan; `name` kitab dilokalkan untuk `en`/`id`/`es`.

Base URL saat ini:

```text
https://bible-data-eob.pages.dev
```

Ganti satu konstanta ini kalau pindah domain. Jangan menulis URL lengkap per kitab di kode.

---

## 2. Model data

```text
translations.json                     katalog semua terjemahan
└── {code}/                           mis. nkjv, lsg, ccb
    ├── index.json                    daftar kitab + ukuran + sha256
    ├── books/
    │   ├── GEN.json                  satu kitab (semua pasal & ayat)
    │   ├── EXO.json
    │   └── … (66 atau 27 berkas)
    └── full.jsonl.gz                 seluruh terjemahan, 1 baris = 1 pasal
```

- `{code}` = kode terjemahan **huruf kecil** (`nkjv`, `rvr1960`, `ccb`). Unik dan stabil.
- Kitab diidentifikasi **angka kanonik 1–66** (`book_id`) dan **kode USFM 3 huruf**
  (`GEN`, `EXO`, `PSA`, `1JN`, `REV`, …). Nama kitab boleh berbeda bahasa; ID tidak.
- `chapters` di `index.json` = jumlah pasal **yang ada**, bukan jumlah pasal kanonik.
  Versi dengan naskah lebih pendek bisa punya 1.185 atau 1.180 pasal.

---

## 3. Endpoint

| Path | Isi | Ukuran | Perubahan |
|---|---|---|---|
| `/translations.json` | katalog seluruh terjemahan | ±20 KB | tiap build |
| `/manifest.json` | ringkasan build (jumlah versi, pasal, ayat, byte) | ±250 B | tiap deploy |
| `/{code}/index.json` | daftar kitab + `size_bytes` + `sha256` | 8–15 KB | tiap build |
| `/{code}/books/{KODE}.json` | satu kitab, pasal & ayat terurut | 1 KB–750 KB | jarang |
| `/{code}/full.jsonl.gz` | semua pasal, JSONL, GZIP | 0,9–1,7 MB | tiap build |

Semua respons `application/json`, UTF-8, **minified**. CORS: `Access-Control-Allow-Origin: *`.
Setiap respons punya `ETag` kuat; `If-None-Match` dijawab **304** tanpa body.

### 3.1 `translations.json`

```json
{
  "schema_version": 1,
  "updated_at": "2026-11-29",
  "translations": [
    {
      "code": "nkjv",
      "abbreviation": "NKJV",
      "name": "New King James Version",
      "language": "en",
      "canon": "protestant",
      "index_file": "nkjv/index.json",
      "offline_bundle": "nkjv/full.jsonl.gz",
      "offline_size_bytes": 1294286,
      "books_count": 66,
      "chapters_count": 1189,
      "verses_count": 31097
    }
  ]
}
```

- `code` → nama folder; `abbreviation` → label UI.
- `language` → ISO 639-1/639-3 huruf kecil (`en`, `es`, `zh`, `id`, `cco`, …).
- `books_count` 27 = Perjanjian Baru saja; 66 = lengkap; `chapters_count` bisa < 1.189.

### 3.2 `{code}/index.json`

```json
{
  "translation_code": "nkjv",
  "abbreviation": "NKJV",
  "language": "en",
  "schema_version": 1,
  "updated_at": "2026-11-29",
  "books": [
    {
      "id": 1,
      "code": "GEN",
      "name": "Genesis",
      "testament": "OT",
      "chapters": 50,
      "file": "books/GEN.json",
      "size_bytes": 230294,
      "sha256": "6f988a19cbb6a4b6…"
    }
  ]
}
```

- `file` relatif terhadap folder `{code}/`, jadi URL = `BASE + "/" + code + "/" + file`.
- Urut naik menurut `id`. Kitab yang tidak ada di versi itu **tidak dicantumkan**.
- `chapters` = jumlah pasal nyata; dipakai untuk validasi setelah unduh.

### 3.3 `{code}/books/{KODE}.json`

```json
{
  "translation_code": "nkjv",
  "book_id": 1,
  "code": "GEN",
  "name": "Genesis",
  "testament": "OT",
  "chapters": [
    { "chapter": 1, "verses": [ { "verse": 1, "text": "In the beginning…" } ] }
  ]
}
```

Catatan:

- `chapters` = **array**, terurut naik. `chapter` = integer 1-based.
- `verses` = array `{verse, text}`, terurut naik. Nomor ayat bisa **berlompat**
  (ayat digabung/dihilangkan pada versifikasi terjemahan) dan bisa mulai >1.
- `text` tidak pernah kosong; ayat yang kosong di sumber dibuang, bukan ditulis `""`.
- Tidak ada penomoran pasal tidak-sah; jangan asumsikan `chapters[i].chapter == i+1`.

### 3.4 `{code}/full.jsonl.gz`

- GZIP, di dalamnya JSONL: **satu baris = satu pasal**, urut kanonik.
- Bentuk baris:

```json
{"translation_code":"nkjv","book_id":1,"code":"GEN","name":"Genesis","testament":"OT","chapter":1,"verses":[[1,"In the beginning…"],[2,"The earth was…"]]}
```

- Bentuk `verses` sengaja beda dari §3.3: di sini array `[nomor, teks]` (hemat byte),
  bukan objek. Satu model internal, dua adapter JSON.
- Baris kosong / whitespace diabaikan. Baris terakhir mungkin tanpa `\n` — baca per baris,
  jangan asumsi ada penanda akhir.
- GZIP deterministik: build dengan sumber sama menghasilkan byte sama (`mtime=0`).

---

## 4. Mulai cepat

```bash
BASE=https://bible-data-eob.pages.dev

# katalog
curl -s $BASE/translations.json | jq '.translations | length'

# daftar kitab satu terjemahan
curl -s $BASE/nkjv/index.json | jq '.books[] | [.id, .code, .name, .chapters]' | head

# satu kitab
curl -s $BASE/nkjv/books/GEN.json | jq '.chapters[0].verses[0]'

# seluruh terjemahan, satu file
curl -s $BASE/nkjv/full.jsonl.gz | gunzip | wc -l        # 1189

# cek pembaruan tanpa unduh ulang
ETAG=$(curl -sI $BASE/translations.json | awk -F': ' 'tolower($1)=="etag"{print $2}' | tr -d '\r')
curl -s -o /dev/null -w '%{http_code}\n' -H "If-None-Match: $ETAG" $BASE/translations.json
```

Contoh siap pakai ada di `examples/`:

- `python_client.py` — katalog, index, pasal, unduh bundel → SQLite (stdlib saja)
- `fetch.js` — browser / Node 18+, termasuk gunzip streaming
- `BibleCdn.kt` — model + OkHttp + importer bundel untuk Android

---

## 5. Alur on-demand (disarankan untuk aplikasi baca)

```text
app start
  └─ GET /translations.json                      (cache: ETag, ±20 KB)
       └─ user pilih versi + kitab
            └─ GET /{code}/index.json            (cache: ETag, ±10 KB)
                 └─ GET /{code}/books/{KODE}.json (cache: sha256, 1–750 KB)
                      └─ render pasal
```

Aturan cache yang dipakai:

1. `translations.json` / `index.json` disimpan dengan `ETag`-nya. Saat dibuka, kirim
   `If-None-Match`; 304 = pakai salinan lokal.
2. Kitab disimpan dengan nama `{code}/{KODE}.{sha8}.json`. `sha256` 8 karakter pertama
   dipakai sebagai versi; sebelum fetch, bandingkan dengan `sha256` di index.
3. Tidak ada invalidasi berbasis waktu. `Cache-Control` dari CDN selalu
   `max-age=0, must-revalidate`, jadi andalkan ETag/sha256, bukan header itu.
4. Prefetch: saat user membuka pasal 3, unduh pasal 4 di latar (satu file, <300 KB).

Urutan kanonik untuk navigasi "kitab berikutnya" adalah urutan array `books` di index,
bukan urutan alfabet nama.

---

## 6. Alur offline penuh (impor ke SQLite/Room)

Alur: `GET /translations.json` → pilih `code` → `GET /{code}/full.jsonl.gz` → stream
`GZIPInputStream` → parse per baris → batch insert.

Aturan penting:

- **Jangan** `readText()`/`readBytes()` seluruh file lalu `split("\n")`; pakai reader
  per baris supaya RAM tetap datar.
- Batch 1.000–5.000 ayat per transaksi; commit sekali per batch.
- `INSERT OR REPLACE` agar impor ulang idempoten (kunci: `code,book_id,chapter,verse`).
- Setelah selesai, bandingkan jumlah baris dengan `chapters_count` di katalog; kalau
  beda, impor gagal/terpotong.
- Bundel tidak memuat `sha256` sendiri. Simpan `sha256` hasil hitung lokal + `updated_at`
  katalog sebagai versi impor; itu cara mendeteksi bundel baru.

Skema SQLite acuan:

```sql
CREATE TABLE verses(
  translation_code TEXT NOT NULL,
  book_id INTEGER NOT NULL,
  code TEXT NOT NULL,
  book_name TEXT NOT NULL,
  testament TEXT NOT NULL,
  chapter INTEGER NOT NULL,
  verse INTEGER NOT NULL,
  text TEXT NOT NULL,
  PRIMARY KEY(translation_code, book_id, chapter, verse)
);
CREATE INDEX idx_verses_lookup ON verses(translation_code, book_id, chapter, verse);
```

Impor Python (stdlib) sudah lengkap di `examples/python_client.py`:

```bash
python3 examples/python_client.py bundle nkjv --out nkjv.db
# bundle bytes: 1294286 sha256: …
# rows in db: 31097 -> nkjv.db
```

---

## 7. Pembaruan & sinkronisasi

| Objek | Cara tahu berubah | Aksi |
|---|---|---|
| Katalog | `ETag` / 304 pada `translations.json` | ganti daftar versi di UI |
| Index versi | `ETag`, atau `updated_at` di index | bandingkan `sha256` tiap kitab |
| Kitab | `sha256` di index | unduh hanya yang hash-nya beda |
| Bundel offline | `offline_size_bytes` + `updated_at` versi | unduh ulang kalau berbeda; verifikasi jumlah baris |

Versi skema: `schema_version` ada di `translations.json` dan setiap `index.json`.
Klien **wajib** menolak `schema_version` yang lebih besar dari yang didukung sebelum
mengimpor apa pun.

Tanggal build (`updated_at`) adalah `YYYY-MM-DD` UTC; bukan waktu rilis per versi.

---

## 8. Edge case & aturan versifikasi

1. **PB saja** — `books_count: 27` (mis. `phillips`, `we`). Kalau 27, sembunyikan menu Perjanjian Lama.
2. **Pasal tidak 1.189** — versifikasi berbeda itu sah. Jangan hardcode 1.189.
   Contoh: `lsg` 1.185 pasal; `nabre` Maleakhi 3 pasal.
3. **Nomor ayat berlompat** — ayat gabungan (mis. `13-14`) disimpan sebagai satu ayat
   dengan nomor pertama. Celah nomor = normal; render berdasarkan nomor, bukan indeks.
4. **MSG** — 66 kitab tapi hanya ayat yang bernomor di sumber (parafrase). Banyak pasal
   berisi sedikit ayat. Itu bukan data hilang.
5. **Nama kitab** — `name` mengikuti bahasa terjemahan bila tersedia:
   `en` (Inggris), `id` (Indonesia), `es` (Spanyol). Bahasa lain memakai nama Inggris.
   Jangan menerjemahkan `code`; `code` selalu USFM.
6. **Teks non-Latin** — zh/th/tl/ar dsb. UTF-8 tanpa escape `\u`. JSON parser standar aman.
7. **Tanda baca** — teks dibersihkan dari markup tapi tidak dinormalisasi lebih jauh
   (non-breaking space, tanda kutip lengkung, dll. dipertahankan).
8. **Tidak ada `book.name` alternatif** — satu nama per kitab per versi.

---

## 9. Ukuran & bandwidth

Snapshot saat dokumen ini ditulis (106 versi live dari target 233):

- `dist/` total: **628 MB**, **6.704 file**
- Bundel offline rata-rata: **±1,3 MB/versi**
- Kitab di `books/`: median **35,8 KB**, terkecil 1,3 KB (3 Yohanes), terbesar **749 KB**
- Satu versi penuh (semua kitab): **±5,8 MB**
- Satu Alkitab penuh on-demand = 66 request kitab (atau 1.189 request kalau per pasal)

Hitungan kasar: membaca satu pasal = 1 request 5–60 KB. Impor offline = 1 request ±1,3 MB
(gzip) atau ±6 MB kalau diunduh per kitab tanpa kompresi HTTP tambahan.

---

## 10. Error, retry, dan batas

| Situasi | Arti | Tindakan klien |
|---|---|---|
| 200 + JSON | OK | pakai |
| 304 | tidak berubah | pakai cache |
| 404 pada kitab | kitab itu tidak ada di versi tsb (tidak dicantumkan di index) | jangan minta; jangan tampilkan |
| 404 pada versi | `code` salah/belum tersedia | refresh katalog |
| 5xx | gangguan CDN | retry 3×, backoff 2/4/8 dtk + jitter |
| timeout | jaringan lambat | retry dengan batas waktu naik, lalu fallback cache |
| 429 | (bukan dari Pages; kalau ada dari WAF) | berhenti 60 dtk, turunkan konkurensi |

Praktik aman:

- Maksimum **6 koneksi paralel** per perangkat untuk unduhan massal; untuk 1 layar cukup 2.
- Unduh kitab sesuai navigasi, bukan seluruh 66 di awal.
- Bundel offline: sekali per versi; cek hash sebelum impor ulang.
- Jangan retry 404 — tidak akan berubah.

---

## 11. FAQ

**Versi apa yang cocok untuk bahasa Indonesia?**
Cari `language: "id"` di `translations.json`. Saat snapshot ini: `amd` (Alkitab Mudah
Dibaca). TB/BIS/TL tidak tersedia di BibleGateway, jadi tidak ada di dataset.

**Kenapa `books_count` 66 tapi `chapters_count` 1.185?**
Versifikasi (pembagian pasal) tiap terjemahan beda. 1.189 hanya untuk kanon Protestan
standar Inggris. Selisih 4 pasal pada `lsg` = perbedaan penomoran, bukan data hilang.

**Apakah audio tersedia?**
Tidak. KJV + NKJV MP3 ada di mesin ini untuk pemakaian pribadi (℗ FCBH, lisensi personal),
tidak dipublikasikan. Dataset ini teks saja.

**Boleh pakai `If-Range`/HTTP Range?**
Tidak untuk `.json` hasil `.gz` yang disajikan dengan Content-Encoding; unduh utuh saja.
File bundel < 2 MB, jadi range tidak perlu.

**Apakah ada endpoint pencarian?**
Tidak. Cari di sisi klien (impor bundel ke SQLite + FTS, atau scan in-memory 31 rb ayat
≈ 20 ms di perangkat menengah).

**Kenapa `name` kitab bahasa Inggris padahal versinya Mandarin?**
Daftar nama lokal baru `en`/`id`/`es`. Untuk `zh`/`th`/`sv`/`tl` sengaja jatuh ke Inggris
daripada salah terjemah. Bisa ditambah di `pipeline/biblekit/canon.py:LOCALIZED`.

**Bagaimana tahu build terbaru?**
`manifest.json` → `generated_at`, `translations`, `chapters`, `bytes`. Angka itu berubah
setiap deploy.

---

## 12. Lisensi & atribusi

- Hak cipta teks tiap terjemahan milik penerbitnya. Dataset tidak menyertakan teks
  copyright notice per versi; kalau aplikasi dipublikasikan, ambil notice resmi dari
  penerbit dan tampilkan di layar "Tentang".
- Terjemahan domain publik (bebas): KJV, ASV, WEB, YLT, DARBY, WYC, DRA.
- Sisanya (NIV, ESV, NASB, NKJV, NLT, MSG, CSB, dsb.) berhak cipta; pemakaian pribadi/
  riset, bukan redistribusi komersial tanpa lisensi.
- Audio KJV/NKJV: ℗ Hosanna/Faith Comes By Hearing, lisensi pemakaian pribadi.

---

## 13. Dokumen lain

| Berkas | Isi |
|---|---|
| `README.md` | peta repo, cara build/scrape/deploy |
| `SCHEMA.md` | kontrak JSON lengkap + tabel 66 kitab + aturan validasi |
| `DEPLOY.md` | prosedur deploy Cloudflare Pages/Workers, verifikasi, rollback |
| `USAGE.md` | dokumen ini — referensi pemakaian untuk klien |
| `examples/` | klien contoh Python, JS, Kotlin |
