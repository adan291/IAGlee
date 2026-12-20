package com.example.ui

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.ui.Alignment
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.TextButton
import androidx.core.content.ContextCompat
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material.icons.outlined.Folder
import androidx.compose.material.icons.outlined.Style
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Folder
import androidx.compose.material.icons.rounded.Style
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.example.R
import com.example.data.local.FolderEntity
import com.example.data.local.MediaItemEntity
import com.example.data.local.MediaStatus
import com.example.ui.components.CreateFolderDialog
import com.example.ui.components.FolderPickerBottomSheet
import com.example.ui.components.MediaViewerDialog
import com.example.ui.components.SwipeDirection
import com.example.ui.screens.FolderDetailScreen
import com.example.ui.screens.FoldersScreen
import com.example.ui.screens.SwipeScreen
import com.example.ui.screens.TrashScreen
import kotlinx.coroutines.delay

const val ROUTE_SWIPE = "swipe"
const val ROUTE_FOLDERS = "folders"
const val ROUTE_FOLDER_DETAIL = "folder_detail/{folderId}"
const val ROUTE_TRASH = "trash"

private data class TopNavDestination(
    val route: String,
    val labelRes: Int,
    val selectedIcon: ImageVector,
    val unselectedIcon: ImageVector,
    val testTag: String
)

private val TopDestinations = listOf(
    TopNavDestination(
        route = ROUTE_SWIPE,
        labelRes = R.string.nav_swipe,
        selectedIcon = Icons.Rounded.Style,
        unselectedIcon = Icons.Outlined.Style,
        testTag = "nav_swipe"
    ),
    TopNavDestination(
        route = ROUTE_FOLDERS,
        labelRes = R.string.nav_folders,
        selectedIcon = Icons.Rounded.Folder,
        unselectedIcon = Icons.Outlined.Folder,
        testTag = "nav_folders"
    ),
    TopNavDestination(
        route = ROUTE_TRASH,
        labelRes = R.string.nav_trash,
        selectedIcon = Icons.Rounded.Delete,
        unselectedIcon = Icons.Outlined.DeleteOutline,
        testTag = "nav_trash"
    )
)

private fun galleryReadPermissions(): Array<String> = when {
    Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE -> arrayOf(
        Manifest.permission.READ_MEDIA_IMAGES,
        Manifest.permission.READ_MEDIA_VIDEO,
        Manifest.permission.READ_MEDIA_VISUAL_USER_SELECTED
    )
    Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU -> arrayOf(
        Manifest.permission.READ_MEDIA_IMAGES,
        Manifest.permission.READ_MEDIA_VIDEO
    )
    else -> arrayOf(Manifest.permission.READ_EXTERNAL_STORAGE)
}

private enum class GalleryAccess { FULL, PARTIAL, NONE }

private fun isGranted(context: Context, permission: String) =
    ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED

private fun galleryAccessLevel(context: Context): GalleryAccess = when {
    Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU -> when {
        isGranted(context, Manifest.permission.READ_MEDIA_IMAGES) -> GalleryAccess.FULL
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE &&
            isGranted(context, Manifest.permission.READ_MEDIA_VISUAL_USER_SELECTED) -> GalleryAccess.PARTIAL
        else -> GalleryAccess.NONE
    }
    isGranted(context, Manifest.permission.READ_EXTERNAL_STORAGE) -> GalleryAccess.FULL
    else -> GalleryAccess.NONE
}

private fun openAppSettings(context: Context) {
    val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null))
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    runCatching { context.startActivity(intent) }
}

@Composable
fun SwipeFolioApp(
    viewModel: SwipeFolioViewModel = viewModel()
) {
    val context = LocalContext.current
    val navController = rememberNavController()
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val snackbarMessage by viewModel.snackbarMessage.collectAsStateWithLifecycle()
    val currentTheme by viewModel.theme.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }

    val navBackStackEntry by navController.currentBackStackEntryAsState()
    val currentRoute = navBackStackEntry?.destination?.route ?: ROUTE_SWIPE

    var showCreateFolderDialog by remember { mutableStateOf(false) }
    var folderBeingEdited by remember { mutableStateOf<FolderEntity?>(null) }
    var showTargetFolderSheet by remember { mutableStateOf(false) }
    var itemToMoveOrSave by remember { mutableStateOf<MediaItemEntity?>(null) }
    var viewerItem by remember { mutableStateOf<MediaItemEntity?>(null) }
    var viewerStatusMessage by remember { mutableStateOf<String?>(null) }

    val photoPickerLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickMultipleVisualMedia(50)
    ) { uris ->
        if (uris.isNotEmpty()) {
            viewModel.importFromPicker(uris)
        }
    }

    val folderPickerLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocumentTree()
    ) { treeUri ->
        if (treeUri != null) {
            viewModel.importFromSafFolder(treeUri)
        }
    }

    // Permiso de lectura de la galería. En Android 14+ el usuario puede dar solo acceso parcial
    // ("Seleccionar fotos"): entonces se explica y se ofrece ir a Ajustes, en vez de reabrir
    // el selector del sistema en cada intento.
    var showPartialAccessDialog by remember { mutableStateOf(false) }
    val galleryPermissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestMultiplePermissions()
    ) { _ ->
        when (galleryAccessLevel(context)) {
            GalleryAccess.FULL -> viewModel.importFromGallery()
            GalleryAccess.PARTIAL -> showPartialAccessDialog = true
            GalleryAccess.NONE -> viewModel.onGalleryPermissionDenied()
        }
    }
    val onPickWholeGalleryAction: () -> Unit = {
        when (galleryAccessLevel(context)) {
            GalleryAccess.FULL -> viewModel.importFromGallery()
            GalleryAccess.PARTIAL -> showPartialAccessDialog = true
            GalleryAccess.NONE -> galleryPermissionLauncher.launch(galleryReadPermissions())
        }
    }

    // Diálogo del sistema para mover o enviar a la papelera fotos de la galería
    val systemRequestLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.StartIntentSenderForResult()
    ) { result ->
        viewModel.onSystemRequestResult(result.resultCode == Activity.RESULT_OK)
    }
    val systemRequest by viewModel.systemRequest.collectAsStateWithLifecycle()
    LaunchedEffect(systemRequest) {
        systemRequest?.let {
            viewModel.onSystemRequestLaunched(it)
            systemRequestLauncher.launch(IntentSenderRequest.Builder(it.intentSender).build())
        }
    }

    // Android 13+: permiso para mostrar la notificación de progreso de la subida.
    // Se sube igual aunque lo deniegue; solo no verá la barra de progreso.
    val notificationPermissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { _ -> viewModel.uploadToDrive() }
    val startDriveUpload: () -> Unit = {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            !isGranted(context, Manifest.permission.POST_NOTIFICATIONS)
        ) {
            notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        } else {
            viewModel.uploadToDrive()
        }
    }

    LaunchedEffect(snackbarMessage, viewerItem != null) {
        val msg = snackbarMessage
        if (msg != null) {
            if (viewerItem != null) {
                viewerStatusMessage = msg
                viewModel.clearSnackbar()
                delay(2400)
                viewerStatusMessage = null
            } else {
                snackbarHostState.showSnackbar(msg)
                viewModel.clearSnackbar()
            }
        }
    }

    fun badgeCountFor(route: String): Int = when (route) {
        ROUTE_SWIPE -> uiState.queuedItems.size
        ROUTE_TRASH -> uiState.trashedItems.size
        else -> 0
    }

    fun navigateTopLevel(route: String) {
        navController.navigate(route) {
            popUpTo(ROUTE_SWIPE) { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }

    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val useNavRail = maxWidth >= 600.dp

        Scaffold(
            contentWindowInsets = WindowInsets.safeDrawing,
            containerColor = MaterialTheme.colorScheme.background,

            bottomBar = {
                if (!useNavRail && !currentRoute.startsWith("folder_detail")) {
                    NavigationBar(
                        containerColor = MaterialTheme.colorScheme.surface,
                        tonalElevation = 4.dp
                    ) {
                        TopDestinations.forEach { dest ->
                            val selected = currentRoute == dest.route
                            val badge = badgeCountFor(dest.route)
                            NavigationBarItem(
                                selected = selected,
                                onClick = { navigateTopLevel(dest.route) },
                                icon = {
                                    BadgedBox(
                                        badge = {
                                            if (badge > 0) {
                                                Badge { Text(badge.coerceAtMost(99).toString()) }
                                            }
                                        }
                                    ) {
                                        Icon(
                                            imageVector = if (selected) dest.selectedIcon else dest.unselectedIcon,
                                            contentDescription = stringResource(dest.labelRes)
                                        )
                                    }
                                },
                                label = { Text(stringResource(dest.labelRes)) },
                                modifier = Modifier.testTag(dest.testTag)
                            )
                        }
                    }
                }
            }
        ) { innerPadding ->
            Row(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
            ) {
                if (useNavRail && !currentRoute.startsWith("folder_detail")) {
                    NavigationRail(
                        containerColor = MaterialTheme.colorScheme.surface
                    ) {
                        TopDestinations.forEach { dest ->
                            val selected = currentRoute == dest.route
                            val badge = badgeCountFor(dest.route)
                            NavigationRailItem(
                                selected = selected,
                                onClick = { navigateTopLevel(dest.route) },
                                icon = {
                                    BadgedBox(
                                        badge = {
                                            if (badge > 0) {
                                                Badge { Text(badge.coerceAtMost(99).toString()) }
                                            }
                                        }
                                    ) {
                                        Icon(
                                            imageVector = if (selected) dest.selectedIcon else dest.unselectedIcon,
                                            contentDescription = stringResource(dest.labelRes)
                                        )
                                    }
                                },
                                label = { Text(stringResource(dest.labelRes)) },
                                modifier = Modifier.testTag(dest.testTag)
                            )
                        }
                    }
                }

                NavHost(
                    navController = navController,
                    startDestination = ROUTE_SWIPE,
                    modifier = Modifier.weight(1f)
                ) {
                    composable(ROUTE_SWIPE) {
                        SwipeScreen(
                            uiState = uiState,
                            loadVideoThumb = { viewModel.loadVideoThumbnail(it) },
                            onPickGalleryMedia = {
                                photoPickerLauncher.launch(
                                    PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageAndVideo)
                                )
                            },
                            onPickDeviceFolder = {
                                folderPickerLauncher.launch(null)
                            },
                            onPickWholeGallery = if (uiState.gallerySupported) onPickWholeGalleryAction else null,
                            onApplyGalleryMoves = { viewModel.applyGalleryMoves() },
                            onUploadToDrive = startDriveUpload,
                            currentTheme = currentTheme,
                            onSelectTheme = { viewModel.setTheme(it) },
                            onOpenTargetFolderPicker = {
                                showTargetFolderSheet = true
                            },
                            onOpenSendToOtherFolder = { item ->
                                itemToMoveOrSave = item
                            },
                            onSwiped = { item, direction ->
                                when (direction) {
                                    SwipeDirection.RIGHT -> viewModel.likeItem(item)
                                    SwipeDirection.LEFT -> viewModel.trashItem(item)
                                    SwipeDirection.UP -> viewModel.skipItem(item)
                                }
                            },
                            onUndo = { viewModel.undoLastAction() },
                            onRequeueSkipped = { viewModel.requeueSkipped() },
                            onClearQueue = { viewModel.clearQueue() },
                            onOpenViewer = { viewerItem = it }
                        )
                    }

                    composable(ROUTE_FOLDERS) {
                        FoldersScreen(
                            folders = uiState.folders,
                            activeFolderId = uiState.activeFolder?.id,
                            onOpenFolder = { folderId ->
                                navController.navigate("folder_detail/$folderId")
                            },
                            onSetActiveFolder = { folderId ->
                                viewModel.selectActiveFolder(folderId)
                            },
                            onRequestCreateFolder = {
                                showCreateFolderDialog = true
                            }
                        )
                    }

                    composable(
                        route = ROUTE_FOLDER_DETAIL,
                        arguments = listOf(navArgument("folderId") { type = NavType.LongType })
                    ) { backStack ->
                        val folderId = backStack.arguments?.getLong("folderId") ?: return@composable
                        val folder = uiState.folders.firstOrNull { it.folder.id == folderId }?.folder
                        val items by remember(folderId) {
                            viewModel.observeFolderItems(folderId)
                        }.collectAsStateWithLifecycle(initialValue = emptyList())

                        LaunchedEffect(uiState.folders, folder) {
                            if (uiState.folders.isNotEmpty() && folder == null) {
                                navController.popBackStack()
                            }
                        }

                        if (folder != null) {
                            FolderDetailScreen(
                                folder = folder,
                                items = items,
                                // La carpeta Drive se recrearía al reiniciar: no se ofrece borrarla
                                canDeleteFolder = uiState.folders.size > 1 && !folder.isDriveSync,
                                loadVideoThumb = { viewModel.loadVideoThumbnail(it) },
                                onBack = { navController.popBackStack() },
                                onOpenViewer = { viewerItem = it },
                                onExportAllToGallery = { list ->
                                    viewModel.exportAllFolderItems(folder.name, list)
                                },
                                onEditFolder = { folderBeingEdited = folder },
                                onLinkSafFolder = { uri ->
                                    viewModel.linkFolderToSaf(folder.id, uri)
                                },
                                onDeleteFolder = {
                                    viewModel.deleteFolder(folder)
                                    navController.popBackStack()
                                },
                                driveState = uiState.drive,
                                onUploadToDrive = startDriveUpload
                            )
                        }
                    }

                    composable(ROUTE_TRASH) {
                        TrashScreen(
                            trashedItems = uiState.trashedItems,
                            loadVideoThumb = { viewModel.loadVideoThumbnail(it) },
                            onRestore = { viewModel.restoreFromTrash(it) },
                            onDeleteForever = { viewModel.permanentlyDelete(it) },
                            onEmptyTrash = { viewModel.emptyTrash() },
                            onOpenViewer = { viewerItem = it }
                        )
                    }
                }
            }
        }

        // Avisos arriba, bajo la barra de estado: abajo tapaban los botones de deslizar
        SnackbarHost(
            hostState = snackbarHostState,
            modifier = Modifier
                .align(Alignment.TopCenter)
                .windowInsetsPadding(WindowInsets.statusBars)
                .padding(horizontal = 12.dp, vertical = 8.dp)
        )
    }

    if (showPartialAccessDialog) {
        AlertDialog(
            onDismissRequest = { showPartialAccessDialog = false },
            title = { Text("Acceso a todas las fotos") },
            text = {
                Text(
                    "Ahora solo puedes ver las fotos que elegiste. Para deslizar toda la galería, " +
                        "en Ajustes ve a Permisos › Fotos y vídeos y elige \"Permitir siempre todas\"."
                )
            },
            confirmButton = {
                Button(
                    onClick = {
                        showPartialAccessDialog = false
                        openAppSettings(context)
                    },
                    modifier = Modifier.testTag("partial_access_open_settings")
                ) { Text("Abrir Ajustes") }
            },
            dismissButton = {
                TextButton(onClick = {
                    showPartialAccessDialog = false
                    viewModel.importFromGallery()
                }) { Text("Usar solo las elegidas") }
            }
        )
    }

    if (showCreateFolderDialog) {
        CreateFolderDialog(
            onDismiss = { showCreateFolderDialog = false },
            onConfirm = { name, iconKey, colorHex, safTreeUri, _ ->
                showCreateFolderDialog = false
                viewModel.createFolder(name, iconKey, colorHex, safTreeUri)
            }
        )
    }

    val editingFolder = folderBeingEdited
    if (editingFolder != null) {
        CreateFolderDialog(
            initialFolder = editingFolder,
            onDismiss = { folderBeingEdited = null },
            onConfirm = { name, iconKey, colorHex, safTreeUri, keepExistingSaf ->
                folderBeingEdited = null
                viewModel.updateFolder(
                    folderId = editingFolder.id,
                    name = name,
                    iconKey = iconKey,
                    colorHex = colorHex,
                    safTreeUri = safTreeUri,
                    keepExistingSafIfNull = keepExistingSaf
                )
            }
        )
    }

    if (showTargetFolderSheet) {
        FolderPickerBottomSheet(
            title = "Carpeta donde guardar likes",
            folders = uiState.folders,
            selectedFolderId = uiState.activeFolder?.id,
            onSelectFolder = { folderId ->
                viewModel.selectActiveFolder(folderId)
            },
            onRequestCreateFolder = {
                showCreateFolderDialog = true
            },
            onDismiss = { showTargetFolderSheet = false }
        )
    }

    val pendingMoveItem = itemToMoveOrSave
    if (pendingMoveItem != null) {
        FolderPickerBottomSheet(
            title = "Guardar en carpeta",
            folders = uiState.folders,
            selectedFolderId = pendingMoveItem.folderId ?: uiState.activeFolder?.id,
            onSelectFolder = { folderId ->
                viewModel.moveItemToFolder(pendingMoveItem, folderId)
                itemToMoveOrSave = null
            },
            onRequestCreateFolder = {
                itemToMoveOrSave = null
                showCreateFolderDialog = true
            },
            onDismiss = { itemToMoveOrSave = null }
        )
    }

    val activeViewer = viewerItem
    if (activeViewer != null) {
        val folderName = uiState.folders.firstOrNull { it.folder.id == activeViewer.folderId }?.folder?.name
            ?: uiState.activeFolder?.name
            ?: "General"

        MediaViewerDialog(
            item = activeViewer,
            statusMessage = viewerStatusMessage,
            loadVideoThumb = { viewModel.loadVideoThumbnail(it) },
            onDismiss = {
                viewerItem = null
                viewerStatusMessage = null
            },
            onMoveToFolder = {
                viewerItem = null
                viewerStatusMessage = null
                itemToMoveOrSave = activeViewer
            },
            onExportToGallery = {
                viewModel.exportItemToGallery(activeViewer, folderName)
            },
            onShare = {
                viewModel.shareItem(context, activeViewer)
            },
            onRestore = {
                viewerItem = null
                viewerStatusMessage = null
                viewModel.restoreFromTrash(activeViewer)
            },
            onDelete = {
                viewerItem = null
                viewerStatusMessage = null
                if (activeViewer.status == MediaStatus.TRASHED) {
                    viewModel.permanentlyDelete(activeViewer)
                } else {
                    viewModel.trashItem(activeViewer)
                }
            }
        )
    }
}
