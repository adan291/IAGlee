package com.example.data.repository

import android.net.Uri
import com.example.data.local.FolderEntity
import com.example.data.local.FolderWithCount
import com.example.data.local.MediaItemEntity
import com.example.data.local.MediaStatus
import com.example.data.local.SwipeFolioDao
import com.example.data.local.UndoEntry
import com.example.data.storage.GalleryStore
import com.example.data.storage.MediaStorageHelper
import com.example.data.storage.PreferencesManager
import com.example.data.storage.ScannedMediaMetadata
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class ImportResult(
    val addedCount: Int,
    val sourceLabel: String
)

data class DeleteSummary(
    val removedCount: Int,
    val physicallyDeletedCount: Int,
    val galleryItemsPending: List<MediaItemEntity> = emptyList()
)

const val GALLERY_LABEL = "Galería del móvil"
const val DRIVE_FOLDER_NAME = "Drive"

data class GalleryApplyResult(val moved: Int, val failed: Int)

class SwipeFolioRepository(
    private val dao: SwipeFolioDao,
    val storage: MediaStorageHelper,
    private val prefs: PreferencesManager,
    val gallery: GalleryStore
) {

    val foldersWithCount: Flow<List<FolderWithCount>> = dao.observeFoldersWithCount()
    val pendingGalleryMoves: Flow<List<MediaItemEntity>> = dao.observePendingGalleryMoves()
    val pendingDriveUploads: Flow<List<MediaItemEntity>> = dao.observePendingDriveUploads()
    val queuedItems: Flow<List<MediaItemEntity>> = dao.observeQueuedItems()
    val trashedItems: Flow<List<MediaItemEntity>> = dao.observeTrashedItems()
    val skippedCount: Flow<Int> = dao.observeSkippedCount()
    val activeFolderId: Flow<Long?> = prefs.activeFolderId
    val lastSourceLabel: Flow<String?> = prefs.lastSourceLabel

    private val undoStack = ArrayDeque<UndoEntry>()
    private val _canUndo = MutableStateFlow(false)
    val canUndo: StateFlow<Boolean> = _canUndo.asStateFlow()

    fun observeFolderItems(folderId: Long): Flow<List<MediaItemEntity>> = dao.observeFolderItems(folderId)

    suspend fun ensureStarterFolders(): Long {
        if (dao.getFolderCount() == 0) {
            val favId = dao.insertFolder(
                FolderEntity(
                    name = "Favoritos",
                    iconKey = "heart",
                    colorHex = 0xFFFF4D5A
                )
            )
            dao.insertFolder(
                FolderEntity(
                    name = "Recuerdos",
                    iconKey = "camera",
                    colorHex = 0xFF2CE59B
                )
            )
            prefs.setActiveFolderId(favId)
            return favId
        }
        return dao.getFirstFolder()?.id ?: 1L
    }

    /** Crea la carpeta "Drive" si no existe (también en instalaciones anteriores). */
    suspend fun ensureDriveFolder(): Long {
        dao.getDriveFolder()?.let { return it.id }
        return dao.insertFolder(
            FolderEntity(
                name = DRIVE_FOLDER_NAME,
                iconKey = "cloud",
                colorHex = 0xFF4285F4,
                isDriveSync = true
            )
        )
    }

    suspend fun selectActiveFolder(folderId: Long) {
        prefs.setActiveFolderId(folderId)
    }

    suspend fun createFolder(
        name: String,
        iconKey: String,
        colorHex: Long,
        safTreeUri: Uri?
    ): Long {
        var safUriStr: String? = null
        var safName: String? = null
        if (safTreeUri != null) {
            storage.takePersistableReadWritePermission(safTreeUri)
            safUriStr = safTreeUri.toString()
            safName = storage.getSafTreeDisplayName(safTreeUri)
        }
        val id = dao.insertFolder(
            FolderEntity(
                name = name.trim(),
                iconKey = iconKey,
                colorHex = colorHex,
                safTreeUri = safUriStr,
                safDisplayName = safName
            )
        )
        prefs.setActiveFolderId(id)
        return id
    }

    suspend fun updateFolderDetails(
        folderId: Long,
        name: String,
        iconKey: String,
        colorHex: Long,
        safTreeUri: Uri?,
        keepExistingSafIfNull: Boolean = false
    ) {
        val folder = dao.getFolderById(folderId) ?: return
        val newSafUri: String?
        val newSafName: String?
        if (safTreeUri != null) {
            storage.takePersistableReadWritePermission(safTreeUri)
            newSafUri = safTreeUri.toString()
            newSafName = storage.getSafTreeDisplayName(safTreeUri)
        } else if (keepExistingSafIfNull) {
            newSafUri = folder.safTreeUri
            newSafName = folder.safDisplayName
        } else {
            newSafUri = null
            newSafName = null
        }

        dao.updateFolder(
            folder.copy(
                name = name.trim().ifBlank { folder.name },
                iconKey = iconKey,
                colorHex = colorHex,
                safTreeUri = newSafUri,
                safDisplayName = newSafName
            )
        )
    }

    suspend fun updateFolderLink(folderId: Long, safTreeUri: Uri?) {
        val folder = dao.getFolderById(folderId) ?: return
        val updated = if (safTreeUri != null) {
            storage.takePersistableReadWritePermission(safTreeUri)
            folder.copy(
                safTreeUri = safTreeUri.toString(),
                safDisplayName = storage.getSafTreeDisplayName(safTreeUri)
            )
        } else {
            folder.copy(safTreeUri = null, safDisplayName = null)
        }
        dao.updateFolder(updated)
    }

    suspend fun deleteFolder(folder: FolderEntity) {
        val items = dao.getFolderItemsOnce(folder.id)
        val deletedItemIds = items.map { it.id }.toSet()
        for (item in items) {
            storage.deletePhysicalCopies(
                localCopyPath = item.localCopyPath,
                safSavedUri = null,
                sourceUri = null,
                deleteSourceSaf = false
            )
            dao.deleteMediaItem(item)
        }
        storage.deleteFolderDirectory(folder.id)
        dao.deleteFolder(folder)

        undoStack.removeAll { it.previousFolderId == folder.id || it.itemId in deletedItemIds }
        _canUndo.value = undoStack.isNotEmpty()

        val fallback = dao.getFirstFolder()
        if (fallback != null) {
            prefs.setActiveFolderId(fallback.id)
        }
    }

    /**
     * Importa toda la galería real sin copiar nada. Omite lo que ya se conoce en cualquier
     * estado (cola, carpeta, papelera u omitido), para no duplicar al reimportar.
     */
    suspend fun importFromGallery(): ImportResult {
        val label = GALLERY_LABEL
        val known = dao.getAllSourceUris().toHashSet()
        val fresh = gallery.queryAll().filter { it.uriString !in known }
        val inserted = insertScannedItems(fresh, sourceLabel = label, isFromSafSource = false)
        prefs.setLastSourceLabel(label)
        return ImportResult(inserted, label)
    }

    suspend fun importFromPicker(uris: List<Uri>): ImportResult {
        if (uris.isEmpty()) return ImportResult(0, "Galería")
        // Copias en paralelo (máx. 4): el permiso temporal del selector caduca, hay que copiar ya
        val limit = Semaphore(4)
        val metadataList = coroutineScope {
            uris.map { uri -> async { limit.withPermit { storage.readUriMetadata(uri) } } }.awaitAll()
        }
        val inserted = insertScannedItems(metadataList, sourceLabel = "Galería", isFromSafSource = false)
        prefs.setLastSourceLabel("Galería")
        return ImportResult(inserted, "Galería")
    }

    suspend fun importFromSafFolder(treeUri: Uri): ImportResult {
        val folderName = storage.getSafTreeDisplayName(treeUri)
        val scanned = storage.listSafTreeChildren(treeUri)
        val inserted = insertScannedItems(scanned, sourceLabel = folderName, isFromSafSource = true)
        prefs.setLastSourceLabel(folderName)
        return ImportResult(inserted, folderName)
    }

    private suspend fun insertScannedItems(
        scanned: List<ScannedMediaMetadata>,
        sourceLabel: String,
        isFromSafSource: Boolean
    ): Int {
        val now = System.currentTimeMillis()
        val toInsert = mutableListOf<MediaItemEntity>()
        var requeuedCount = 0

        for (meta in scanned) {
            val existing = dao.getActiveBySourceUri(meta.uriString)
            if (existing == null) {
                toInsert += MediaItemEntity(
                    sourceUri = meta.uriString,
                    localCopyPath = meta.localCopyPath,
                    displayName = meta.displayName,
                    mimeType = meta.mimeType,
                    mediaKind = meta.mediaKind,
                    sizeBytes = meta.sizeBytes,
                    durationMs = meta.durationMs,
                    sourceLabel = sourceLabel,
                    isFromSafSource = isFromSafSource,
                    status = MediaStatus.QUEUED,
                    addedAt = now,
                    updatedAt = now,
                    isMediaStore = meta.isMediaStore,
                    dateTakenMs = meta.dateTakenMs
                )
            } else if (existing.status == MediaStatus.SKIPPED) {
                dao.updateMediaItem(
                    existing.copy(
                        status = MediaStatus.QUEUED,
                        folderId = null,
                        updatedAt = now
                    )
                )
                requeuedCount++
            }
        }
        if (toInsert.isNotEmpty()) {
            dao.insertMediaItems(toInsert)
        }
        return toInsert.size + requeuedCount
    }

    suspend fun likeItemToFolder(
        item: MediaItemEntity,
        targetFolderId: Long,
        recordForUndo: Boolean = true
    ): FolderEntity? {
        val folder = dao.getFolderById(targetFolderId) ?: return null
        if (item.status == MediaStatus.SAVED && item.folderId == folder.id) {
            return folder
        }

        val previousLocalPath = item.localCopyPath
        val previousSafSaved = item.safSavedUri

        // Fotos de la galería: no se copian. El archivo real se mueve después, en lote
        // (applyGalleryMoves), con el permiso del usuario. Mientras tanto, deshacer es gratis.
        val newLocalPath = if (item.isMediaStore) {
            previousLocalPath
        } else {
            storage.moveOrCopyToAppFolder(
                existingLocalPath = previousLocalPath,
                sourceUriString = item.effectiveUriString,
                folderId = folder.id,
                displayName = item.displayName
            )
        }

        val newSafUri = if (!folder.safTreeUri.isNullOrBlank()) {
            storage.copyToSafFolder(
                sourceUriString = newLocalPath?.let { "file://$it" } ?: item.effectiveUriString,
                targetTreeUriString = folder.safTreeUri,
                displayName = item.displayName,
                mimeType = item.mimeType
            )
        } else {
            null
        }

        if (recordForUndo) {
            recordUndo(
                UndoEntry(
                    itemId = item.id,
                    previousStatus = item.status,
                    previousFolderId = item.folderId,
                    previousLocalCopyPath = previousLocalPath,
                    previousSafSavedUri = previousSafSaved,
                    createdLocalCopyPath = if (newLocalPath != previousLocalPath) newLocalPath else null,
                    createdSafSavedUri = newSafUri
                )
            )
        }

        dao.updateMediaItem(
            item.copy(
                localCopyPath = newLocalPath ?: previousLocalPath,
                safSavedUri = newSafUri ?: previousSafSaved,
                status = MediaStatus.SAVED,
                folderId = folder.id,
                updatedAt = System.currentTimeMillis()
            )
        )
        return folder
    }

    suspend fun trashItem(item: MediaItemEntity) {
        recordUndo(
            UndoEntry(
                itemId = item.id,
                previousStatus = item.status,
                previousFolderId = item.folderId,
                previousLocalCopyPath = item.localCopyPath,
                previousSafSavedUri = item.safSavedUri,
                createdLocalCopyPath = null,
                createdSafSavedUri = null
            )
        )
        dao.updateMediaItem(
            item.copy(
                status = MediaStatus.TRASHED,
                updatedAt = System.currentTimeMillis()
            )
        )
    }

    suspend fun skipItem(item: MediaItemEntity) {
        recordUndo(
            UndoEntry(
                itemId = item.id,
                previousStatus = item.status,
                previousFolderId = item.folderId,
                previousLocalCopyPath = item.localCopyPath,
                previousSafSavedUri = item.safSavedUri,
                createdLocalCopyPath = null,
                createdSafSavedUri = null
            )
        )
        dao.updateMediaItem(
            item.copy(
                status = MediaStatus.SKIPPED,
                updatedAt = System.currentTimeMillis()
            )
        )
    }

    suspend fun undoLastAction(): Boolean {
        val last = undoStack.removeLastOrNull() ?: return false
        _canUndo.value = undoStack.isNotEmpty()
        val item = dao.getMediaItemById(last.itemId) ?: return false

        // If we moved a file from previousLocalCopyPath -> createdLocalCopyPath, move it back!
        var restoredLocalPath = last.previousLocalCopyPath
        if (last.createdLocalCopyPath != null) {
            if (!last.previousLocalCopyPath.isNullOrBlank()) {
                val movedBack = storage.moveFileBackToPath(
                    currentPath = last.createdLocalCopyPath,
                    previousPath = last.previousLocalCopyPath
                )
                if (!movedBack) {
                    restoredLocalPath = last.createdLocalCopyPath
                }
            } else {
                storage.deletePhysicalCopies(
                    localCopyPath = last.createdLocalCopyPath,
                    safSavedUri = null,
                    sourceUri = null,
                    deleteSourceSaf = false
                )
                restoredLocalPath = null
            }
        }

        if (last.createdSafSavedUri != null) {
            storage.deletePhysicalCopies(
                localCopyPath = null,
                safSavedUri = last.createdSafSavedUri,
                sourceUri = null,
                deleteSourceSaf = false
            )
        }

        dao.updateMediaItem(
            item.copy(
                status = last.previousStatus,
                folderId = last.previousFolderId,
                localCopyPath = restoredLocalPath,
                safSavedUri = last.previousSafSavedUri,
                updatedAt = System.currentTimeMillis()
            )
        )
        return true
    }

    suspend fun requeueSkipped(): Int {
        return dao.requeueSkippedItems()
    }

    suspend fun clearQueue(): Int {
        val queued = dao.getQueuedItemsOnce()
        val queuedIds = queued.map { it.id }.toSet()
        for (item in queued) {
            if (!item.localCopyPath.isNullOrBlank()) {
                storage.deletePhysicalCopies(
                    localCopyPath = item.localCopyPath,
                    safSavedUri = null,
                    sourceUri = null,
                    deleteSourceSaf = false
                )
            }
        }
        dao.clearQueuedRecords()
        undoStack.removeAll { it.itemId in queuedIds }
        _canUndo.value = undoStack.isNotEmpty()
        return queued.size
    }

    suspend fun restoreFromTrash(item: MediaItemEntity) {
        dao.updateMediaItem(
            item.copy(
                status = MediaStatus.QUEUED,
                folderId = null,
                updatedAt = System.currentTimeMillis()
            )
        )
    }

    // ─── Galería real: aplicar cambios con permiso del usuario ─────────────

    suspend fun pendingGalleryMovesOnce(): List<MediaItemEntity> = dao.getPendingGalleryMovesOnce()

    /** Mueve los archivos reales a Pictures/SwipeFolio/<carpeta>. Llamar tras conceder el permiso. */
    suspend fun applyGalleryMoves(items: List<MediaItemEntity>): GalleryApplyResult {
        var moved = 0
        var failed = 0
        for (item in items) {
            val folderId = item.folderId ?: continue
            val folder = dao.getFolderById(folderId) ?: continue
            if (gallery.moveToAlbum(Uri.parse(item.sourceUri), folder.name)) {
                dao.markGalleryMoveApplied(item.id, folder.id)
                moved++
            } else {
                failed++
            }
        }
        return GalleryApplyResult(moved, failed)
    }

    /** Quita de la app los elementos que el sistema ya ha enviado a su papelera. */
    suspend fun finalizeGalleryTrash(items: List<MediaItemEntity>) {
        val ids = items.map { it.id }
        deleteRecords(ids)
        undoStack.removeAll { it.itemId in ids }
        _canUndo.value = undoStack.isNotEmpty()
    }

    /**
     * Borra un elemento. Las fotos de la galería no se borran aquí: devuelve false y el
     * llamador debe pedir confirmación al sistema (gallery.buildTrashRequest).
     */
    suspend fun permanentlyDeleteItem(item: MediaItemEntity): Boolean {
        if (item.isMediaStore) return false
        val physicallyDeleted = storage.deletePhysicalCopies(
            localCopyPath = item.localCopyPath,
            safSavedUri = item.safSavedUri,
            sourceUri = item.sourceUri,
            deleteSourceSaf = item.isFromSafSource
        )
        dao.deleteMediaItem(item)
        undoStack.removeAll { it.itemId == item.id }
        _canUndo.value = undoStack.isNotEmpty()
        return physicallyDeleted
    }

    /**
     * Vacía la papelera de la app. Las fotos de la galería quedan fuera y se devuelven en
     * [DeleteSummary.galleryItemsPending]: necesitan la confirmación del sistema.
     */
    suspend fun emptyTrash(): DeleteSummary {
        val (galleryItems, trashed) = dao.getTrashedItemsOnce().partition { it.isMediaStore }
        val trashedIds = trashed.map { it.id }
        var physicalCount = 0
        for (item in trashed) {
            val deleted = storage.deletePhysicalCopies(
                localCopyPath = item.localCopyPath,
                safSavedUri = item.safSavedUri,
                sourceUri = item.sourceUri,
                deleteSourceSaf = item.isFromSafSource
            )
            if (deleted) physicalCount++
        }
        deleteRecords(trashedIds)
        undoStack.removeAll { it.itemId in trashedIds }
        _canUndo.value = undoStack.isNotEmpty()
        return DeleteSummary(
            removedCount = trashed.size,
            physicallyDeletedCount = physicalCount,
            galleryItemsPending = galleryItems
        )
    }

    suspend fun moveItemToFolder(item: MediaItemEntity, targetFolderId: Long): FolderEntity? {
        return likeItemToFolder(
            item = item,
            targetFolderId = targetFolderId,
            recordForUndo = item.status == MediaStatus.QUEUED || item.status == MediaStatus.SKIPPED
        )
    }

    suspend fun exportItemToGallery(item: MediaItemEntity, folderName: String): Boolean {
        return storage.exportToGallery(item, folderName)
    }

    /** En lotes: Android 11 trae SQLite con un máximo de 999 parámetros por consulta. */
    private suspend fun deleteRecords(ids: List<Long>) {
        ids.chunked(500).forEach { dao.deleteByIds(it) }
    }

    private fun recordUndo(entry: UndoEntry) {
        if (undoStack.size >= 25) {
            undoStack.removeFirst()
        }
        undoStack.addLast(entry)
        _canUndo.value = true
    }
}
