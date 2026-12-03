package com.example.data.storage

import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.content.IntentSender
import android.net.Uri
import android.os.Build
import android.provider.MediaStore
import com.example.data.local.MediaKind
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/**
 * Acceso a la galería real del dispositivo (MediaStore).
 *
 * Mover y borrar fotos que no ha creado la app exige el permiso explícito del usuario
 * (diálogo del sistema). Por eso se pide en lote con [buildWriteRequest] / [buildTrashRequest]
 * y la operación real se hace después, cuando el usuario acepta.
 */
interface GalleryStore {
    /** Disponible desde Android 11 (API 30): createWriteRequest/createTrashRequest. */
    val isSupported: Boolean

    suspend fun queryAll(): List<ScannedMediaMetadata>

    fun buildWriteRequest(uris: List<Uri>): IntentSender?

    /** Envía a la papelera del sistema (recuperable 30 días), no borra para siempre. */
    fun buildTrashRequest(uris: List<Uri>): IntentSender?

    /** Mueve el archivo a otra carpeta de la galería. Requiere permiso de escritura ya concedido. */
    suspend fun moveToAlbum(uri: Uri, albumName: String): Boolean
}

class MediaStoreGalleryStore(private val context: Context) : GalleryStore {

    private val resolver = context.contentResolver

    override val isSupported: Boolean
        get() = Build.VERSION.SDK_INT >= Build.VERSION_CODES.R

    override suspend fun queryAll(): List<ScannedMediaMetadata> = withContext(Dispatchers.IO) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return@withContext emptyList()
        val collection = MediaStore.Files.getContentUri(MediaStore.VOLUME_EXTERNAL)
        val projection = arrayOf(
            MediaStore.Files.FileColumns._ID,
            MediaStore.Files.FileColumns.MEDIA_TYPE,
            MediaStore.MediaColumns.DISPLAY_NAME,
            MediaStore.MediaColumns.MIME_TYPE,
            MediaStore.MediaColumns.SIZE,
            MediaStore.MediaColumns.DURATION,
            MediaStore.MediaColumns.DATE_TAKEN,
            MediaStore.MediaColumns.DATE_ADDED,
        )
        val selection = "${MediaStore.Files.FileColumns.MEDIA_TYPE} IN (?, ?)"
        val args = arrayOf(
            MediaStore.Files.FileColumns.MEDIA_TYPE_IMAGE.toString(),
            MediaStore.Files.FileColumns.MEDIA_TYPE_VIDEO.toString(),
        )
        val sort = "${MediaStore.MediaColumns.DATE_ADDED} DESC"

        val result = mutableListOf<ScannedMediaMetadata>()
        resolver.query(collection, projection, selection, args, sort)?.use { c ->
            val idIdx = c.getColumnIndexOrThrow(MediaStore.Files.FileColumns._ID)
            val typeIdx = c.getColumnIndexOrThrow(MediaStore.Files.FileColumns.MEDIA_TYPE)
            val nameIdx = c.getColumnIndexOrThrow(MediaStore.MediaColumns.DISPLAY_NAME)
            val mimeIdx = c.getColumnIndexOrThrow(MediaStore.MediaColumns.MIME_TYPE)
            val sizeIdx = c.getColumnIndexOrThrow(MediaStore.MediaColumns.SIZE)
            val durIdx = c.getColumnIndexOrThrow(MediaStore.MediaColumns.DURATION)
            val takenIdx = c.getColumnIndexOrThrow(MediaStore.MediaColumns.DATE_TAKEN)
            val addedIdx = c.getColumnIndexOrThrow(MediaStore.MediaColumns.DATE_ADDED)
            while (c.moveToNext()) {
                val id = c.getLong(idIdx)
                val isVideo = c.getInt(typeIdx) == MediaStore.Files.FileColumns.MEDIA_TYPE_VIDEO
                // URI de la colección concreta: createWriteRequest/TrashRequest no aceptan URIs de Files
                val uri = ContentUris.withAppendedId(
                    if (isVideo) MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL)
                    else MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL),
                    id
                )
                val taken = if (c.isNull(takenIdx)) 0L else c.getLong(takenIdx)
                result += ScannedMediaMetadata(
                    uriString = uri.toString(),
                    displayName = c.getString(nameIdx) ?: "archivo_$id",
                    mimeType = c.getString(mimeIdx) ?: if (isVideo) "video/*" else "image/*",
                    mediaKind = if (isVideo) MediaKind.VIDEO else MediaKind.IMAGE,
                    sizeBytes = if (c.isNull(sizeIdx)) 0L else c.getLong(sizeIdx),
                    durationMs = if (c.isNull(durIdx)) 0L else c.getLong(durIdx),
                    dateTakenMs = if (taken > 0) taken else c.getLong(addedIdx) * 1000,
                    isMediaStore = true,
                )
            }
        }
        result
    }

    // Comprobaciones de SDK en línea (no vía isSupported) para que lint verifique las APIs.
    override fun buildWriteRequest(uris: List<Uri>): IntentSender? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R || uris.isEmpty()) return null
        return MediaStore.createWriteRequest(resolver, uris).intentSender
    }

    override fun buildTrashRequest(uris: List<Uri>): IntentSender? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R || uris.isEmpty()) return null
        return MediaStore.createTrashRequest(resolver, uris, true).intentSender
    }

    override suspend fun moveToAlbum(uri: Uri, albumName: String): Boolean = withContext(Dispatchers.IO) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return@withContext false
        runCatching {
            val values = ContentValues().apply {
                // Pictures/ admite fotos y vídeos: así cada carpeta es un único álbum en la galería
                put(MediaStore.MediaColumns.RELATIVE_PATH, albumRelativePath(albumName))
            }
            resolver.update(uri, values, null, null) > 0
        }.getOrDefault(false)
    }

    companion object {
        fun albumRelativePath(albumName: String): String {
            val clean = albumName.replace(Regex("[\\\\/:*?\"<>|]"), "_").trim().trim('.').ifBlank { "General" }
            return "Pictures/SwipeFolio/$clean/"
        }
    }
}
