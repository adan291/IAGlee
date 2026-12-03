package com.example.data.drive

import com.example.data.local.MediaItemEntity
import com.example.data.local.SwipeFolioDao
import java.io.File
import java.io.IOException
import java.io.InputStream

data class DriveUploadResult(
    val uploaded: Int,
    val failed: Int,
    /** El token ya no vale: hay que volver a autorizar desde la app. */
    val authError: Boolean = false,
    val lastError: String? = null
)

/**
 * Sube a AIGlee/Entrada lo guardado en la carpeta "Drive". Seguro de reintentar:
 * antes de subir comprueba si el archivo ya está en Drive por su clave.
 */
class DriveUploader(
    private val dao: SwipeFolioDao,
    private val drive: DriveApi,
    private val opener: (MediaItemEntity) -> InputStream?,
    private val cacheDir: File
) {

    suspend fun uploadPending(
        token: String,
        onProgress: suspend (done: Int, total: Int) -> Unit = { _, _ -> }
    ): DriveUploadResult {
        val items = dao.getPendingDriveUploadsOnce()
        if (items.isEmpty()) return DriveUploadResult(0, 0)

        val inboxId = try {
            ensureInbox(token)
        } catch (e: DriveException) {
            return DriveUploadResult(0, items.size, authError = e.isAuthError, lastError = e.message)
        } catch (e: IOException) {
            return DriveUploadResult(0, items.size, lastError = e.message)
        }

        var uploaded = 0
        var failed = 0
        var lastError: String? = null
        items.forEachIndexed { index, item ->
            try {
                val fileId = drive.findFileByKey(token, item.driveKey) ?: uploadOne(token, inboxId, item)
                dao.markDriveUploaded(item.id, fileId)
                uploaded++
            } catch (e: DriveException) {
                if (e.isAuthError) {
                    return DriveUploadResult(uploaded, items.size - uploaded, authError = true, lastError = e.message)
                }
                failed++
                lastError = e.message
            } catch (e: IOException) {
                failed++
                lastError = e.message
            }
            onProgress(index + 1, items.size)
        }
        return DriveUploadResult(uploaded, failed, lastError = lastError)
    }

    private suspend fun uploadOne(token: String, inboxId: String, item: MediaItemEntity): String {
        var temp: File? = null
        try {
            var size = item.sizeBytes
            var open: () -> InputStream? = { opener(item) }
            // La subida reanudable necesita el tamaño exacto: si no se conoce, copia temporal
            if (size <= 0) {
                temp = File.createTempFile("upload_", ".bin", cacheDir)
                val copied = opener(item)?.use { input -> temp.outputStream().use { input.copyTo(it) } }
                    ?: throw IOException("No se puede leer ${item.displayName}")
                size = copied
                val file = temp
                open = { file.inputStream() }
            }
            if (size <= 0) throw IOException("${item.displayName} está vacío")
            return drive.uploadFile(
                token = token,
                parentId = inboxId,
                name = item.displayName,
                mimeType = item.mimeType.ifBlank { "application/octet-stream" },
                sizeBytes = size,
                createdTimeMs = item.dateTakenMs,
                key = item.driveKey,
                open = open
            )
        } finally {
            temp?.delete()
        }
    }

    /** AIGlee/Entrada, creada por la app si no existe (drive.file no ve carpetas ajenas). */
    private suspend fun ensureInbox(token: String): String {
        drive.findFolderByRole(token, ROLE_INBOX)?.let { return it }
        val root = drive.findFolderByRole(token, ROLE_ROOT) ?: drive.createFolder(token, "AIGlee", null, ROLE_ROOT)
        return drive.createFolder(token, "Entrada", root, ROLE_INBOX)
    }

    companion object {
        const val ROLE_ROOT = "root"
        const val ROLE_INBOX = "inbox"
    }
}
