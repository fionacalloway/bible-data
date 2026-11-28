# SCHEMA — Bible Dataset JSON Contract (v1)

Kontrak data untuk aplikasi Android (dan klien lain) yang mengambil Alkitab dari
static hosting / CDN. Data **tidak** dibundel ke APK/AAB: aplikasi membaca katalog,
mengunduh per kitab (mode on-demand), atau mengimpor satu bundel (mode offline).

- `schema_version` saat ini: **1**
- Encoding: **UTF-8 tanpa BOM**
- JSON: **minified** (tanpa spasi) secara default; `--pretty` hanya untuk inspeksi
- Urutan: kitab menurut kanon, pasal menaik, ayat menaik

---

## 1. Direktori output

```text
dist/
├── translations.json              # katalog semua terjemahan
└── {translation_code}/
    ├── index.json                 # daftar kitab + metadata cache
    ├── books/
    │   ├── GEN.json               # 1 kitab lengkap
    │   ├── EXO.json
    │   └── ...
    └── full.jsonl.gz              # bundel offline (JSONL + GZIP)
```

- `{translation_code}`: huruf kecil, tanpa spasi (`kjv`, `nkjv`, `rvr1960`, `ccb`).
  Nama file kitab memakai kode USFM huruf besar (`GEN.json`).
- Semua ukuran dalam **byte**, semua hash `sha256` dalam **hex huruf kecil**.

---

## 2. `dist/translations.json`

```json
{
  "schema_version": 1,
  "updated_at": "2026-11-29",
  "translations": [
    {
      "code": "kjv",
      "abbreviation": "KJV",
      "name": "King James Version (KJV)",
      "language": "en",
      "canon": "protestant",
      "index_file": "kjv/index.json",
      "offline_bundle": "kjv/full.jsonl.gz",
      "offline_size_bytes": 1293557,
      "books_count": 66,
      "chapters_count": 1189,
      "verses_count": 31101
    }
  ]
}
```

| Field | Tipe | Wajib | Keterangan |
|---|---|---:|---|
| `schema_version` | int | ya | Versi kontrak; naikkan bila ada breaking change |
| `updated_at` | string `YYYY-MM-DD` | ya | Tanggal build (UTC) |
| `translations[]` | array | ya | Terurut menurut `code` |
| `code` | string | ya | Kode terjemahan, huruf kecil, unik |
| `abbreviation` | string | ya | Label pendek untuk UI (`KJV`, `TB`, `RVR1960`) |
| `name` | string | ya | Nama panjang untuk UI |
| `language` | string | ya | ISO 639-1 (`en`, `id`, `es`, `zh`) |
| `canon` | string | ya | `protestant` \| `catholic` \| `orthodox` |
| `index_file` | string | ya | Path relatif dari root `dist/` |
| `offline_bundle` | string | ya | Path relatif dari root `dist/` |
| `offline_size_bytes` | int | ya | Ukuran file `full.jsonl.gz` (byte) |
| `books_count` | int | ya | Jumlah kitab yang tersedia (bukan jumlah kanon) |
| `chapters_count` | int | ya | Jumlah pasal yang tersedia |
| `verses_count` | int | ya | Jumlah ayat yang tersedia |

Catatan: terjemahan PB-saja (`msg`, `nkjv`, `phillips`) memakai `books_count: 27`;
tidak ada field tambahan, aplikasi menyimpulkan cakupan dari `index.json`.

---

## 3. `dist/{code}/index.json`

```json
{
  "translation_code": "kjv",
  "abbreviation": "KJV",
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
      "size_bytes": 242802,
      "sha256": "9e87540c2fb055c8fa18eb3445012f4db123da1a43a07a..."
    }
  ]
}
```

| Field | Tipe | Keterangan |
|---|---|---|
| `books[]` | array | Urut naik menurut `id` (1..66) |
| `id` | int | ID kanonik 1–66, tetap lintas terjemahan & bahasa |
| `code` | string | Kode USFM 3 huruf, unik |
| `name` | string | Nama kitab dalam bahasa terjemahan |
| `testament` | string | `OT` atau `NT` |
| `chapters` | int | Jumlah pasal yang tersedia di file kitab |
| `file` | string | Path relatif dari `dist/{code}/` |
| `size_bytes` | int | Ukuran file byte |
| `sha256` | string | Integritas & kunci cache |

`chapters` adalah jumlah pasal yang **ada**, bukan jumlah pasal kanonik. Versi dengan
pasal yang sengaja dihilangkan (mis. ayat/pasal yang tidak ada pada naskah kritis)
akan tampil lebih kecil; klien tidak boleh mengasumsikan 1..N selalu lengkap.

---

## 4. `dist/{code}/books/{CODE}.json`

```json
{
  "translation_code": "kjv",
  "book_id": 1,
  "code": "GEN",
  "name": "Genesis",
  "testament": "OT",
  "chapters": [
    {
      "chapter": 1,
      "verses": [
        { "verse": 1, "text": "In the beginning God created the heaven and the earth." }
      ]
    }
  ]
}
```

| Field | Tipe | Keterangan |
|---|---|---|
| `translation_code` | string | Sama dengan folder |
| `book_id` | int | 1–66, kanonik |
| `code` | string | USFM, sama dengan nama file |
| `name` | string | Nama lokal terjemahan |
| `testament` | string | `OT` \| `NT` |
| `chapters[]` | array | **Terurut naik** menurut `chapter` |
| `chapters[].chapter` | int | 1-based, tanpa key string |
| `chapters[].verses[]` | array | **Terurut naik** menurut `verse` |
| `verses[].verse` | int | 1-based; celah dimungkinkan (lihat §9) |
| `verses[].text` | string | Teks bersih, UTF-8, tidak kosong |

Mode on-demand: aplikasi cukup mengunduh satu file ini (~5–270 KB) untuk membaca
satu kitab, lalu menyimpan `sha256` sebagai kunci cache.

---

## 5. `dist/{code}/full.jsonl.gz`

Satu baris = satu pasal, UTF-8, dipisah `\n`, di-GZIP (deterministik: `mtime=0`,
level 9). Urutan: kitab kanonik 1..66, pasal menaik.

```json
{"translation_code":"kjv","book_id":1,"code":"GEN","name":"Genesis","testament":"OT","chapter":1,"verses":[[1,"In the beginning ..."],[2,"And the earth ..."]]}
```

| Field | Tipe | Keterangan |
|---|---|---|
| `translation_code` | string | Kode terjemahan |
| `book_id` | int | 1–66 |
| `code` | string | USFM 3 huruf |
| `name` | string | Nama lokal kitab (diulang per baris agar impor mandiri) |
| `testament` | string | `OT` \| `NT` |
| `chapter` | int | Nomor pasal |
| `verses` | array | Pasangan ringkas `[verse:int, text:string]`, terurut |

Perbedaan bentuk `verses` antara §4 (objek) dan §5 (array) disengaja: file JSON
per kitab dioptimalkan untuk kejelasan, JSONL dioptimalkan untuk stream parsing
dan ukuran. Model Android dianjurkan memakai satu representasi internal
(`Verse(no: Int, text: String)`) dengan dua `JsonAdapter` input.

Kontrak integritas minimum saat impor:

1. Bunyikan `GZIPInputStream` → `BufferedReader` (UTF-8), jangan `readText()` penuh.
2. Tiap baris wajib berhasil di-parse sebagai objek JSON; baris rusak = impor gagal.
3. Tolak impor bila `chapter` duplikat dalam satu `book_id`.
4. Versi skema hilang/lebih besar dari yang didukung → tolak sebelum impor.

---

## 6. Kode kitab (ID kanonik, USFM)

Tabel pemetaan lengkap ada di `pipeline/biblekit/canon.py` (`BOOKS`), dan dipakai
oleh pipeline untuk mengubah nama kitab sumber apa pun menjadi `book_id`.

| id | code | testament | chapters | English |
|---:|---|---|---:|---|
| 1 | GEN | OT | 50 | Genesis |
| 2 | EXO | OT | 40 | Exodus |
| 3 | LEV | OT | 27 | Leviticus |
| 4 | NUM | OT | 36 | Numbers |
| 5 | DEU | OT | 34 | Deuteronomy |
| 6 | JOS | OT | 24 | Joshua |
| 7 | JDG | OT | 21 | Judges |
| 8 | RUT | OT | 4 | Ruth |
| 9 | 1SA | OT | 31 | 1 Samuel |
| 10 | 2SA | OT | 24 | 2 Samuel |
| 11 | 1KI | OT | 22 | 1 Kings |
| 12 | 2KI | OT | 25 | 2 Kings |
| 13 | 1CH | OT | 29 | 1 Chronicles |
| 14 | 2CH | OT | 36 | 2 Chronicles |
| 15 | EZR | OT | 10 | Ezra |
| 16 | NEH | OT | 13 | Nehemiah |
| 17 | EST | OT | 10 | Esther |
| 18 | JOB | OT | 42 | Job |
| 19 | PSA | OT | 150 | Psalm |
| 20 | PRO | OT | 31 | Proverbs |
| 21 | ECC | OT | 12 | Ecclesiastes |
| 22 | SNG | OT | 8 | Song of Solomon |
| 23 | ISA | OT | 66 | Isaiah |
| 24 | JER | OT | 52 | Jeremiah |
| 25 | LAM | OT | 5 | Lamentations |
| 26 | EZK | OT | 48 | Ezekiel |
| 27 | DAN | OT | 12 | Daniel |
| 28 | HOS | OT | 14 | Hosea |
| 29 | JOL | OT | 3 | Joel |
| 30 | AMO | OT | 9 | Amos |
| 31 | OBA | OT | 1 | Obadiah |
| 32 | JON | OT | 4 | Jonah |
| 33 | MIC | OT | 7 | Micah |
| 34 | NAM | OT | 3 | Nahum |
| 35 | HAB | OT | 3 | Habakkuk |
| 36 | ZEP | OT | 3 | Zephaniah |
| 37 | HAG | OT | 2 | Haggai |
| 38 | ZEC | OT | 14 | Zechariah |
| 39 | MAL | OT | 4 | Malachi |
| 40 | MAT | NT | 28 | Matthew |
| 41 | MRK | NT | 16 | Mark |
| 42 | LUK | NT | 24 | Luke |
| 43 | JHN | NT | 21 | John |
| 44 | ACT | NT | 28 | Acts |
| 45 | ROM | NT | 16 | Romans |
| 46 | 1CO | NT | 16 | 1 Corinthians |
| 47 | 2CO | NT | 13 | 2 Corinthians |
| 48 | GAL | NT | 6 | Galatians |
| 49 | EPH | NT | 6 | Ephesians |
| 50 | PHP | NT | 4 | Philippians |
| 51 | COL | NT | 4 | Colossians |
| 52 | 1TH | NT | 5 | 1 Thessalonians |
| 53 | 2TH | NT | 3 | 2 Thessalonians |
| 54 | 1TI | NT | 6 | 1 Timothy |
| 55 | 2TI | NT | 4 | 2 Timothy |
| 56 | TIT | NT | 3 | Titus |
| 57 | PHM | NT | 1 | Philemon |
| 58 | HEB | NT | 13 | Hebrews |
| 59 | JAS | NT | 5 | James |
| 60 | 1PE | NT | 5 | 1 Peter |
| 61 | 2PE | NT | 3 | 2 Peter |
| 62 | 1JN | NT | 5 | 1 John |
| 63 | 2JN | NT | 1 | 2 John |
| 64 | 3JN | NT | 1 | 3 John |
| 65 | JUD | NT | 1 | Jude |
| 66 | REV | NT | 22 | Revelation |

Total kanon Protestan: **1.189 pasal**.

`name` yang dipakai pipeline berasal dari `canon.LOCALIZED[language]` bila bahasa
tersedia (`en`, `id`, `es`), jika tidak dari nama sumber. Alias nama (`Genesis`,
`Kejadian`, `Génesis`, `1 John`, `1 Yohanes`, `use of caps/spasi/titik`) dinormalisasi
sebelum lookup — lihat `pipeline/biblekit/model.py:norm_key`.

---

## 7. Versi skema & perubahan

- Tambah field opsional: `schema_version` tetap.
- Ubah tipe/hapus field/ubah arti field: `schema_version` naik, aplikasi lama wajib
  menolak data baru (cek di `translations.json` sebelum unduh).
- Kontrak ini juga berlaku untuk `full.jsonl.gz`: setiap baris memuat field yang
  sama dengan §5.

---

## 8. Strategi cache & update (untuk klien)

1. `GET translations.json` — cache pendek (5 menit) dengan `ETag`/`If-None-Match`.
2. `GET {code}/index.json` — cache pendek; bandingkan `updated_at`.
3. `GET {code}/books/{CODE}.json` — unduh hanya bila `sha256` berubah; simpan dengan
   nama `{CODE}.{sha256}.json`, buang versi lama. Path ber-hash boleh dianggap
   immutable dan di-cache selamanya.
4. `GET {code}/full.jsonl.gz` — sekali per `offline_bundle`; verifikasi `sha256` dari
   `index.json`... **catatan**: v1 belum menerbitkan sha256 bundel di katalog. Bila
   butuh, hitung hash dari file yang diunduh dan simpan sebagai kunci versi lokal,
   atau tunggu `schema_version` 2 yang menambahkan `offline_sha256`.
5. Tidak ada file yang boleh diandalkan "selalu ada": klien menangani 404 dengan
   fallback ke bundel penuh.

### Ukuran referensi (60 terjemahan, build v1)

- Total `dist/` ± 155 MB (buku JSON + bundel GZIP)
- Rata-rata bundel per terjemahan ± 1,29 MB
- Kitab terbesar: Mazmur ± 268 KB (JSON), terkecil: Filemon ± 1,9 KB

---

## 9. Aturan validasi

Pipeline menolak/menandai:

| Aturan | Aksi |
|---|---|
| Nama kitab tak dikenal | **error**, file terjemahan dilewati untuk kitab itu |
| Pasal duplikat dalam satu kitab | **error**, duplikat dibuang |
| Ayat duplikat dalam satu pasal | **error**, duplikat dibuang |
| Nomor ayat bukan integer / tak bisa di-parse | **error**, ayat dibuang |
| Teks kosong / whitespace saja | **warning**, ayat dibuang (`dropped_empty`) |
| Pasal kosong | **warning**, tetap ditulis |
| Celah pasal dibanding kanon | **warning**, ditulis di laporan |
| Kitab hilang dibanding kanon | **warning**, ditulis di laporan |
| Urutan pasal/ayat tak menaik | **dinormalisasi** (sort), bukan error |

Nomor ayat yang **tidak berurutan** (mis. 13 lalu 15 karena ayat 14 digabung)
dianggap sah; yang dilarang hanya duplikat dan urutan menurun. Nomor ayat 0
ditolak.

Laporan build lengkap ditulis bila `--report` dipakai:

```bash
python3 -m pipeline.biblekit.build --src data --out dist --report dist/_report.json
```

---

## 10. Contoh klien (Kotlin)

```kotlin
@Serializable
data class Verse(val verse: Int, val text: String)

@Serializable
data class Chapter(val chapter: Int, val verses: List<Verse>)

@Serializable
data class BookFile(
    @SerialName("translation_code") val translationCode: String,
    @SerialName("book_id") val bookId: Int,
    val code: String,
    val name: String,
    val testament: String,
    val chapters: List<Chapter>,
)
```

Bundel JSONL:

```kotlin
gzip.useGunzip {
    bufferedReader(Charsets.UTF_8).lineSequence()
        .filter { it.isNotBlank() }
        .forEach { line ->
            val row = json.decodeFromString<BundleRow>(line)   // verses: List<List<JsonElement>>
            db.verseDao().insertAll(row.toEntities())
        }
}
```

---

## 11. Menambah terjemahan baru

1. Taruh dump sumber di `data/<KODE>.jsonl` (satu baris per pasal:
   `{"version","book","chapter","verses":[{"verse","text"}]}`).
2. Tambahkan entri ke `data/versions_60.json`: `{"code","name","lang"}`.
   `lang` boleh nama bahasa Indonesia (`Inggris`, `Spanyol`, ...) — pipeline
   memetakan ke ISO 639-1 lewat `biblekit/canon.py:LANG_CODES`.
3. Format lain (JSON per kitab, XML, dsb.) cukup menambah modul parser di
   `pipeline/biblekit/sources/` yang meng-yield `(nama_kitab, pasal, list_ayat)`.
4. Jalankan:

```bash
python3 -m pipeline.biblekit.build --src data --out dist --only kode_baru
```

Parser input dan generator output terpisah: `sources/*` hanya membaca berkas,
`build.py` memegang normalisasi, validasi, dan penulisan kontrak.

## 12. Perintah build & verifikasi

```bash
# semua terjemahan, minified (default)
python3 -m pipeline.biblekit.build --src data --out dist --report dist/_report.json

# satu/beberapa terjemahan, JSON cantik untuk inspeksi
python3 -m pipeline.biblekit.build --src data --out dist --pretty --only kjv,esv

# tanpa bundel JSONL (hanya index + books)
python3 -m pipeline.biblekit.build --src data --out dist --no-bundle

# verifikasi hasil: hash, urutan, hitungan katalog vs isi, integritas GZIP
python3 pipeline/verify_dist.py
```

`verify_dist.py` mencetak `problems: 0` bila seluruh file konsisten dengan
`index.json` dan `translations.json`.

## 13. Catatan kualitas data

- Sumber BibleGateway menyisipkan blok navigasi/iklan di dalam `<span>` ayat
  terakhir tiap pasal (`Next <Kitab> <pasal>`, `dropdown`, `Our Price:`, dst).
  Blok itu sudah dibersihkan dari `data/*.jsonl`; sisa 5 ayat kosong adalah ayat
  yang memang dihilangkan dalam naskah kritis WEB (Luk 17:36; Why 8:37; Why
  15:34; Why 24:7; Rom 16:25) dan **tidak** ditulis ke output.
- Nama kitab lokal tersedia untuk `en`, `id`, `es`. Bahasa lain memakai nama
  Inggris sampai daftar lokal ditambahkan di `canon.LOCALIZED`.
- NABRE hanya 3 pasal Maleakhi (BG menggabungkan 3:19–24 ke pasal 3); jumlah
  pasal di `index.json` mencerminkan kenyataan itu, bukan kanon 4 pasal.
- MSG punya 66 kitab tetapi hanya 12.795 ayat bertanda (versifikasi parafrase
  menghilangkan nomor ayat pada banyak paragraf); jangan anggap celah = data hilang.
- PHILLIPS dan WE adalah Perjanjian Baru saja (`books_count: 27`).

---

## 14. Arsitektur pipeline

```text
data/*.jsonl  ──┐
                ├─► sources/gateway_jsonl.py ─┐
frontend/*.gz ──┘                              ├─► normalize (build.py) ─► writers (build.py) ─► dist/
data/versions_all.json (katalog) ──────────────┘
```

- **Parser input** (`pipeline/biblekit/sources/`): satu modul per format, hanya
  membaca dan meng-yield `(nama_kitab, pasal, [{verse,text}])`. Tidak tahu soal
  ID kanonik, tidak menulis file.
- **Normalisasi** (`build.py:Translation.parse_source`): resolve nama kitab →
  `book_id`, merge fragmen ayat dobel, buang teks kosong, urutkan.
- **Validasi** (`validate()`): celah pasal, kitab hilang, pasal kosong → warning;
  nama kitab tak dikenal, duplikat → error.
- **Generator** (`book_payload`, `bundle_lines`, `write_file`): bentuk JSON
  final, minified/pretty, GZIP deterministik (`mtime=0`), sha256 per file.
- **Auditor** (`pipeline/verify_dist.py`): baca ulang `dist/` dan bandingkan
  dengan katalog — hash, ukuran, urutan, integritas GZIP.

Untuk menambah format sumber (mis. USFM, OSIS, CSV): buat modul di `sources/`
yang meng-yield tuple yang sama, lalu daftarkan di
`sources/__init__.py:PARSERS`. Generator dan kontrak tidak perlu disentuh.

## 15. Bahasa & kode terjemahan

- `code` di `translations.json` = kode terjemahan BibleGateway huruf kecil
  (`kjv`, `nkjv`, `rvr1960`, `ccb`), unik dan dipakai sebagai nama folder.
- `language` = kode bahasa huruf kecil. Untuk 233 versi katalog, nilainya
  diambil dari kode bahasa BibleGateway; mayoritas ISO 639-1 (`en`, `es`, `zh`,
  `id`), selebihnya ISO 639-3 (`cco`, `kek`, `usp`, `twi`, `grc`, …).
  Nama kitab lokal tersedia `en`, `id`, `es`; bahasa lain memakai
  nama Inggris sampai daftar lokal ditambahkan di `canon.LOCALIZED`.

## 16. Hosting

`dist/` sengaja tidak di-commit. Hosting yang dipakai: **Cloudflare Pages**
(`https://bible-data-eob.pages.dev`), 20.000 file per deployment, 25 MiB per file,
tanpa biaya egress. `_headers` di akar `dist/` mengatur CORS (`Access-Control-Allow-Origin: *`)
dan tipe konten.

Catatan cache: Pages mengirim aset dengan `Cache-Control: public, max-age=0, must-revalidate`
plus **ETag** kuat. Nilai `Cache-Control` kustom di `_headers` tidak dipakai untuk aset
statis, jadi aplikasi tidak boleh mengandalkan umur cache HTTP. Strategi yang dipakai:
HTTP hanya untuk revalidasi (304), cache nyata di aplikasi memakai **sha256** per kitab
dari `index.json`.

Prosedur lengkap (build → audit → deploy → verifikasi → rollback):
lihat `DEPLOY.md`.
Aplikasi Android memakai `translations.json` sebagai entrypoint dan menyusun URL
relatif dari `index_file` / `offline_bundle` di dalamnya, jadi pindah domain cukup
mengganti satu konstanta.
