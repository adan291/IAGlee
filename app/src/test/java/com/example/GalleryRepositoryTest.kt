package com.example

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import com.example.data.local.ALL_MIGRATIONS
import com.example.data.local.MediaStatus
import com.example.data.local.SwipeFolioDatabase
import com.example.data.repository.SwipeFolioRepository
import com.example.data.storage.MediaStorageHelper
import com.example.data.storage.MediaStoreGalleryStore
import com.example.data.storage.PreferencesManager
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.File

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class GalleryRepositoryTest {

    private lateinit var context: Context
    private lateinit var db: SwipeFolioDatabase
    private lateinit var gallery: FakeGalleryStore
    private lateinit var repository: SwipeFolioRepository

    @Before
    fun setup() {
        context = ApplicationProvider.getApplicationContext()
        db = Room.inMemoryDatabaseBuilder(context, SwipeFolioDatabase::class.java)
            .allowMainThreadQueries()
            .build()
        gallery = FakeGalleryStore(items = listOf(FakeGalleryStore.photo(1), FakeGalleryStore.photo(2)))
        repository = SwipeFolioRepository(db.dao(), MediaStorageHelper(context), PreferencesManager(context), gallery)
    }

    @After
    fun tearDown() = db.close()

    @Test
    fun `importar galeria no copia archivos y no duplica al repetir`() = runBlocking {
        assertEquals(2, repository.importFromGallery().addedCount)
        val queued = repository.queuedItems.first()
        assertTrue(queued.all { it.isMediaStore && it.localCopyPath == null && it.dateTakenMs != null })
        assertFalse(File(context.filesDir, "imports").exists())

        // Una en papelera y otra en carpeta: ninguna debe volver a la cola al reimportar
        val favId = repository.ensureStarterFolders()
        repository.trashItem(queued[0])
        repository.likeItemToFolder(queued[1], favId)
        assertEquals(0, repository.importFromGallery().addedCount)
    }

    @Test
    fun `guardar foto de galeria queda pendiente y aplicar la mueve al album`() = runBlocking {
        val favId = repository.ensureStarterFolders()
        repository.importFromGallery()
        val item = repository.queuedItems.first().first()

        repository.likeItemToFolder(item, favId)
        val saved = db.dao().getMediaItemById(item.id)!!
        assertEquals(MediaStatus.SAVED, saved.status)
        assertNull("no debe crear copia local", saved.localCopyPath)
        assertTrue(saved.hasPendingGalleryMove)
        assertEquals(1, repository.pendingGalleryMoves.first().size)

        val result = repository.applyGalleryMoves(repository.pendingGalleryMovesOnce())
        assertEquals(1, result.moved)
        assertEquals("Favoritos", gallery.moves[item.sourceUri])
        assertEquals(0, repository.pendingGalleryMoves.first().size)
        assertFalse(db.dao().getMediaItemById(item.id)!!.hasPendingGalleryMove)
    }

    @Test
    fun `deshacer un guardado de galeria no toca archivos`() = runBlocking {
        val favId = repository.ensureStarterFolders()
        repository.importFromGallery()
        val item = repository.queuedItems.first().first()
        repository.likeItemToFolder(item, favId)

        assertTrue(repository.undoLastAction())
        val undone = db.dao().getMediaItemById(item.id)!!
        assertEquals(MediaStatus.QUEUED, undone.status)
        assertEquals(0, repository.pendingGalleryMoves.first().size)
        assertTrue(gallery.moves.isEmpty())
    }

    @Test
    fun `un fallo al mover no marca la foto como colocada`() = runBlocking {
        gallery = FakeGalleryStore(
            items = listOf(FakeGalleryStore.photo(1), FakeGalleryStore.photo(2)),
            failingUris = setOf(FakeGalleryStore.photo(2).uriString)
        )
        repository = SwipeFolioRepository(db.dao(), MediaStorageHelper(context), PreferencesManager(context), gallery)
        val favId = repository.ensureStarterFolders()
        repository.importFromGallery()
        repository.queuedItems.first().forEach { repository.likeItemToFolder(it, favId) }

        val result = repository.applyGalleryMoves(repository.pendingGalleryMovesOnce())
        assertEquals(1, result.moved)
        assertEquals(1, result.failed)
        assertEquals(1, repository.pendingGalleryMoves.first().size) // se reintentará
    }

    @Test
    fun `vaciar papelera deja las fotos de galeria para el sistema`() = runBlocking {
        repository.ensureStarterFolders()
        repository.importFromGallery()
        val item = repository.queuedItems.first().first()
        repository.trashItem(item)

        val summary = repository.emptyTrash()
        assertEquals(0, summary.removedCount)
        assertEquals(listOf(item.id), summary.galleryItemsPending.map { it.id })
        assertFalse(repository.permanentlyDeleteItem(db.dao().getMediaItemById(item.id)!!))
        // Sigue en la app hasta que el sistema confirme
        assertEquals(1, repository.trashedItems.first().size)

        repository.finalizeGalleryTrash(summary.galleryItemsPending)
        assertEquals(0, repository.trashedItems.first().size)
    }

    @Test
    fun `ruta del album se limpia de caracteres no validos`() {
        assertEquals("Pictures/SwipeFolio/Viaje_ Roma/", MediaStoreGalleryStore.albumRelativePath("Viaje: Roma"))
        assertEquals("Pictures/SwipeFolio/General/", MediaStoreGalleryStore.albumRelativePath("  "))
    }

    @Test
    fun `la migracion 1 a 2 conserva los datos`() {
        val name = "migration-test.db"
        context.deleteDatabase(name)
        // Esquema v1 exacto, tal como lo generaba Room en la versión anterior
        SQLiteDatabase.openOrCreateDatabase(context.getDatabasePath(name).apply { parentFile?.mkdirs() }, null).use { v1 ->
            v1.execSQL("CREATE TABLE IF NOT EXISTS `folders` (`id` INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, `name` TEXT NOT NULL, `iconKey` TEXT NOT NULL, `colorHex` INTEGER NOT NULL, `safTreeUri` TEXT, `safDisplayName` TEXT, `createdAt` INTEGER NOT NULL)")
            v1.execSQL("CREATE TABLE IF NOT EXISTS `media_items` (`id` INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, `sourceUri` TEXT NOT NULL, `localCopyPath` TEXT, `safSavedUri` TEXT, `displayName` TEXT NOT NULL, `mimeType` TEXT NOT NULL, `mediaKind` TEXT NOT NULL, `sizeBytes` INTEGER NOT NULL, `durationMs` INTEGER NOT NULL, `sourceLabel` TEXT NOT NULL, `isFromSafSource` INTEGER NOT NULL, `status` TEXT NOT NULL, `folderId` INTEGER, `addedAt` INTEGER NOT NULL, `updatedAt` INTEGER NOT NULL)")
            v1.execSQL("CREATE INDEX IF NOT EXISTS `index_media_items_status` ON `media_items` (`status`)")
            v1.execSQL("CREATE INDEX IF NOT EXISTS `index_media_items_folderId` ON `media_items` (`folderId`)")
            v1.execSQL("CREATE INDEX IF NOT EXISTS `index_media_items_sourceUri` ON `media_items` (`sourceUri`)")
            v1.execSQL("CREATE TABLE IF NOT EXISTS room_master_table (id INTEGER PRIMARY KEY,identity_hash TEXT)")
            v1.execSQL("INSERT OR REPLACE INTO room_master_table (id,identity_hash) VALUES(42, 'bc59424b7a3fcf4d4c6e2fb3c456aa26')")
            v1.execSQL("INSERT INTO folders (id, name, iconKey, colorHex, createdAt) VALUES (7, 'Viajes', 'flight', 1, 0)")
            v1.execSQL("INSERT INTO media_items (sourceUri, displayName, mimeType, mediaKind, sizeBytes, durationMs, sourceLabel, isFromSafSource, status, folderId, addedAt, updatedAt) VALUES ('content://x/1', 'a.jpg', 'image/jpeg', 'IMAGE', 1, 0, 'Galería', 0, 'SAVED', 7, 0, 0)")
            v1.version = 1
        }

        val migrated = Room.databaseBuilder(context, SwipeFolioDatabase::class.java, name)
            .addMigrations(*ALL_MIGRATIONS)
            .allowMainThreadQueries()
            .build()
        runBlocking {
            val folder = migrated.dao().getFolderById(7)!!
            assertEquals("Viajes", folder.name)
            val items = migrated.dao().getFolderItemsOnce(7)
            assertEquals(1, items.size)
            assertFalse(items[0].isMediaStore)
            assertNull(items[0].dateTakenMs)
            // v3: carpeta Drive
            assertFalse(folder.isDriveSync)
            assertNull(items[0].driveFileId)
        }
        migrated.close()
        context.deleteDatabase(name)
    }
}
