package com.example

import android.content.IntentSender
import android.net.Uri
import com.example.data.local.MediaKind
import com.example.data.storage.GalleryStore
import com.example.data.storage.ScannedMediaMetadata

/** Galería en memoria para tests: simula MediaStore y registra los movimientos. */
class FakeGalleryStore(
    var items: List<ScannedMediaMetadata> = emptyList(),
    private val failingUris: Set<String> = emptySet()
) : GalleryStore {

    override val isSupported: Boolean = true

    /** uri -> nombre del álbum al que se movió */
    val moves = mutableMapOf<String, String>()

    override suspend fun queryAll(): List<ScannedMediaMetadata> = items

    // Los IntentSender solo los usa la UI; en tests de repositorio no hacen falta
    override fun buildWriteRequest(uris: List<Uri>): IntentSender? = null

    override fun buildTrashRequest(uris: List<Uri>): IntentSender? = null

    override suspend fun moveToAlbum(uri: Uri, albumName: String): Boolean {
        if (uri.toString() in failingUris) return false
        moves[uri.toString()] = albumName
        return true
    }

    companion object {
        fun photo(id: Int, takenMs: Long = 1_563_100_000_000L) = ScannedMediaMetadata(
            uriString = "content://media/external/images/media/$id",
            displayName = "IMG_$id.jpg",
            mimeType = "image/jpeg",
            mediaKind = MediaKind.IMAGE,
            sizeBytes = 1000L,
            durationMs = 0L,
            dateTakenMs = takenMs,
            isMediaStore = true
        )
    }
}
