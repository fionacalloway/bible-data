// fetch.js — reference client for bible-data CDN (browser / Node 18+)
// Run: node fetch.js nkjv JHN 3

const BASE = process.env.BIBLE_BASE || "https://bible-data-eob.pages.dev";

async function catalog({ etag } = {}) {
  const resp = await fetch(`${BASE}/translations.json`, {
    headers: etag ? { "If-None-Match": etag } : {},
  });
  if (resp.status === 304) return { notModified: true, etag };
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return { data: await resp.json(), etag: resp.headers.get("etag") };
}

async function index(translation) {
  const resp = await fetch(`${BASE}/${translation.index_file}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

async function chapter(translation, bookCode, number) {
  const resp = await fetch(`${BASE}/${translation.code}/books/${bookCode.toUpperCase()}.json`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const book = await resp.json();
  const found = book.chapters.find((c) => c.chapter === number);
  if (!found) throw new Error(`no ${bookCode} ${number} in ${translation.code}`);
  return found.verses;
}

// Offline bundle: gunzip via DecompressionStream, parse line by line.
async function bundle(translation, onChapter) {
  const resp = await fetch(`${BASE}/${translation.offline_bundle}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const stream = resp.body.pipeThrough(new DecompressionStream("gzip"));
  const reader = stream.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let cut;
    while ((cut = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, cut).trim();
      buffer = buffer.slice(cut + 1);
      if (line) onChapter(JSON.parse(line));
    }
  }
  if (buffer.trim()) onChapter(JSON.parse(buffer));
}

(async () => {
  const [code = "nkjv", book = "JHN", chapterNo = "3"] = process.argv.slice(2);
  const { data } = await catalog();
  const translation = data.translations.find(
    (item) => item.code === code.toLowerCase() || item.abbreviation.toLowerCase() === code.toLowerCase()
  );
  if (!translation) throw new Error(`unknown version ${code}`);
  console.log(translation.code, translation.abbreviation, translation.language, translation.chapters_count);

  const verses = await chapter(translation, book, Number(chapterNo));
  for (const verse of verses) console.log(`${chapterNo}:${verse.verse}  ${verse.text}`);
})().catch((err) => {
  console.error("FAILED:", err.message);
  process.exit(1);
});
