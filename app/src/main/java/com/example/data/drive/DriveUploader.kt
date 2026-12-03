package com.example.data.drive

import com.example.data.local.MediaItemEntity
import com.example.data.local.SwipeFolioDao
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference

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
    private val cacheDir: File,
    /** Subidas simultáneas. */
    private val parallelism: Int = 3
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

        // Varias subidas a la vez (cada una en su propia corrutina), con un tope para no
        // saturar la red móvil ni la cuota de la API de Drive
        val uploaded = AtomicInteger(0)
        val failed = AtomicInteger(0)
        val processed = AtomicInteger(0)
        val authError = AtomicBoolean(false)
        val lastError = AtomicReference<String?>(null)
        val limit = Semaphore(parallelism)
        val progressLock = Mutex()

        coroutineScope {
            items.map { item ->
                async {
                    limit.withPermit {
                        // Con un token inválido el resto fallaría igual: no se intenta
                        if (authError.get()) return@withPermit
                        try {
                            val fileId = drive.findFileByKey(token, item.driveKey) ?: uploadOne(token, inboxId, item)
                            dao.markDriveUploaded(item.id, fileId)
                            uploaded.incrementAndGet()
                        } catch (e: DriveException) {
                            if (e.isAuthError) authError.set(true) else failed.incrementAndGet()
                            lastError.set(e.message)
                        } catch (e: IOException) {
                            failed.incrementAndGet()
                            lastError.set(e.message)
                        }
                        progressLock.withLock { onProgress(processed.incrementAndGet(), items.size) }
                    }
                }
            }.awaitAll()
        }

        return if (authError.get()) {
            DriveUploadResult(uploaded.get(), items.size - uploaded.get(), authError = true, lastError = lastError.get())
        } else {
            DriveUploadResult(uploaded.get(), failed.get(), lastError = lastError.get())
        }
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
