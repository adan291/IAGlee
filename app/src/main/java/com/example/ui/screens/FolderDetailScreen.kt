package com.example.ui.screens

import android.graphics.Bitmap
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.material.icons.rounded.Download
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.Link
import androidx.compose.material.icons.rounded.LinkOff
import androidx.compose.material.icons.rounded.MoreVert
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.example.R
import com.example.data.local.FolderEntity
import com.example.data.local.MediaItemEntity
import com.example.data.local.MediaKind
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.rounded.CloudDone
import androidx.compose.material.icons.rounded.CloudUpload
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material3.LinearProgressIndicator
import com.example.ui.DriveSyncUi
import com.example.ui.components.MediaThumbnail
import com.example.ui.components.folderIconForKey

private enum class FolderFilter(val label: String) {
    ALL("Todos"),
    IMAGES("Fotos"),
    VIDEOS("Videos"),
    OTHER("Otros")
}

@Composable
fun FolderDetailScreen(
    folder: FolderEntity,
    items: List<MediaItemEntity>,
    canDeleteFolder: Boolean,
    loadVideoThumb: suspend (String) -> Bitmap?,
    onBack: () -> Unit,
    onOpenViewer: (MediaItemEntity) -> Unit,
    onExportAllToGallery: (List<MediaItemEntity>) -> Unit,
    onEditFolder: () -> Unit,
    onLinkSafFolder: (android.net.Uri?) -> Unit,
    onDeleteFolder: () -> Unit,
    modifier: Modifier = Modifier,
    driveState: DriveSyncUi = DriveSyncUi(),
    onUploadToDrive: () -> Unit = {}
) {
    var selectedFilter by remember { mutableStateOf(FolderFilter.ALL) }
    var showMenu by remember { mutableStateOf(false) }
    var showDeleteConfirm by remember { mutableStateOf(false) }

    val safLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocumentTree()
    ) { uri ->
        if (uri != null) {
            onLinkSafFolder(uri)
        }
    }

    val filteredItems = remember(items, selectedFilter) {
        when (selectedFilter) {
            FolderFilter.ALL -> items
            FolderFilter.IMAGES -> items.filter { it.mediaKind == MediaKind.IMAGE }
            FolderFilter.VIDEOS -> items.filter { it.mediaKind == MediaKind.VIDEO }
            FolderFilter.OTHER -> items.filter { it.mediaKind == MediaKind.OTHER }
        }
    }

    val accent = Color(folder.colorHex)

    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp)
    ) {
        Spacer(modifier = Modifier.height(6.dp))

        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth()
        ) {
            IconButton(
                onClick = onBack,
                modifier = Modifier
                    .size(48.dp)
                    .testTag("folder_detail_back_button")
            ) {
                Icon(
                    imageVector = Icons.AutoMirrored.Rounded.ArrowBack,
                    contentDescription = "Volver"
                )
            }

            Spacer(modifier = Modifier.width(4.dp))

            Surface(
                shape = RoundedCornerShape(12.dp),
                color = accent.copy(alpha = 0.2f),
                modifier = Modifier.size(40.dp)
            ) {
                Box(contentAlignment = Alignment.Center) {
                    Icon(
                        imageVector = folderIconForKey(folder.iconKey),
                        contentDescription = null,
                        tint = accent,
                        modifier = Modifier.size(22.dp)
                    )
                }
            }

            Spacer(modifier = Modifier.width(12.dp))

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = folder.name,
                    style = MaterialTheme.typography.titleLarge,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                val subtitle = buildString {
                    append("${items.size} elemento(s)")
                    if (folder.safDisplayName != null) {
                        append(" · ${folder.safDisplayName}")
                    }
                }
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }

            Box {
                IconButton(
                    onClick = { showMenu = true },
                    modifier = Modifier
                        .size(48.dp)
                        .testTag("folder_detail_menu_button")
                ) {
                    Icon(
                        imageVector = Icons.Rounded.MoreVert,
                        contentDescription = "Opciones de carpeta"
                    )
                }

                DropdownMenu(
                    expanded = showMenu,
                    onDismissRequest = { showMenu = false }
                ) {
                    DropdownMenuItem(
                        text = { Text("Editar carpeta") },
                        leadingIcon = { Icon(Icons.Rounded.Edit, contentDescription = null) },
                        onClick = {
                            showMenu = false
                            onEditFolder()
                        }
                    )
                    DropdownMenuItem(
                        text = { Text(stringResource(R.string.action_export_gallery)) },
                        leadingIcon = { Icon(Icons.Rounded.Download, contentDescription = null) },
                        enabled = items.isNotEmpty(),
                        onClick = {
                            showMenu = false
                            onExportAllToGallery(items)
                        }
                    )
                    if (folder.safTreeUri == null) {
                        DropdownMenuItem(
                            text = { Text(stringResource(R.string.folder_link_device)) },
                            leadingIcon = { Icon(Icons.Rounded.Link, contentDescription = null) },
                            onClick = {
                                showMenu = false
                                safLauncher.launch(null)
                            }
                        )
                    } else {
                        DropdownMenuItem(
                            text = { Text(stringResource(R.string.folder_unlink_device)) },
                            leadingIcon = { Icon(Icons.Rounded.LinkOff, contentDescription = null) },
                            onClick = {
                                showMenu = false
                                onLinkSafFolder(null)
                            }
                        )
                    }
                    if (canDeleteFolder) {
                        DropdownMenuItem(
                            text = {
                                Text(
                                    text = "Eliminar carpeta",
                                    color = MaterialTheme.colorScheme.error
                                )
                            },
                            leadingIcon = {
                                Icon(
                                    Icons.Rounded.DeleteOutline,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.error
                                )
                            },
                            onClick = {
                                showMenu = false
                                showDeleteConfirm = true
                            }
                        )
                    }
                }
            }
        }

        if (folder.isDriveSync) {
            Spacer(modifier = Modifier.height(8.dp))
            DriveFolderPanel(
                total = items.size,
                uploaded = items.count { it.driveFileId != null },
                drive = driveState,
                onUpload = onUploadToDrive
            )
        }

        Spacer(modifier = Modifier.height(8.dp))

        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
        ) {
            FolderFilter.entries.forEach { filter ->
                FilterChip(
                    selected = selectedFilter == filter,
                    onClick = { selectedFilter = filter },
                    label = { Text(filter.label) },
                    modifier = Modifier.testTag("folder_filter_${filter.name.lowercase()}")
                )
            }
        }

        Spacer(modifier = Modifier.height(10.dp))

        if (filteredItems.isEmpty()) {
            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
            ) {
                Surface(
                    shape = RoundedCornerShape(24.dp),
                    color = MaterialTheme.colorScheme.surfaceContainerLow,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f)),
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = 16.dp)
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        modifier = Modifier.padding(24.dp)
                    ) {
                        Image(
                            painter = painterResource(id = R.drawable.img_empty_folder),
                            contentDescription = null,
                            contentScale = ContentScale.Crop,
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(160.dp)
                                .clip(RoundedCornerShape(18.dp))
                        )
                        Spacer(modifier = Modifier.height(16.dp))
                        Text(
                            text = stringResource(R.string.folder_empty_title),
                            style = MaterialTheme.typography.titleLarge,
                            textAlign = TextAlign.Center
                        )
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(
                            text = stringResource(R.string.folder_empty_subtitle),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            textAlign = TextAlign.Center
                        )
                    }
                }
            }
        } else {
            LazyVerticalGrid(
                columns = GridCells.Adaptive(minSize = 112.dp),
                contentPadding = PaddingValues(bottom = 24.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.weight(1f)
            ) {
                items(filteredItems, key = { it.id }) { item ->
                    Surface(
                        shape = RoundedCornerShape(16.dp),
                        color = MaterialTheme.colorScheme.surfaceContainerHigh,
                        modifier = Modifier
                            .aspectRatio(0.85f)
                            .clip(RoundedCornerShape(16.dp))
                            .clickable { onOpenViewer(item) }
                            .testTag("folder_item_${item.id}")
                    ) {
                        Box {
                            MediaThumbnail(
                                item = item,
                                loadVideoThumb = loadVideoThumb,
                                modifier = Modifier.fillMaxSize()
                            )
                            if (folder.isDriveSync) {
                                // Marca por foto: nube verde = ya en Drive, reloj = pendiente
                                val uploaded = item.driveFileId != null
                                Surface(
                                    shape = CircleShape,
                                    color = if (uploaded) Color(0xFF1E8E3E) else Color.Black.copy(alpha = 0.55f),
                                    modifier = Modifier
                                        .align(Alignment.BottomEnd)
                                        .padding(6.dp)
                                        .size(24.dp)
                                ) {
                                    Box(contentAlignment = Alignment.Center) {
                                        Icon(
                                            imageVector = if (uploaded) Icons.Rounded.CloudDone else Icons.Rounded.Schedule,
                                            contentDescription = if (uploaded) "Subida a Drive" else "Pendiente de subir",
                                            tint = Color.White,
                                            modifier = Modifier.size(15.dp)
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    if (showDeleteConfirm) {
        AlertDialog(
            onDismissRequest = { showDeleteConfirm = false },
            title = { Text("¿Eliminar \"${folder.name}\"?") },
            text = { Text("Se borrarán las copias guardadas dentro de esta carpeta en SwipeFolio.") },
            confirmButton = {
                Button(
                    onClick = {
                        showDeleteConfirm = false
                        onDeleteFolder()
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
                ) {
                    Text(stringResource(R.string.action_delete_forever))
                }
            },
            dismissButton = {
                TextButton(onClick = { showDeleteConfirm = false }) {
                    Text(stringResource(R.string.action_cancel))
                }
            }
        )
    }
}


/** Estado y acción de subida de la carpeta Drive: siempre se puede volver a subir lo pendiente. */
@Composable
private fun DriveFolderPanel(
    total: Int,
    uploaded: Int,
    drive: DriveSyncUi,
    onUpload: () -> Unit
) {
    val pending = total - uploaded
    val accent = Color(0xFF4285F4)
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = accent.copy(alpha = 0.12f),
        border = BorderStroke(1.dp, accent.copy(alpha = 0.4f)),
        modifier = Modifier
            .fillMaxWidth()
            .testTag("drive_folder_panel")
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Text(
                text = when {
                    drive.uploading && drive.total > 0 -> "Subiendo ${drive.done} de ${drive.total}…"
                    drive.uploading -> "Preparando subida…"
                    pending == 0 && total > 0 -> "Todo subido a Drive ($uploaded)"
                    drive.needsAuth -> "Hay que volver a dar acceso a Google Drive"
                    drive.error != null -> "$pending sin subir. La subida se detuvo."
                    else -> "$uploaded subidas · $pending pendientes"
                },
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.onSurface
            )
            Text(
                text = "Puedes seguir usando la app: la subida va en segundo plano.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            if (total > 0) {
                Spacer(modifier = Modifier.height(10.dp))
                LinearProgressIndicator(
                    progress = { (uploaded.toFloat() / total).coerceIn(0f, 1f) },
                    color = accent,
                    modifier = Modifier.fillMaxWidth()
                )
            }
            if (pending > 0) {
                Spacer(modifier = Modifier.height(10.dp))
                Button(
                    onClick = onUpload,
                    enabled = !drive.uploading,
                    colors = ButtonDefaults.buttonColors(containerColor = accent),
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("drive_folder_upload_button")
                ) {
                    Icon(Icons.Rounded.CloudUpload, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(
                        when {
                            drive.uploading -> "Subiendo…"
                            drive.error != null || uploaded > 0 -> "Reanudar subida ($pending)"
                            else -> "Subir a Drive ($pending)"
                        }
                    )
                }
            }
        }
    }
}