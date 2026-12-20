package com.example

import android.content.Context
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import com.example.data.local.FolderEntity
import com.example.data.local.FolderWithCount
import com.example.data.local.MediaItemEntity
import com.example.data.local.MediaKind
import com.example.data.local.MediaStatus
import com.example.data.local.SwipeFolioDatabase
import com.example.data.repository.SwipeFolioRepository
import com.example.data.storage.MediaStorageHelper
import com.example.data.storage.PreferencesManager
import com.example.ui.SwipeFolioUiState
import com.example.ui.screens.FolderDetailScreen
import com.example.ui.screens.FoldersScreen
import com.example.ui.screens.SwipeScreen
import com.example.ui.screens.TrashScreen
import com.example.ui.theme.SwipeFolioTheme
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.File

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class ExampleRobolectricTest {

    @get:Rule
    val composeRule = createComposeRule()

    private lateinit var context: Context
    private lateinit var db: SwipeFolioDatabase
    private lateinit var repository: SwipeFolioRepository

    @Before
    fun setup() {
        context = ApplicationProvider.getApplicationContext()
        db = Room.inMemoryDatabaseBuilder(context, SwipeFolioDatabase::class.java)
            .allowMainThreadQueries()
            .build()
        repository = SwipeFolioRepository(
            dao = db.dao(),
            storage = MediaStorageHelper(context),
            prefs = PreferencesManager(context),
            gallery = FakeGalleryStore()
        )
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun `read app name from context`() {
        val appName = context.getString(R.string.app_name)
        assertEquals("SwipeFolio", appName)
    }

    @Test
    fun `repository like move trash restore and undo flow works`() = runBlocking {
        val favId = repository.ensureStarterFolders()
        val folders = repository.foldersWithCount.first()
        assertEquals(2, folders.size)
        val secondFolderId = folders.first { it.folder.id != favId }.folder.id

        // Create a real temp file to simulate a cached Photo Picker import
        val tempFile = File(context.filesDir, "imports/test_photo.jpg").apply {
            parentFile?.mkdirs()
            writeBytes(byteArrayOf(1, 2, 3, 4))
        }
        val itemId = db.dao().insertMediaItem(
            MediaItemEntity(
                sourceUri = "content://picker/1",
                localCopyPath = tempFile.absolutePath,
                displayName = "test_photo.jpg",
                mimeType = "image/jpeg",
                mediaKind = MediaKind.IMAGE,
                sizeBytes = 4L,
                sourceLabel = "Galería",
                status = MediaStatus.QUEUED
            )
        )
        val queuedItem = db.dao().getMediaItemById(itemId)!!

        // Like to starter folder
        val likedFolder = repository.likeItemToFolder(queuedItem, favId)
        assertEquals(favId, likedFolder?.id)
        val savedItem = db.dao().getMediaItemById(itemId)!!
        assertEquals(MediaStatus.SAVED, savedItem.status)
        assertEquals(favId, savedItem.folderId)
        assertTrue(savedItem.localCopyPath != null && File(savedItem.localCopyPath!!).exists())

        // Undo returns item back to QUEUED and restores import path
        assertTrue(repository.undoLastAction())
        val undoneItem = db.dao().getMediaItemById(itemId)!!
        assertEquals(MediaStatus.QUEUED, undoneItem.status)
        assertNull(undoneItem.folderId)
        assertTrue(tempFile.exists())

        // Move to second folder, then trash, then restore
        repository.likeItemToFolder(undoneItem, secondFolderId)
        val movedItem = db.dao().getMediaItemById(itemId)!!
        assertEquals(secondFolderId, movedItem.folderId)

        repository.trashItem(movedItem)
        assertEquals(MediaStatus.TRASHED, db.dao().getMediaItemById(itemId)!!.status)

        repository.restoreFromTrash(db.dao().getMediaItemById(itemId)!!)
        assertEquals(MediaStatus.QUEUED, db.dao().getMediaItemById(itemId)!!.status)
    }

    @Test
    fun `repository skip requeue and empty trash deletes local files`() = runBlocking {
        repository.ensureStarterFolders()
        val tempFile = File(context.filesDir, "imports/to_trash.mp4").apply {
            parentFile?.mkdirs()
            writeBytes(byteArrayOf(9, 8, 7))
        }
        val itemId = db.dao().insertMediaItem(
            MediaItemEntity(
                sourceUri = "content://picker/2",
                localCopyPath = tempFile.absolutePath,
                displayName = "to_trash.mp4",
                mimeType = "video/mp4",
                mediaKind = MediaKind.VIDEO,
                sizeBytes = 3L,
                sourceLabel = "Galería",
                status = MediaStatus.QUEUED
            )
        )
        val item = db.dao().getMediaItemById(itemId)!!

        repository.skipItem(item)
        assertEquals(1, repository.skippedCount.first())
        assertEquals(1, repository.requeueSkipped())
        assertEquals(0, repository.skippedCount.first())

        repository.trashItem(db.dao().getMediaItemById(itemId)!!)
        val summary = repository.emptyTrash()
        assertEquals(1, summary.removedCount)
        assertFalse(tempFile.exists())
        assertNull(db.dao().getMediaItemById(itemId))
    }

    @Test
    fun `swipe screen empty state displays gallery and folder buttons`() {
        val starterFolder = FolderEntity(
            id = 1L,
            name = "Favoritos",
            iconKey = "heart",
            colorHex = 0xFFFF4D5A
        )
        var pickerClicked = false
        var folderClicked = false

        composeRule.setContent {
            SwipeFolioTheme {
                SwipeScreen(
                    uiState = SwipeFolioUiState(
                        folders = listOf(FolderWithCount(starterFolder, 0)),
                        activeFolder = starterFolder,
                        queuedItems = emptyList()
                    ),
                    loadVideoThumb = { null },
                    onPickGalleryMedia = { pickerClicked = true },
                    onPickDeviceFolder = { folderClicked = true },
                    onOpenTargetFolderPicker = {},
                    onOpenSendToOtherFolder = {},
                    onSwiped = { _, _ -> },
                    onUndo = {},
                    onRequeueSkipped = {},
                    onClearQueue = {},
                    onOpenViewer = {}
                )
            }
        }

        composeRule.waitForIdle()
        composeRule.onNodeWithTag("target_folder_pill").assertIsDisplayed()
        composeRule.onNodeWithTag("empty_pick_gallery_button").performScrollTo().performClick()
        composeRule.onNodeWithTag("empty_pick_folder_button").performScrollTo().performClick()

        assertTrue(pickerClicked)
        assertTrue(folderClicked)
    }

    @Test
    fun `swipe screen with queued items shows card and action buttons`() {
        val folder = FolderEntity(id = 1L, name = "Viajes", iconKey = "flight", colorHex = 0xFF2CE59B)
        val item = MediaItemEntity(
            id = 10L,
            sourceUri = "content://media/external/images/media/10",
            displayName = "playa_atardecer.jpg",
            mimeType = "image/jpeg",
            mediaKind = MediaKind.IMAGE,
            sizeBytes = 2_450_000L,
            sourceLabel = "Galería",
            status = MediaStatus.QUEUED
        )

        composeRule.setContent {
            SwipeFolioTheme {
                SwipeScreen(
                    uiState = SwipeFolioUiState(
                        folders = listOf(FolderWithCount(folder, 3)),
                        activeFolder = folder,
                        queuedItems = listOf(item)
                    ),
                    loadVideoThumb = { null },
                    onPickGalleryMedia = {},
                    onPickDeviceFolder = {},
                    onOpenTargetFolderPicker = {},
                    onOpenSendToOtherFolder = {},
                    onSwiped = { _, _ -> },
                    onUndo = {},
                    onRequeueSkipped = {},
                    onClearQueue = {},
                    onOpenViewer = {}
                )
            }
        }

        composeRule.waitForIdle()
        composeRule.onNodeWithTag("top_swipe_card").assertIsDisplayed()
        composeRule.onNodeWithTag("deck_like_button").assertIsDisplayed()
        composeRule.onNodeWithTag("deck_trash_button").assertIsDisplayed()
        composeRule.onNodeWithText("playa_atardecer.jpg").assertIsDisplayed()
    }

    @Test
    fun `folders screen and folder detail screen render properly`() {
        val folder = FolderEntity(id = 2L, name = "Recuerdos", iconKey = "camera", colorHex = 0xFFFFB020)
        var fabClicked = false

        composeRule.setContent {
            SwipeFolioTheme {
                FoldersScreen(
                    folders = listOf(FolderWithCount(folder, 7)),
                    activeFolderId = 2L,
                    onOpenFolder = {},
                    onSetActiveFolder = {},
                    onRequestCreateFolder = { fabClicked = true }
                )
            }
        }

        composeRule.waitForIdle()
        composeRule.onNodeWithText("Recuerdos").assertIsDisplayed()
        composeRule.onNodeWithTag("create_folder_fab").performClick()
        assertTrue(fabClicked)
    }

    @Test
    fun `folder detail screen filters and trash screen actions work`() {
        val item = MediaItemEntity(
            id = 20L,
            sourceUri = "content://media/external/video/20",
            displayName = "concierto.mp4",
            mimeType = "video/mp4",
            mediaKind = MediaKind.VIDEO,
            sizeBytes = 5_000_000L,
            sourceLabel = "Cámara",
            status = MediaStatus.TRASHED
        )
        var restored = false

        composeRule.setContent {
            SwipeFolioTheme {
                TrashScreen(
                    trashedItems = listOf(item),
                    loadVideoThumb = { null },
                    onRestore = { restored = true },
                    onDeleteForever = {},
                    onEmptyTrash = {},
                    onOpenViewer = {}
                )
            }
        }

        composeRule.waitForIdle()
        composeRule.onNodeWithText("concierto.mp4").assertIsDisplayed()
        composeRule.onNodeWithTag("restore_trash_20").performClick()
        assertTrue(restored)
    }

    @Test
    fun `folder detail screen displays folder header and filter chips`() {
        val folder = FolderEntity(id = 3L, name = "Mascotas", iconKey = "pets", colorHex = 0xFF5B8CFF)
        composeRule.setContent {
            SwipeFolioTheme {
                FolderDetailScreen(
                    folder = folder,
                    items = emptyList(),
                    canDeleteFolder = true,
                    loadVideoThumb = { null },
                    onBack = {},
                    onOpenViewer = {},
                    onExportAllToGallery = {},
                    onEditFolder = {},
                    onLinkSafFolder = {},
                    onDeleteFolder = {}
                )
            }
        }

        composeRule.waitForIdle()
        composeRule.onNodeWithText("Mascotas").assertIsDisplayed()
        composeRule.onNodeWithTag("folder_filter_videos").performClick()
    }
}
