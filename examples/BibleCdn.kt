// BibleCdn.kt — reference client for bible-data CDN (Kotlin / Android)
// Dependencies:
//   implementation("com.squareup.okhttp3:okhttp:4.12.0")
//   implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")
// ponytail: snippet, not a Gradle module.

package dev.anyadata.bible

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import okio.BufferedSource
import okio.GzipSource
import okio.buffer
import okio.sink
import okhttp3.OkHttpClient
import okhttp3.Request

const val BASE = "https://bible-data-eob.pages.dev"

val json = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
}

@Serializable
data class Catalog(val schema_version: Int, val updated_at: String, val translations: List<Translation>)

@Serializable
data class Translation(
    val code: String,
    val abbreviation: String,
    val name: String,
    val language: String,
    val canon: String,
    @SerialName("index_file") val indexFile: String,
    @SerialName("offline_bundle") val offlineBundle: String,
    @SerialName("offline_size_bytes") val offlineSizeBytes: Long? = null,
    @SerialName("books_count") val booksCount: Int,
    @SerialName("chapters_count") val chaptersCount: Int,
    @SerialName("verses_count") val versesCount: Int,
)

@Serializable
data class TranslationIndex(
    @SerialName("translation_code") val translationCode: String,
    val abbreviation: String,
    val language: String,
    @SerialName("schema_version") val schemaVersion: Int,
    @SerialName("updated_at") val updatedAt: String,
    val books: List<BookEntry>,
)

@Serializable
data class BookEntry(
    val id: Int,
    val code: String,
    val name: String,
    val testament: String,
    val chapters: Int,
    val file: String,
    @SerialName("size_bytes") val sizeBytes: Long,
    val sha256: String,
)

@Serializable
data class BookFile(
    @SerialName("translation_code") val translationCode: String,
    @SerialName("book_id") val bookId: Int,
    val code: String,
    val name: String,
    val testament: String,
    val chapters: List<Chapter>,
)

@Serializable
data class Chapter(val chapter: Int, val verses: List<Verse>)

@Serializable
data class Verse(
    val verse: Int,
    val text: String,
)

class BibleCdn(
    private val client: OkHttpClient = OkHttpClient(),
) {
    private fun get(path: String, etag: String? = null): Pair<String, String>? {
        val builder = Request.Builder().url("$BASE/${path.trimStart('/')}")
        if (etag != null) builder.header("If-None-Match", etag)
        client.newCall(builder.build()).execute().use { resp ->
            if (resp.code == 304) return null
            if (!resp.isSuccessful) throw IllegalStateException("HTTP ${resp.code} for $path")
            return resp.body!!.string() to (resp.header("ETag") ?: "")
        }
    }

    fun catalog(etag: String? = null): Catalog? {
        val fresh = get("translations.json", etag) ?: return null
        return json.decodeFromString(fresh.first)
    }

    fun index(translation: Translation): TranslationIndex {
        val body = get(translation.indexFile)?.first
            ?: throw IllegalStateException("index.json missing for ${translation.code}")
        return json.decodeFromString(body)
    }

    fun chapter(translation: Translation, bookCode: String, chapter: Int): Chapter {
        val path = "${translation.code}/books/${bookCode.uppercase()}.json"
        val body = get(path)?.first ?: throw IllegalStateException("HTTP 404 $path")
        val book = json.decodeFromString<BookFile>(body)
        return book.chapters.firstOrNull { it.chapter == chapter }
            ?: throw NoSuchElementException("${book.code} $chapter")
    }

    /**
     * Offline bundle: one JSON line per chapter, GZIP. Parses line by line so a
     * 1.3 MB bundle never becomes a 5 MB in-memory object graph.
     */
    fun importBundle(
        translation: Translation,
        onChapter: (ChapterRow) -> Unit,
        onDone: (Int) -> Unit = {},
    ) {
        val request = Request.Builder().url("$BASE/${translation.offlineBundle}").build()
        val count = client.newCall(request).execute().use { resp ->
            require(resp.isSuccessful) { "HTTP ${resp.code}" }
            val source: BufferedSource = GzipSource(resp.body!!.source()).buffer()
            var n = 0
            while (true) {
                val line = source.readUtf8Line() ?: break
                if (line.isBlank()) continue
                val obj = json.parseToJsonElement(line).jsonObject
                val verses = obj["verses"]!!.jsonArray.map { pair ->
                    pair.jsonArray.let { it[0].jsonPrimitive.int to it[1].jsonPrimitive.content }
                }
                onChapter(
                    ChapterRow(
                        translationCode = obj["translation_code"]!!.jsonPrimitive.content,
                        bookId = obj["book_id"]!!.jsonPrimitive.int,
                        code = obj["code"]!!.jsonPrimitive.content,
                        bookName = obj["name"]!!.jsonPrimitive.content,
                        testament = obj["testament"]!!.jsonPrimitive.content,
                        chapter = obj["chapter"]!!.jsonPrimitive.int,
                        verses = verses,
                    )
                )
                n++
            }
            n
        }
        onDone(count)
    }
}

data class ChapterRow(
    val translationCode: String,
    val bookId: Int,
    val code: String,
    val bookName: String,
    val testament: String,
    val chapter: Int,
    val verses: List<Pair<Int, String>>,
)

// Room sketch:
// @Entity(tableName = "verses", primaryKeys = ["translationCode", "bookId", "chapter", "verse"])
// data class VerseEntity(
//     val translationCode: String, val bookId: Int, val code: String,
//     val bookName: String, val testament: String,
//     val chapter: Int, val verse: Int, val text: String,
// )
// @Dao interface VerseDao {
//     @Insert(onConflict = OnConflictStrategy.REPLACE)) suspend fun insertAll(rows: List<VerseEntity>)
//     @Query("SELECT * FROM verses WHERE translationCode = :t AND bookId = :b AND chapter = :c ORDER BY verse")
//     suspend fun chapter(t: String, b: Int, c: Int): List<VerseEntity>
// }
