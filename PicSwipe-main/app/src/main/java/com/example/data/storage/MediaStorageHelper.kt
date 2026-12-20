package com.example.data.storage

import android.content.ContentResolver
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.DocumentsContract
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.util.LruCache
import androidx.core.content.FileProvider
import com.example.data.local.MediaItemEntity
import com.example.data.local.MediaKind
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.util.UUID

data class ScannedMediaMetadata(
    val uriString: String,
    val localCopyPath: String? = null,
    val displayName: String,
    val mimeType: String,
    val mediaKind: MediaKind,
    val sizeBytes: Long,
    val durationMs: Long,
    val dateTakenMs: Long? = null,
    val isMediaStore: Boolean = false
)

class MediaStorageHelper(private val context: Context) {

    private val resolver: ContentResolver = context.contentResolver

    // Bounded by 16 MB (stored in KB) to prevent OutOfMemoryError on 4K video thumbnails.
    private val videoThumbCache = object : LruCache<String, Bitmap>(16 * 1024) {
        override fun sizeOf(key: String, value: Bitmap): Int {
            return (value.allocationByteCount / 1024).coerceAtLeast(1)
        }
    }

    private val limitedIoDispatcher = Dispatchers.IO.limitedParallelism(4)

    fun takePersistableReadPermission(uri: Uri): Boolean {
        return try {
            resolver.takePersistableUriPermission(
                uri,
                Intent.FLAG_GRANT_READ_URI_PERMISSION
            )
            resolver.persistedUriPermissions.any { it.uri == uri && it.isReadPermission }
        } catch (_: SecurityException) {
            false
        } catch (_: IllegalArgumentException) {
            false
        }
    }

    fun takePersistableReadWritePermission(uri: Uri) {
        try {
            val flags = Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            resolver.takePersistableUriPermission(uri, flags)
        } catch (_: SecurityException) {
            takePersistableReadPermission(uri)
        } catch (_: IllegalArgumentException) {
        }
    }

    fun getSafTreeDisplayName(treeUri: Uri): String {
        val docId = runCatching { DocumentsContract.getTreeDocumentId(treeUri) }.getOrNull()
        val rawName = docId?.substringAfterLast(':')?.substringAfterLast('/')?.takeIf { it.isNotBlank() }
        if (rawName != null) return rawName

        val treeDocUri = runCatching {
            DocumentsContract.buildDocumentUriUsingTree(
                treeUri,
                DocumentsContract.getTreeDocumentId(treeUri)
            )
        }.getOrNull()

        if (treeDocUri != null) {
            runCatching {
                resolver.query(
                    treeDocUri,
                    arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME),
                    null,
                    null,
                    null
                )?.use { cursor ->
                    if (cursor.moveToFirst()) {
                        val name = cursor.getString(0)
                        if (!name.isNullOrBlank()) return name
                    }
                }
            }
        }
        return "Carpeta del dispositivo"
    }

    suspend fun readUriMetadata(uri: Uri): ScannedMediaMetadata = withContext(Dispatchers.IO) {
        val hasPersistableGrant = takePersistableReadPermission(uri)
        var name = "archivo_${System.currentTimeMillis()}"
        var size = 0L
        runCatching {
            resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)
                ?.use { cursor ->
                    if (cursor.moveToFirst()) {
                        val nameIdx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                        val sizeIdx = cursor.getColumnIndex(OpenableColumns.SIZE)
                        if (nameIdx >= 0) {
                            cursor.getString(nameIdx)?.takeIf { it.isNotBlank() }?.let { name = it }
                        }
                        if (sizeIdx >= 0 && !cursor.isNull(sizeIdx)) {
                            size = cursor.getLong(sizeIdx)
                        }
                    }
                }
        }

        val mimeType = resolver.getType(uri) ?: guessMimeFromName(name)
        val kind = classifyMediaKind(mimeType, name)

        // Photo Picker URIs do not grant persistable permissions across process restarts.
        // Cache a local copy immediately while temporary read permission is valid.
        val cachedImportPath = if (!hasPersistableGrant) {
            copyToDirectory(uri.toString(), File(context.filesDir, "imports"), name)
        } else {
            null
        }

        if (size <= 0L && cachedImportPath != null) {
            size = File(cachedImportPath).length()
        }

        val durationUri = cachedImportPath?.let { Uri.fromFile(File(it)) } ?: uri
        val durationMs = if (kind == MediaKind.VIDEO) extractVideoDuration(durationUri) else 0L

        ScannedMediaMetadata(
            uriString = uri.toString(),
            localCopyPath = cachedImportPath,
            displayName = name,
            mimeType = mimeType,
            mediaKind = kind,
            sizeBytes = size,
            durationMs = durationMs
        )
    }

    suspend fun listSafTreeChildren(treeUri: Uri): List<ScannedMediaMetadata> = withContext(Dispatchers.IO) {
        takePersistableReadWritePermission(treeUri)
        val rawItems = mutableListOf<ScannedMediaMetadata>()
        val treeDocId = runCatching { DocumentsContract.getTreeDocumentId(treeUri) }.getOrNull()
            ?: return@withContext emptyList()
        val childrenUri = DocumentsContract.buildChildDocumentsUriUsingTree(treeUri, treeDocId)

        val projection = arrayOf(
            DocumentsContract.Document.COLUMN_DOCUMENT_ID,
            DocumentsContract.Document.COLUMN_DISPLAY_NAME,
            DocumentsContract.Document.COLUMN_MIME_TYPE,
            DocumentsContract.Document.COLUMN_SIZE
        )

        runCatching {
            resolver.query(childrenUri, projection, null, null, null)?.use { cursor ->
                val idIdx = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_DOCUMENT_ID)
                val nameIdx = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_DISPLAY_NAME)
                val mimeIdx = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_MIME_TYPE)
                val sizeIdx = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_SIZE)

                while (cursor.moveToNext()) {
                    val docId = if (idIdx >= 0) cursor.getString(idIdx) else continue
                    val mime = if (mimeIdx >= 0) cursor.getString(mimeIdx) ?: "*/*" else "*/*"
                    if (mime == DocumentsContract.Document.MIME_TYPE_DIR) continue

                    val name = if (nameIdx >= 0) cursor.getString(nameIdx) ?: "archivo" else "archivo"
                    val size = if (sizeIdx >= 0 && !cursor.isNull(sizeIdx)) cursor.getLong(sizeIdx) else 0L
                    val docUri = DocumentsContract.buildDocumentUriUsingTree(treeUri, docId)
                    val kind = classifyMediaKind(mime, name)

                    rawItems += ScannedMediaMetadata(
                        uriString = docUri.toString(),
                        localCopyPath = null,
                        displayName = name,
                        mimeType = mime,
                        mediaKind = kind,
                        sizeBytes = size,
                        durationMs = 0L
                    )
                }
            }
        }

        // Extract video durations concurrently with bounded parallelism (up to first 40 videos to stay snappy).
        var videoCount = 0
        coroutineScope {
            rawItems.map { item ->
                if (item.mediaKind == MediaKind.VIDEO && videoCount++ < 40) {
                    async(limitedIoDispatcher) {
                        item.copy(durationMs = extractVideoDuration(Uri.parse(item.uriString)))
                    }
                } else {
                    async { item }
                }
            }.awaitAll()
        }
    }

    suspend fun moveOrCopyToAppFolder(
        existingLocalPath: String?,
        sourceUriString: String,
        folderId: Long,
        displayName: String
    ): String? = withContext(Dispatchers.IO) {
        val folderDir = File(context.filesDir, "folders/$folderId").apply { mkdirs() }
        val safeName = sanitizeFilename(displayName)
        val targetFile = File(folderDir, "${UUID.randomUUID().toString().take(8)}_$safeName")

        if (!existingLocalPath.isNullOrBlank()) {
            val existingFile = File(existingLocalPath)
            if (existingFile.exists()) {
                if (existingFile.parentFile?.absolutePath == folderDir.absolutePath) {
                    return@withContext existingFile.absolutePath
                }
                if (existingFile.renameTo(targetFile)) {
                    return@withContext targetFile.absolutePath
                }
                val copied = runCatching {
                    existingFile.inputStream().use { input ->
                        FileOutputStream(targetFile).use { output ->
                            input.copyTo(output)
                        }
                    }
                    existingFile.delete()
                    targetFile.absolutePath
                }.getOrNull()
                if (copied != null) return@withContext copied
            }
        }

        copyToDirectory(sourceUriString, folderDir, displayName, targetFile)
    }

    suspend fun moveFileBackToPath(currentPath: String, previousPath: String): Boolean = withContext(Dispatchers.IO) {
        val src = File(currentPath)
        val dst = File(previousPath)
        if (!src.exists()) return@withContext false
        dst.parentFile?.mkdirs()
        if (src.renameTo(dst)) return@withContext true
        runCatching {
            src.inputStream().use { input ->
                FileOutputStream(dst).use { output ->
                    input.copyTo(output)
                }
            }
            src.delete()
            true
        }.getOrDefault(false)
    }

    private fun copyToDirectory(
        sourceUriString: String,
        targetDir: File,
        displayName: String,
        explicitTarget: File? = null
    ): String? {
        return runCatching {
            targetDir.mkdirs()
            val safeName = sanitizeFilename(displayName)
            val targetFile = explicitTarget ?: File(targetDir, "${UUID.randomUUID().toString().take(8)}_$safeName")
            openInputStream(sourceUriString)?.use { input ->
                FileOutputStream(targetFile).use { output ->
                    input.copyTo(output)
                }
            } ?: return null
            targetFile.absolutePath
        }.getOrNull()
    }

    suspend fun copyToSafFolder(
        sourceUriString: String,
        targetTreeUriString: String,
        displayName: String,
        mimeType: String
    ): String? = withContext(Dispatchers.IO) {
        var createdUri: Uri? = null
        runCatching {
            val treeUri = Uri.parse(targetTreeUriString)
            val parentDocUri = DocumentsContract.buildDocumentUriUsingTree(
                treeUri,
                DocumentsContract.getTreeDocumentId(treeUri)
            )
            createdUri = DocumentsContract.createDocument(
                resolver,
                parentDocUri,
                mimeType.ifBlank { "application/octet-stream" },
                sanitizeFilename(displayName)
            ) ?: return@withContext null

            val copied = openInputStream(sourceUriString)?.use { input ->
                resolver.openOutputStream(createdUri!!)?.use { output ->
                    input.copyTo(output)
                    true
                }
            } ?: false

            if (!copied) {
                runCatching { DocumentsContract.deleteDocument(resolver, createdUri!!) }
                return@withContext null
            }

            createdUri.toString()
        }.getOrElse {
            createdUri?.let { uri -> runCatching { DocumentsContract.deleteDocument(resolver, uri) } }
            null
        }
    }

    suspend fun deletePhysicalCopies(
        localCopyPath: String?,
        safSavedUri: String?,
        sourceUri: String?,
        deleteSourceSaf: Boolean
    ): Boolean = withContext(Dispatchers.IO) {
        var deletedAny = false

        if (!localCopyPath.isNullOrBlank()) {
            val file = File(localCopyPath)
            if (file.exists() && file.delete()) {
                deletedAny = true
            }
        }

        if (!safSavedUri.isNullOrBlank()) {
            val ok = runCatching {
                DocumentsContract.deleteDocument(resolver, Uri.parse(safSavedUri))
            }.getOrDefault(false)
            if (ok) deletedAny = true
        }

        if (deleteSourceSaf && !sourceUri.isNullOrBlank()) {
            val ok = runCatching {
                DocumentsContract.deleteDocument(resolver, Uri.parse(sourceUri))
            }.getOrDefault(false)
            if (ok) deletedAny = true
        }

        deletedAny
    }

    suspend fun deleteFolderDirectory(folderId: Long) = withContext(Dispatchers.IO) {
        val dir = File(context.filesDir, "folders/$folderId")
        if (dir.exists()) {
            dir.deleteRecursively()
        }
    }

    suspend fun exportToGallery(item: MediaItemEntity, folderName: String): Boolean = withContext(Dispatchers.IO) {
        runCatching {
            val collection = when (item.mediaKind) {
                MediaKind.IMAGE -> if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
                } else {
                    MediaStore.Images.Media.EXTERNAL_CONTENT_URI
                }
                MediaKind.VIDEO -> if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
                } else {
                    MediaStore.Video.Media.EXTERNAL_CONTENT_URI
                }
                MediaKind.OTHER -> if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    MediaStore.Downloads.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
                } else {
                    return@withContext false
                }
            }

            val cleanFolder = folderName.replace(Regex("[^a-zA-Z0-9_\\- ]"), "").trim().ifBlank { "General" }
            val values = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, sanitizeFilename(item.displayName))
                put(MediaStore.MediaColumns.MIME_TYPE, item.mimeType)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    val baseDir = when (item.mediaKind) {
                        MediaKind.IMAGE -> Environment.DIRECTORY_PICTURES
                        MediaKind.VIDEO -> Environment.DIRECTORY_MOVIES
                        MediaKind.OTHER -> Environment.DIRECTORY_DOWNLOADS
                    }
                    put(MediaStore.MediaColumns.RELATIVE_PATH, "$baseDir/SwipeFolio/$cleanFolder")
                    put(MediaStore.MediaColumns.IS_PENDING, 1)
                }
            }

            val insertedUri = resolver.insert(collection, values) ?: return@withContext false
            val copied = openInputStream(item.effectiveUriString)?.use { input ->
                resolver.openOutputStream(insertedUri)?.use { output ->
                    input.copyTo(output)
                    true
                }
            } ?: false

            if (!copied) {
                runCatching { resolver.delete(insertedUri, null, null) }
                return@withContext false
            }

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                values.clear()
                values.put(MediaStore.MediaColumns.IS_PENDING, 0)
                resolver.update(insertedUri, values, null, null)
            }
            true
        }.getOrDefault(false)
    }

    suspend fun getVideoThumbnail(uriString: String): Bitmap? = withContext(limitedIoDispatcher) {
        videoThumbCache.get(uriString)?.let { return@withContext it }

        val bitmap = runCatching {
            val retriever = MediaMetadataRetriever()
            try {
                if (uriString.startsWith("file://")) {
                    retriever.setDataSource(uriString.removePrefix("file://"))
                } else {
                    retriever.setDataSource(context, Uri.parse(uriString))
                }
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
                    retriever.getScaledFrameAtTime(
                        500_000L,
                        MediaMetadataRetriever.OPTION_CLOSEST_SYNC,
                        720,
                        720
                    ) ?: retriever.getScaledFrameAtTime(
                        0L,
                        MediaMetadataRetriever.OPTION_CLOSEST_SYNC,
                        720,
                        720
                    )
                } else {
                    val raw = retriever.getFrameAtTime(500_000L, MediaMetadataRetriever.OPTION_CLOSEST_SYNC)
                        ?: retriever.frameAtTime
                    raw?.let { downscaleBitmap(it, 720) }
                }
            } finally {
                runCatching { retriever.release() }
            }
        }.getOrNull()

        if (bitmap != null) {
            videoThumbCache.put(uriString, bitmap)
        }
        bitmap
    }

    private fun downscaleBitmap(source: Bitmap, maxDim: Int): Bitmap {
        val w = source.width
        val h = source.height
        if (w <= maxDim && h <= maxDim) return source
        val scale = maxDim.toFloat() / maxOf(w, h).toFloat()
        val targetW = (w * scale).toInt().coerceAtLeast(1)
        val targetH = (h * scale).toInt().coerceAtLeast(1)
        val scaled = Bitmap.createScaledBitmap(source, targetW, targetH, true)
        if (scaled !== source) {
            source.recycle()
        }
        return scaled
    }

    fun buildShareIntent(item: MediaItemEntity): Intent? {
        val shareUri: Uri = if (!item.localCopyPath.isNullOrBlank()) {
            val file = File(item.localCopyPath)
            if (file.exists()) {
                FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
            } else {
                Uri.parse(item.safSavedUri ?: item.sourceUri)
            }
        } else {
            Uri.parse(item.safSavedUri ?: item.sourceUri)
        }

        return Intent(Intent.ACTION_SEND).apply {
            type = item.mimeType.ifBlank { "*/*" }
            putExtra(Intent.EXTRA_STREAM, shareUri)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
    }

    private fun extractVideoDuration(uri: Uri): Long {
        return runCatching {
            val retriever = MediaMetadataRetriever()
            try {
                if (uri.scheme == "file" && uri.path != null) {
                    retriever.setDataSource(uri.path)
                } else {
                    retriever.setDataSource(context, uri)
                }
                retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
            } finally {
                runCatching { retriever.release() }
            }
        }.getOrDefault(0L)
    }

    /** Contenido del elemento para subirlo (copia local, carpeta vinculada u original de la galería). */
    fun openForUpload(item: MediaItemEntity): java.io.InputStream? = openInputStream(item.effectiveUriString)

    private fun openInputStream(uriString: String) = if (uriString.startsWith("file://")) {
        val f = File(uriString.removePrefix("file://"))
        if (f.exists()) FileInputStream(f) else null
    } else if (uriString.startsWith("/")) {
        val f = File(uriString)
        if (f.exists()) FileInputStream(f) else null
    } else {
        runCatching { resolver.openInputStream(Uri.parse(uriString)) }.getOrNull()
    }

    private fun classifyMediaKind(mimeType: String, name: String): MediaKind {
        val lowerMime = mimeType.lowercase()
        val lowerName = name.lowercase()
        return when {
            lowerMime.startsWith("image/") ||
                lowerName.endsWith(".jpg") || lowerName.endsWith(".jpeg") ||
                lowerName.endsWith(".png") || lowerName.endsWith(".webp") ||
                lowerName.endsWith(".heic") || lowerName.endsWith(".gif") -> MediaKind.IMAGE
            lowerMime.startsWith("video/") ||
                lowerName.endsWith(".mp4") || lowerName.endsWith(".mkv") ||
                lowerName.endsWith(".mov") || lowerName.endsWith(".webm") ||
                lowerName.endsWith(".3gp") -> MediaKind.VIDEO
            else -> MediaKind.OTHER
        }
    }

    private fun guessMimeFromName(name: String): String {
        val lower = name.lowercase()
        return when {
            lower.endsWith(".jpg") || lower.endsWith(".jpeg") -> "image/jpeg"
            lower.endsWith(".png") -> "image/png"
            lower.endsWith(".webp") -> "image/webp"
            lower.endsWith(".gif") -> "image/gif"
            lower.endsWith(".heic") -> "image/heic"
            lower.endsWith(".mp4") -> "video/mp4"
            lower.endsWith(".mov") -> "video/quicktime"
            lower.endsWith(".mkv") -> "video/x-matroska"
            lower.endsWith(".webm") -> "video/webm"
            lower.endsWith(".pdf") -> "application/pdf"
            else -> "application/octet-stream"
        }
    }

    private fun sanitizeFilename(name: String): String {
        return name.replace(Regex("[\\\\/:*?\"<>|]"), "_").ifBlank { "archivo_${System.currentTimeMillis()}" }
    }
}
