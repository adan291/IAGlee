package com.example.data.local

import androidx.room.Embedded
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

enum class MediaKind {
    IMAGE,
    VIDEO,
    OTHER
}

enum class MediaStatus {
    QUEUED,
    SAVED,
    TRASHED,
    SKIPPED
}

@Entity(tableName = "folders")
data class FolderEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val name: String,
    val iconKey: String,
    val colorHex: Long,
    val safTreeUri: String? = null,
    val safDisplayName: String? = null,
    val createdAt: Long = System.currentTimeMillis()
)

@Entity(
    tableName = "media_items",
    indices = [
        Index(value = ["status"]),
        Index(value = ["folderId"]),
        Index(value = ["sourceUri"])
    ]
)
data class MediaItemEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val sourceUri: String,
    val localCopyPath: String? = null,
    val safSavedUri: String? = null,
    val displayName: String,
    val mimeType: String,
    val mediaKind: MediaKind,
    val sizeBytes: Long,
    val durationMs: Long = 0L,
    val sourceLabel: String,
    val isFromSafSource: Boolean = false,
    val status: MediaStatus = MediaStatus.QUEUED,
    val folderId: Long? = null,
    val addedAt: Long = System.currentTimeMillis(),
    val updatedAt: Long = System.currentTimeMillis(),
    /**
     * true = el elemento es la foto/vídeo original de la galería (URI de MediaStore).
     * No se copia: guardar o borrar se aplica al archivo real, en lote, con el diálogo del sistema.
     */
    val isMediaStore: Boolean = false,
    /** Fecha de captura (MediaStore.DATE_TAKEN), si se conoce. */
    val dateTakenMs: Long? = null,
    /** Carpeta en la que el archivo real de la galería ya está colocado (null = en su sitio original). */
    val appliedFolderId: Long? = null
) {
    /** Guardado en una carpeta, pero el archivo real de la galería aún no se ha movido. */
    val hasPendingGalleryMove: Boolean
        get() = isMediaStore && status == MediaStatus.SAVED && folderId != null && appliedFolderId != folderId

    /**
     * Best URI string for displaying/playing/sharing: prefers existing durable local copy,
     * otherwise the SAF saved URI or original content URI.
     */
    val effectiveUriString: String
        get() = localCopyPath?.let { "file://$it" } ?: safSavedUri ?: sourceUri
}

data class FolderWithCount(
    @Embedded val folder: FolderEntity,
    val itemCount: Int
)

data class UndoEntry(
    val itemId: Long,
    val previousStatus: MediaStatus,
    val previousFolderId: Long?,
    val previousLocalCopyPath: String?,
    val previousSafSavedUri: String?,
    val createdLocalCopyPath: String?,
    val createdSafSavedUri: String?
)
