package com.example.data.drive

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okio.BufferedSink
import okio.source
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.io.InputStream
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.concurrent.TimeUnit

/** Error HTTP de la API de Drive. */
class DriveException(val code: Int, message: String) : IOException(message) {
    /** Token caducado o revocado: hay que volver a autorizar. */
    val isAuthError: Boolean get() = code == 401
}

/** Operaciones de Drive que necesita PicSwipe (con el permiso drive.file). */
interface DriveApi {
    /** Carpeta marcada con properties.aiglee_role = role. */
    suspend fun findFolderByRole(token: String, role: String): String?

    suspend fun createFolder(token: String, name: String, parentId: String?, role: String): String

    /** Archivo ya subido con esta clave (evita duplicados si una subida anterior se cortó). */
    suspend fun findFileByKey(token: String, key: String): String?

    suspend fun uploadFile(
        token: String,
        parentId: String,
        name: String,
        mimeType: String,
        sizeBytes: Long,
        createdTimeMs: Long?,
        key: String,
        open: () -> InputStream?
    ): String
}

/** Cliente REST de Drive v3 con OkHttp (sin la librería pesada de Google). */
class DriveRestClient(
    private val http: OkHttpClient = defaultClient,
    private val baseUrl: HttpUrl = "https://www.googleapis.com/".toHttpUrl()
) : DriveApi {

    override suspend fun findFolderByRole(token: String, role: String): String? =
        findFirst(token, "mimeType = '$FOLDER_MIME' and trashed = false and ${propertyClause(ROLE_PROPERTY, role)}")

    override suspend fun createFolder(token: String, name: String, parentId: String?, role: String): String =
        withContext(Dispatchers.IO) {
            val meta = JSONObject()
                .put("name", name)
                .put("mimeType", FOLDER_MIME)
                .put("properties", JSONObject().put(ROLE_PROPERTY, role))
            if (parentId != null) meta.put("parents", JSONArray().put(parentId))
            val url = baseUrl.newBuilder().addPathSegments("drive/v3/files")
                .addQueryParameter("fields", "id").build()
            val request = Request.Builder().url(url).bearer(token)
                .post(meta.toString().toRequestBody(JSON))
                .build()
            executeJson(request).getString("id")
        }

    override suspend fun findFileByKey(token: String, key: String): String? =
        findFirst(token, "trashed = false and ${propertyClause(KEY_PROPERTY, key)}")

    override suspend fun uploadFile(
        token: String,
        parentId: String,
        name: String,
        mimeType: String,
        sizeBytes: Long,
        createdTimeMs: Long?,
        key: String,
        open: () -> InputStream?
    ): String = withContext(Dispatchers.IO) {
        require(sizeBytes > 0) { "Se necesita el tamaño del archivo para la subida reanudable" }
        val meta = JSONObject()
            .put("name", name)
            .put("parents", JSONArray().put(parentId))
            .put("properties", JSONObject().put(KEY_PROPERTY, key))
        // createdTime con la fecha de captura: si la foto no tiene EXIF, AIGlee la usa para colocarla
        if (createdTimeMs != null && createdTimeMs > 0) meta.put("createdTime", rfc3339(createdTimeMs))

        // 1) Abrir sesión de subida reanudable (sirve para vídeos grandes)
        val initUrl = baseUrl.newBuilder().addPathSegments("upload/drive/v3/files")
            .addQueryParameter("uploadType", "resumable")
            .addQueryParameter("fields", "id").build()
        val init = Request.Builder().url(initUrl).bearer(token)
            .header("X-Upload-Content-Type", mimeType)
            .header("X-Upload-Content-Length", sizeBytes.toString())
            .post(meta.toString().toRequestBody(JSON))
            .build()
        val sessionUrl = http.newCall(init).execute().use { resp ->
            if (!resp.isSuccessful) throw DriveException(resp.code, "Drive ${resp.code}: ${resp.body?.string()?.take(300)}")
            resp.header("Location") ?: throw IOException("Drive no devolvió la URL de subida")
        }

        // 2) Enviar el contenido en streaming
        val body = object : RequestBody() {
            override fun contentType() = mimeType.toMediaTypeOrNull()
            override fun contentLength() = sizeBytes
            override fun writeTo(sink: BufferedSink) {
                val input = open() ?: throw IOException("No se puede leer el archivo")
                input.source().use { sink.writeAll(it) }
            }
        }
        executeJson(Request.Builder().url(sessionUrl).put(body).build()).getString("id")
    }

    private suspend fun findFirst(token: String, query: String): String? = withContext(Dispatchers.IO) {
        val url = baseUrl.newBuilder().addPathSegments("drive/v3/files")
            .addQueryParameter("q", query)
            .addQueryParameter("fields", "files(id)")
            .addQueryParameter("pageSize", "1")
            .addQueryParameter("spaces", "drive")
            .build()
        val files = executeJson(Request.Builder().url(url).bearer(token).get().build()).optJSONArray("files")
        files?.optJSONObject(0)?.optString("id")?.takeIf { it.isNotEmpty() }
    }

    private fun executeJson(request: Request): JSONObject = http.newCall(request).execute().use { resp ->
        val text = resp.body?.string().orEmpty()
        if (!resp.isSuccessful) throw DriveException(resp.code, "Drive ${resp.code}: ${text.take(300)}")
        JSONObject(text)
    }

    private fun Request.Builder.bearer(token: String) = header("Authorization", "Bearer $token")

    companion object {
        const val FOLDER_MIME = "application/vnd.google-apps.folder"
        /** Propiedad pública: el backend AIGlee busca la bandeja por ella, no por nombre. */
        const val ROLE_PROPERTY = "aiglee_role"
        const val KEY_PROPERTY = "picswipe_key"
        private val JSON = "application/json; charset=UTF-8".toMediaType()

        private val defaultClient: OkHttpClient by lazy {
            OkHttpClient.Builder()
                .connectTimeout(30, TimeUnit.SECONDS)
                .readTimeout(2, TimeUnit.MINUTES)
                .writeTimeout(10, TimeUnit.MINUTES) // vídeos grandes con mala conexión
                .build()
        }

        /** Cláusula `properties has {...}` con el valor escapado según la sintaxis de Drive. */
        fun propertyClause(key: String, value: String): String {
            val escaped = value.replace("\\", "\\\\").replace("'", "\\'")
            return "properties has { key='$key' and value='$escaped' }"
        }

        fun rfc3339(ms: Long): String =
            SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US)
                .apply { timeZone = TimeZone.getTimeZone("UTC") }
                .format(Date(ms))
    }
}
