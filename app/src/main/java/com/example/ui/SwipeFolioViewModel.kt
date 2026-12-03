package com.example.ui

import android.app.Application
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.example.data.local.FolderEntity
import com.example.data.local.FolderWithCount
import com.example.data.local.MediaItemEntity
import com.example.data.local.SwipeFolioDatabase
import com.example.data.repository.SwipeFolioRepository
import android.content.IntentSender
import com.example.data.storage.MediaStoreGalleryStore
import com.example.data.storage.MediaStorageHelper
import com.example.data.storage.PreferencesManager
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class SwipeFolioUiState(
    val folders: List<FolderWithCount> = emptyList(),
    val activeFolder: FolderEntity? = null,
    val queuedItems: List<MediaItemEntity> = emptyList(),
    val trashedItems: List<MediaItemEntity> = emptyList(),
    val skippedCount: Int = 0,
    val canUndo: Boolean = false,
    val lastSourceLabel: String = "Galería",
    val isImporting: Boolean = false,
    /** Guardados en carpeta cuyo archivo real de la galería aún no se ha movido. */
    val pendingGalleryMoveCount: Int = 0,
    /** Android 11+: se puede trabajar con la galería real (mover/borrar originales). */
    val gallerySupported: Boolean = false,
    val isApplyingGallery: Boolean = false
)

/** Petición al sistema que necesita la confirmación del usuario (diálogo de Android). */
sealed class SystemRequest(val intentSender: IntentSender) {
    class MoveGallery(sender: IntentSender, val items: List<MediaItemEntity>) : SystemRequest(sender)
    class TrashGallery(sender: IntentSender, val items: List<MediaItemEntity>) : SystemRequest(sender)
}

class SwipeFolioViewModel(application: Application) : AndroidViewModel(application) {

    private val database = SwipeFolioDatabase.getInstance(application)
    private val storage = MediaStorageHelper(application)
    private val prefs = PreferencesManager(application)
    private val gallery = MediaStoreGalleryStore(application)
    private val repository = SwipeFolioRepository(database.dao(), storage, prefs, gallery)

    private val _isImporting = MutableStateFlow(false)
    private val _isApplyingGallery = MutableStateFlow(false)
    private val _snackbarMessage = MutableStateFlow<String?>(null)
    val snackbarMessage: StateFlow<String?> = _snackbarMessage.asStateFlow()

    private val _systemRequest = MutableStateFlow<SystemRequest?>(null)
    val systemRequest: StateFlow<SystemRequest?> = _systemRequest.asStateFlow()

    val uiState: StateFlow<SwipeFolioUiState> = combine(
        repository.foldersWithCount,
        repository.activeFolderId,
        repository.queuedItems,
        repository.trashedItems,
        repository.skippedCount,
        repository.canUndo,
        repository.lastSourceLabel,
        _isImporting,
        repository.pendingGalleryMoves,
        _isApplyingGallery
    ) { values ->
        @Suppress("UNCHECKED_CAST")
        val folders = values[0] as List<FolderWithCount>
        val activeId = values[1] as Long?
        @Suppress("UNCHECKED_CAST")
        val queued = values[2] as List<MediaItemEntity>
        @Suppress("UNCHECKED_CAST")
        val trashed = values[3] as List<MediaItemEntity>
        val skipped = values[4] as Int
        val canUndo = values[5] as Boolean
        val sourceLabel = (values[6] as String?) ?: "Galería"
        val importing = values[7] as Boolean
        @Suppress("UNCHECKED_CAST")
        val pendingMoves = values[8] as List<MediaItemEntity>
        val applying = values[9] as Boolean

        val activeFolder = folders.firstOrNull { it.folder.id == activeId }?.folder
            ?: folders.firstOrNull()?.folder

        SwipeFolioUiState(
            folders = folders,
            activeFolder = activeFolder,
            queuedItems = queued,
            trashedItems = trashed,
            skippedCount = skipped,
            canUndo = canUndo,
            lastSourceLabel = sourceLabel,
            isImporting = importing,
            pendingGalleryMoveCount = pendingMoves.size,
            gallerySupported = gallery.isSupported,
            isApplyingGallery = applying
        )
    }.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = SwipeFolioUiState()
    )

    init {
        viewModelScope.launch {
            repository.ensureStarterFolders()
        }
    }

    fun clearSnackbar() {
        _snackbarMessage.value = null
    }

    fun observeFolderItems(folderId: Long): Flow<List<MediaItemEntity>> =
        repository.observeFolderItems(folderId)

    // ─── Galería real ────────────────────────────────────────

    fun importFromGallery() {
        viewModelScope.launch {
            _isImporting.value = true
            val result = runCatching { repository.importFromGallery() }
            _isImporting.value = false
            _snackbarMessage.value = result.fold(
                onSuccess = {
                    if (it.addedCount > 0) "${it.addedCount} foto(s) y vídeo(s) de la galería en tu cola"
                    else "No hay fotos nuevas en la galería"
                },
                onFailure = { "No se pudo leer la galería: ${it.message}" }
            )
        }
    }

    fun onGalleryPermissionDenied() {
        _snackbarMessage.value = "Sin permiso no se puede leer la galería. Puedes elegir fotos sueltas con \"Elegir de Galería\"."
    }

    /** Pide permiso para mover a sus álbumes las fotos guardadas en carpetas. */
    fun applyGalleryMoves() {
        viewModelScope.launch {
            val items = repository.pendingGalleryMovesOnce()
            if (items.isEmpty()) return@launch
            val sender = gallery.buildWriteRequest(items.map { Uri.parse(it.sourceUri) })
            if (sender == null) {
                _snackbarMessage.value = "Tu versión de Android no permite mover fotos de la galería"
                return@launch
            }
            _systemRequest.value = SystemRequest.MoveGallery(sender, items)
        }
    }

    private fun requestGalleryTrash(items: List<MediaItemEntity>) {
        if (items.isEmpty()) return
        val sender = gallery.buildTrashRequest(items.map { Uri.parse(it.sourceUri) }) ?: return
        _systemRequest.value = SystemRequest.TrashGallery(sender, items)
    }

    /** Resultado del diálogo del sistema. */
    fun onSystemRequestResult(granted: Boolean) {
        val request = _systemRequest.value ?: return
        _systemRequest.value = null
        if (!granted) {
            _snackbarMessage.value = "Cancelado: no se ha cambiado nada en la galería"
            return
        }
        viewModelScope.launch {
            when (request) {
                is SystemRequest.MoveGallery -> {
                    _isApplyingGallery.value = true
                    val result = repository.applyGalleryMoves(request.items)
                    _isApplyingGallery.value = false
                    _snackbarMessage.value = if (result.failed == 0) {
                        "${result.moved} archivo(s) colocados en Galería › SwipeFolio"
                    } else {
                        "${result.moved} colocados, ${result.failed} no se pudieron mover"
                    }
                }
                is SystemRequest.TrashGallery -> {
                    // El sistema ya los ha enviado a su papelera (recuperables 30 días)
                    repository.finalizeGalleryTrash(request.items)
                    _snackbarMessage.value =
                        "${request.items.size} archivo(s) enviados a la papelera del móvil (30 días para recuperarlos)"
                }
            }
        }
    }

    fun importFromPicker(uris: List<Uri>) {
        if (uris.isEmpty()) return
        viewModelScope.launch {
            _isImporting.value = true
            val result = repository.importFromPicker(uris)
            _isImporting.value = false
            _snackbarMessage.value = if (result.addedCount > 0) {
                "${result.addedCount} archivo(s) añadidos a tu cola"
            } else {
                "Esos elementos ya están guardados o en tu cola"
            }
        }
    }

    fun importFromSafFolder(treeUri: Uri) {
        viewModelScope.launch {
            _isImporting.value = true
            val result = repository.importFromSafFolder(treeUri)
            _isImporting.value = false
            _snackbarMessage.value = if (result.addedCount > 0) {
                "${result.addedCount} archivo(s) cargados de \"${result.sourceLabel}\""
            } else {
                "No se encontraron archivos nuevos en \"${result.sourceLabel}\""
            }
        }
    }

    fun likeItem(item: MediaItemEntity, targetFolderIdOverride: Long? = null) {
        viewModelScope.launch {
            val targetId = targetFolderIdOverride
                ?: uiState.value.activeFolder?.id
                ?: repository.ensureStarterFolders()
            val folder = repository.likeItemToFolder(item, targetId)
            if (folder != null) {
                _snackbarMessage.value = "Guardado en \"${folder.name}\""
            }
        }
    }

    fun trashItem(item: MediaItemEntity) {
        viewModelScope.launch {
            repository.trashItem(item)
        }
    }

    fun skipItem(item: MediaItemEntity) {
        viewModelScope.launch {
            repository.skipItem(item)
        }
    }

    fun undoLastAction() {
        viewModelScope.launch {
            val ok = repository.undoLastAction()
            if (ok) {
                _snackbarMessage.value = "Última acción deshecha"
            }
        }
    }

    fun requeueSkipped() {
        viewModelScope.launch {
            val count = repository.requeueSkipped()
            if (count > 0) {
                _snackbarMessage.value = "$count elemento(s) omitidos vueltos a la cola"
            }
        }
    }

    fun clearQueue() {
        viewModelScope.launch {
            val count = repository.clearQueue()
            if (count > 0) {
                _snackbarMessage.value = "Cola vaciada ($count elemento(s))"
            }
        }
    }

    fun selectActiveFolder(folderId: Long) {
        viewModelScope.launch {
            repository.selectActiveFolder(folderId)
        }
    }

    fun createFolder(
        name: String,
        iconKey: String,
        colorHex: Long,
        safTreeUri: Uri?
    ) {
        if (name.isBlank()) return
        viewModelScope.launch {
            repository.createFolder(name, iconKey, colorHex, safTreeUri)
            _snackbarMessage.value = "Carpeta \"${name.trim()}\" creada y seleccionada"
        }
    }

    fun updateFolder(
        folderId: Long,
        name: String,
        iconKey: String,
        colorHex: Long,
        safTreeUri: Uri?,
        keepExistingSafIfNull: Boolean
    ) {
        if (name.isBlank()) return
        viewModelScope.launch {
            repository.updateFolderDetails(
                folderId = folderId,
                name = name,
                iconKey = iconKey,
                colorHex = colorHex,
                safTreeUri = safTreeUri,
                keepExistingSafIfNull = keepExistingSafIfNull
            )
            _snackbarMessage.value = "Carpeta \"${name.trim()}\" actualizada"
        }
    }

    fun linkFolderToSaf(folderId: Long, safTreeUri: Uri?) {
        viewModelScope.launch {
            repository.updateFolderLink(folderId, safTreeUri)
            _snackbarMessage.value = if (safTreeUri != null) {
                "Carpeta vinculada al almacenamiento del dispositivo"
            } else {
                "Vínculo de carpeta eliminado"
            }
        }
    }

    fun deleteFolder(folder: FolderEntity) {
        viewModelScope.launch {
            repository.deleteFolder(folder)
            _snackbarMessage.value = "Carpeta \"${folder.name}\" eliminada"
        }
    }

    fun restoreFromTrash(item: MediaItemEntity) {
        viewModelScope.launch {
            repository.restoreFromTrash(item)
            _snackbarMessage.value = "\"${item.displayName}\" restaurado a la cola"
        }
    }

    fun permanentlyDelete(item: MediaItemEntity) {
        if (item.isMediaStore) {
            requestGalleryTrash(listOf(item))
            return
        }
        viewModelScope.launch {
            val physical = repository.permanentlyDeleteItem(item)
            _snackbarMessage.value = if (physical) {
                "\"${item.displayName}\" eliminado del almacenamiento"
            } else {
                "\"${item.displayName}\" quitado de la papelera"
            }
        }
    }

    fun emptyTrash() {
        viewModelScope.launch {
            val summary = repository.emptyTrash()
            if (summary.removedCount > 0) {
                _snackbarMessage.value = if (summary.physicallyDeletedCount > 0) {
                    "Papelera vaciada (${summary.physicallyDeletedCount} archivo(s) borrados)"
                } else {
                    "Papelera vaciada (${summary.removedCount} elemento(s))"
                }
            }
            // Las fotos de la galería necesitan la confirmación del sistema
            requestGalleryTrash(summary.galleryItemsPending)
        }
    }

    fun moveItemToFolder(item: MediaItemEntity, targetFolderId: Long) {
        viewModelScope.launch {
            val folder = repository.moveItemToFolder(item, targetFolderId)
            if (folder != null) {
                _snackbarMessage.value = "Guardado en \"${folder.name}\""
            }
        }
    }

    fun exportItemToGallery(item: MediaItemEntity, folderName: String) {
        viewModelScope.launch {
            val ok = repository.exportItemToGallery(item, folderName)
            _snackbarMessage.value = if (ok) {
                "Exportado a Galería/SwipeFolio/$folderName"
            } else {
                "No se pudo exportar este archivo"
            }
        }
    }

    fun exportAllFolderItems(folderName: String, items: List<MediaItemEntity>) {
        if (items.isEmpty()) return
        viewModelScope.launch {
            var count = 0
            for (item in items) {
                if (repository.exportItemToGallery(item, folderName)) count++
            }
            _snackbarMessage.value = "$count archivo(s) exportados a Galería/SwipeFolio/$folderName"
        }
    }

    fun shareItem(context: Context, item: MediaItemEntity) {
        val intent = storage.buildShareIntent(item) ?: return
        val chooser = Intent.createChooser(intent, "Compartir archivo").apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        runCatching { context.startActivity(chooser) }
    }

    suspend fun loadVideoThumbnail(uriString: String): Bitmap? {
        return storage.getVideoThumbnail(uriString)
    }
}
