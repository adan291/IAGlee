package com.example.data.local

import androidx.room.Dao
import androidx.room.Delete
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface SwipeFolioDao {

    @Query(
        """
        SELECT f.*, 
               (SELECT COUNT(*) FROM media_items m WHERE m.folderId = f.id AND m.status = 'SAVED') AS itemCount
        FROM folders f
        ORDER BY f.createdAt ASC
        """
    )
    fun observeFoldersWithCount(): Flow<List<FolderWithCount>>

    @Query("SELECT COUNT(*) FROM folders")
    suspend fun getFolderCount(): Int

    @Query("SELECT * FROM folders WHERE id = :folderId LIMIT 1")
    suspend fun getFolderById(folderId: Long): FolderEntity?

    @Query("SELECT * FROM folders ORDER BY createdAt ASC LIMIT 1")
    suspend fun getFirstFolder(): FolderEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertFolder(folder: FolderEntity): Long

    @Update
    suspend fun updateFolder(folder: FolderEntity)

    @Delete
    suspend fun deleteFolder(folder: FolderEntity)

    @Query("SELECT * FROM media_items WHERE status = 'QUEUED' ORDER BY addedAt ASC, id ASC")
    fun observeQueuedItems(): Flow<List<MediaItemEntity>>

    @Query("SELECT * FROM media_items WHERE status = 'QUEUED'")
    suspend fun getQueuedItemsOnce(): List<MediaItemEntity>

    @Query("SELECT * FROM media_items WHERE status = 'TRASHED' ORDER BY updatedAt DESC, id DESC")
    fun observeTrashedItems(): Flow<List<MediaItemEntity>>

    @Query("SELECT * FROM media_items WHERE status = 'SAVED' AND folderId = :folderId ORDER BY updatedAt DESC, id DESC")
    fun observeFolderItems(folderId: Long): Flow<List<MediaItemEntity>>

    @Query("SELECT * FROM media_items WHERE status = 'SAVED' AND folderId = :folderId")
    suspend fun getFolderItemsOnce(folderId: Long): List<MediaItemEntity>

    @Query("SELECT * FROM media_items WHERE status = 'TRASHED'")
    suspend fun getTrashedItemsOnce(): List<MediaItemEntity>

    @Query("SELECT * FROM media_items WHERE id = :id LIMIT 1")
    suspend fun getMediaItemById(id: Long): MediaItemEntity?

    @Query("SELECT * FROM media_items WHERE sourceUri = :sourceUri AND status != 'TRASHED' LIMIT 1")
    suspend fun getActiveBySourceUri(sourceUri: String): MediaItemEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertMediaItem(item: MediaItemEntity): Long

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertMediaItems(items: List<MediaItemEntity>): List<Long>

    @Update
    suspend fun updateMediaItem(item: MediaItemEntity)

    @Delete
    suspend fun deleteMediaItem(item: MediaItemEntity)

    @Query("DELETE FROM media_items WHERE status = 'QUEUED'")
    suspend fun clearQueuedRecords()

    @Query("DELETE FROM media_items WHERE status = 'TRASHED'")
    suspend fun clearAllTrashedRecords()

    @Query("UPDATE media_items SET status = 'QUEUED', folderId = NULL, updatedAt = :now WHERE status = 'SKIPPED'")
    suspend fun requeueSkippedItems(now: Long = System.currentTimeMillis()): Int

    @Query("SELECT COUNT(*) FROM media_items WHERE status = 'SKIPPED'")
    fun observeSkippedCount(): Flow<Int>

    // ─── Galería real (MediaStore) ───────────────────────────

    /** URIs ya conocidas en cualquier estado: evita reimportar lo que ya está en cola, carpeta o papelera. */
    @Query("SELECT sourceUri FROM media_items")
    suspend fun getAllSourceUris(): List<String>

    /** Guardados en carpeta cuyo archivo real todavía no se ha movido. */
    @Query(
        """
        SELECT * FROM media_items
        WHERE isMediaStore = 1 AND status = 'SAVED' AND folderId IS NOT NULL
          AND (appliedFolderId IS NULL OR appliedFolderId != folderId)
          -- Lo de la carpeta Drive va a la nube: no se reubica también en la galería
          AND folderId NOT IN (SELECT id FROM folders WHERE isDriveSync = 1)
        ORDER BY updatedAt ASC
        """
    )
    fun observePendingGalleryMoves(): Flow<List<MediaItemEntity>>

    @Query(
        """
        SELECT * FROM media_items
        WHERE isMediaStore = 1 AND status = 'SAVED' AND folderId IS NOT NULL
          AND (appliedFolderId IS NULL OR appliedFolderId != folderId)
          -- Lo de la carpeta Drive va a la nube: no se reubica también en la galería
          AND folderId NOT IN (SELECT id FROM folders WHERE isDriveSync = 1)
        """
    )
    suspend fun getPendingGalleryMovesOnce(): List<MediaItemEntity>

    @Query("UPDATE media_items SET appliedFolderId = :folderId, updatedAt = :now WHERE id = :id")
    suspend fun markGalleryMoveApplied(id: Long, folderId: Long, now: Long = System.currentTimeMillis())

    @Query("DELETE FROM media_items WHERE id IN (:ids)")
    suspend fun deleteByIds(ids: List<Long>)

    // ─── Google Drive ───────────────────────────────────────

    @Query("SELECT * FROM folders WHERE isDriveSync = 1 ORDER BY createdAt ASC LIMIT 1")
    suspend fun getDriveFolder(): FolderEntity?

    @Query(
        """
        SELECT m.* FROM media_items m INNER JOIN folders f ON m.folderId = f.id
        WHERE f.isDriveSync = 1 AND m.status = 'SAVED' AND m.driveFileId IS NULL
        ORDER BY m.updatedAt ASC
        """
    )
    fun observePendingDriveUploads(): Flow<List<MediaItemEntity>>

    @Query(
        """
        SELECT m.* FROM media_items m INNER JOIN folders f ON m.folderId = f.id
        WHERE f.isDriveSync = 1 AND m.status = 'SAVED' AND m.driveFileId IS NULL
        ORDER BY m.updatedAt ASC
        """
    )
    suspend fun getPendingDriveUploadsOnce(): List<MediaItemEntity>

    @Query("UPDATE media_items SET driveFileId = :fileId WHERE id = :id")
    suspend fun markDriveUploaded(id: Long, fileId: String)
}
