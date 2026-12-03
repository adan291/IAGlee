package com.example.ui.screens

import android.graphics.Bitmap
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.DriveFileMove
import androidx.compose.material.icons.automirrored.rounded.Undo
import androidx.compose.material.icons.rounded.AddPhotoAlternate
import androidx.compose.foundation.border
import androidx.compose.material.icons.rounded.ClearAll
import androidx.compose.material.icons.rounded.Collections
import androidx.compose.material.icons.rounded.Palette
import com.example.ui.theme.AppTheme
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.CreateNewFolder
import androidx.compose.material.icons.rounded.ExpandMore
import androidx.compose.material.icons.rounded.Favorite
import androidx.compose.material.icons.rounded.FolderOpen
import androidx.compose.material.icons.rounded.PhotoLibrary
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.SkipNext
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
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
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.example.R
import com.example.data.local.MediaItemEntity
import com.example.ui.SwipeFolioUiState
import com.example.ui.components.ProgrammaticSwipeRequest
import com.example.ui.components.SwipeDeckStack
import com.example.ui.components.SwipeDirection
import com.example.ui.components.folderIconForKey
import com.example.ui.theme.CrimsonDanger
import com.example.ui.theme.ElectricMint
import com.example.ui.theme.WarmAmber

@Composable
fun SwipeScreen(
    uiState: SwipeFolioUiState,
    loadVideoThumb: suspend (String) -> Bitmap?,
    onPickGalleryMedia: () -> Unit,
    onPickDeviceFolder: () -> Unit,
    onOpenTargetFolderPicker: () -> Unit,
    onOpenSendToOtherFolder: (MediaItemEntity) -> Unit,
    onSwiped: (MediaItemEntity, SwipeDirection) -> Unit,
    onUndo: () -> Unit,
    onRequeueSkipped: () -> Unit,
    onClearQueue: () -> Unit,
    onOpenViewer: (MediaItemEntity) -> Unit,
    modifier: Modifier = Modifier,
    /** null si el dispositivo no permite trabajar con la galería real (Android < 11). */
    onPickWholeGallery: (() -> Unit)? = null,
    onApplyGalleryMoves: () -> Unit = {},
    onUploadToDrive: () -> Unit = {},
    currentTheme: AppTheme = AppTheme.SYSTEM,
    onSelectTheme: (AppTheme) -> Unit = {}
) {
    var programmaticSwipe by remember { mutableStateOf<ProgrammaticSwipeRequest?>(null) }
    var showThemeMenu by remember { mutableStateOf(false) }
    var showAddMenu by remember { mutableStateOf(false) }
    var showClearQueueConfirm by remember { mutableStateOf(false) }

    val activeFolder = uiState.activeFolder
    val activeAccent = activeFolder?.let { Color(it.colorHex) } ?: MaterialTheme.colorScheme.primary
    val topItem = uiState.queuedItems.firstOrNull()
    val swipeControlsEnabled = programmaticSwipe == null

    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp)
    ) {
        Spacer(modifier = Modifier.height(8.dp))

        // Top Header: Brand + Add Menu
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
            modifier = Modifier
                .fillMaxWidth()
                .widthIn(max = 600.dp)
        ) {
            Column {
                Text(
                    text = stringResource(R.string.deck_title),
                    style = MaterialTheme.typography.headlineMedium,
                    color = MaterialTheme.colorScheme.onBackground
                )
                val statusSubtitle = if (uiState.queuedItems.isNotEmpty()) {
                    "Quedan ${uiState.queuedItems.size} por revisar"
                } else {
                    "Organiza con un gesto"
                }
                Text(
                    text = statusSubtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Row(verticalAlignment = Alignment.CenterVertically) {
            Box {
                IconButton(
                    onClick = { showThemeMenu = true },
                    modifier = Modifier.testTag("theme_button")
                ) {
                    Icon(
                        imageVector = Icons.Rounded.Palette,
                        contentDescription = "Cambiar tema",
                        tint = MaterialTheme.colorScheme.primary
                    )
                }
                DropdownMenu(expanded = showThemeMenu, onDismissRequest = { showThemeMenu = false }) {
                    AppTheme.entries.forEach { theme ->
                        DropdownMenuItem(
                            text = { Text(theme.label) },
                            leadingIcon = {
                                Box(
                                    modifier = Modifier
                                        .size(22.dp)
                                        .clip(CircleShape)
                                        .background(theme.preview)
                                        .border(
                                            width = if (theme == currentTheme) 3.dp else 1.dp,
                                            color = if (theme == currentTheme) MaterialTheme.colorScheme.primary
                                            else MaterialTheme.colorScheme.outline,
                                            shape = CircleShape
                                        )
                                )
                            },
                            onClick = {
                                showThemeMenu = false
                                onSelectTheme(theme)
                            },
                            modifier = Modifier.testTag("theme_${theme.name}")
                        )
                    }
                }
            }
            Box {
                Surface(
                    shape = RoundedCornerShape(50),
                    color = MaterialTheme.colorScheme.surfaceContainerHigh,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f)),
                    modifier = Modifier
                        .heightIn(min = 48.dp)
                        .clip(RoundedCornerShape(50))
                        .clickable { showAddMenu = true }
                        .testTag("swipe_add_media_button")
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp)
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.AddPhotoAlternate,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(20.dp)
                        )
                        Spacer(modifier = Modifier.width(6.dp))
                        Text(
                            text = stringResource(R.string.deck_add_more),
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                    }
                }

                DropdownMenu(
                    expanded = showAddMenu,
                    onDismissRequest = { showAddMenu = false }
                ) {
                    if (onPickWholeGallery != null) {
                        DropdownMenuItem(
                            text = {
                                Column {
                                    Text(stringResource(R.string.deck_pick_whole_gallery))
                                    Text(
                                        stringResource(R.string.deck_pick_whole_gallery_hint),
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            },
                            leadingIcon = { Icon(Icons.Rounded.Collections, contentDescription = null) },
                            onClick = {
                                showAddMenu = false
                                onPickWholeGallery()
                            },
                            modifier = Modifier.testTag("menu_pick_whole_gallery")
                        )
                    }
                    DropdownMenuItem(
                        text = { Text(stringResource(R.string.deck_pick_media)) },
                        leadingIcon = {
                            Icon(Icons.Rounded.PhotoLibrary, contentDescription = null)
                        },
                        onClick = {
                            showAddMenu = false
                            onPickGalleryMedia()
                        },
                        modifier = Modifier.testTag("menu_pick_gallery")
                    )
                    DropdownMenuItem(
                        text = { Text(stringResource(R.string.deck_pick_folder)) },
                        leadingIcon = {
                            Icon(Icons.Rounded.FolderOpen, contentDescription = null)
                        },
                        onClick = {
                            showAddMenu = false
                            onPickDeviceFolder()
                        },
                        modifier = Modifier.testTag("menu_pick_folder")
                    )
                    if (uiState.queuedItems.isNotEmpty()) {
                        DropdownMenuItem(
                            text = {
                                Text(
                                    text = "Vaciar cola actual",
                                    color = MaterialTheme.colorScheme.error
                                )
                            },
                            leadingIcon = {
                                Icon(
                                    Icons.Rounded.ClearAll,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.error
                                )
                            },
                            onClick = {
                                showAddMenu = false
                                showClearQueueConfirm = true
                            },
                            modifier = Modifier.testTag("menu_clear_queue")
                        )
                    }
                }
            }
            }
        }

        Spacer(modifier = Modifier.height(10.dp))

        // Destination Folder Selector Pill
        Surface(
            shape = RoundedCornerShape(50),
            color = activeAccent.copy(alpha = 0.14f),
            border = BorderStroke(1.dp, activeAccent.copy(alpha = 0.45f)),
            modifier = Modifier
                .widthIn(max = 600.dp)
                .heightIn(min = 48.dp)
                .clip(RoundedCornerShape(50))
                .clickable(onClick = onOpenTargetFolderPicker)
                .testTag("target_folder_pill")
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.Center,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp)
            ) {
                Icon(
                    imageVector = activeFolder?.let { folderIconForKey(it.iconKey) }
                        ?: Icons.Rounded.CreateNewFolder,
                    contentDescription = null,
                    tint = activeAccent,
                    modifier = Modifier.size(18.dp)
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = "${stringResource(R.string.deck_saving_in)}: ",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = activeFolder?.name ?: "Seleccionar carpeta",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(modifier = Modifier.width(4.dp))
                Icon(
                    imageVector = Icons.Rounded.ExpandMore,
                    contentDescription = "Cambiar carpeta",
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.size(18.dp)
                )
            }
        }

        if (uiState.pendingGalleryMoveCount > 0) {
            Spacer(modifier = Modifier.height(10.dp))
            ActionBanner(
                text = stringResource(R.string.gallery_pending_moves, uiState.pendingGalleryMoveCount),
                actionLabel = stringResource(if (uiState.isApplyingGallery) R.string.gallery_applying else R.string.gallery_apply),
                actionEnabled = !uiState.isApplyingGallery,
                onAction = onApplyGalleryMoves,
                testTag = "pending_gallery_banner",
                modifier = Modifier.widthIn(max = 600.dp)
            )
        }

        val drive = uiState.drive
        if (drive.pending > 0 || drive.uploading) {
            Spacer(modifier = Modifier.height(8.dp))
            val text = when {
                drive.uploading && drive.total > 0 -> stringResource(R.string.drive_uploading_progress, drive.done, drive.total)
                drive.uploading -> stringResource(R.string.drive_uploading)
                drive.needsAuth -> stringResource(R.string.drive_needs_auth)
                drive.error != null -> stringResource(R.string.drive_failed, drive.pending)
                else -> stringResource(R.string.drive_pending, drive.pending)
            }
            ActionBanner(
                text = text,
                actionLabel = stringResource(if (drive.error != null) R.string.drive_retry else R.string.drive_upload),
                actionEnabled = !drive.uploading,
                onAction = onUploadToDrive,
                testTag = "drive_banner",
                accent = Color(0xFF4285F4),
                modifier = Modifier.widthIn(max = 600.dp)
            )
        }

        Spacer(modifier = Modifier.height(14.dp))

        // Main Deck or Empty State
        if (uiState.isImporting) {
            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    CircularProgressIndicator(color = MaterialTheme.colorScheme.primary)
                    Spacer(modifier = Modifier.height(14.dp))
                    Text(
                        text = "Cargando fotos y videos…",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        } else if (uiState.queuedItems.isNotEmpty() && topItem != null) {
            SwipeDeckStack(
                items = uiState.queuedItems,
                activeFolderName = activeFolder?.name ?: "Carpeta",
                programmaticSwipe = programmaticSwipe,
                loadVideoThumb = loadVideoThumb,
                onSwiped = { item, dir ->
                    if (programmaticSwipe?.itemId == item.id) {
                        programmaticSwipe = null
                    }
                    onSwiped(item, dir)
                },
                onCardTapped = onOpenViewer,
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
                    .widthIn(max = 500.dp)
                    .padding(bottom = 12.dp)
            )

            // Tactile Action Dock
            Row(
                horizontalArrangement = Arrangement.SpaceEvenly,
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier
                    .fillMaxWidth()
                    .widthIn(max = 460.dp)
                    .padding(bottom = 12.dp)
            ) {
                DeckActionCircle(
                    icon = Icons.AutoMirrored.Rounded.Undo,
                    contentDescription = stringResource(R.string.action_undo),
                    tint = if (uiState.canUndo) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.35f),
                    containerColor = MaterialTheme.colorScheme.surfaceContainerHigh,
                    size = 48.dp,
                    enabled = uiState.canUndo && swipeControlsEnabled,
                    testTag = "deck_undo_button",
                    onClick = onUndo
                )

                DeckActionCircle(
                    icon = Icons.Rounded.Close,
                    contentDescription = stringResource(R.string.action_trash),
                    tint = CrimsonDanger,
                    containerColor = CrimsonDanger.copy(alpha = 0.14f),
                    borderColor = CrimsonDanger.copy(alpha = 0.4f),
                    size = 62.dp,
                    iconSize = 30.dp,
                    enabled = swipeControlsEnabled,
                    testTag = "deck_trash_button",
                    onClick = {
                        programmaticSwipe = ProgrammaticSwipeRequest(topItem.id, SwipeDirection.LEFT)
                    }
                )

                DeckActionCircle(
                    icon = Icons.Rounded.SkipNext,
                    contentDescription = stringResource(R.string.action_skip),
                    tint = WarmAmber,
                    containerColor = WarmAmber.copy(alpha = 0.14f),
                    size = 48.dp,
                    enabled = swipeControlsEnabled,
                    testTag = "deck_skip_button",
                    onClick = {
                        programmaticSwipe = ProgrammaticSwipeRequest(topItem.id, SwipeDirection.UP)
                    }
                )

                DeckActionCircle(
                    icon = Icons.Rounded.Favorite,
                    contentDescription = stringResource(R.string.action_like),
                    tint = ElectricMint,
                    containerColor = ElectricMint.copy(alpha = 0.16f),
                    borderColor = ElectricMint.copy(alpha = 0.45f),
                    size = 62.dp,
                    iconSize = 30.dp,
                    enabled = swipeControlsEnabled,
                    testTag = "deck_like_button",
                    onClick = {
                        programmaticSwipe = ProgrammaticSwipeRequest(topItem.id, SwipeDirection.RIGHT)
                    }
                )

                DeckActionCircle(
                    icon = Icons.AutoMirrored.Rounded.DriveFileMove,
                    contentDescription = stringResource(R.string.action_choose_folder),
                    tint = MaterialTheme.colorScheme.primary,
                    containerColor = MaterialTheme.colorScheme.surfaceContainerHigh,
                    size = 48.dp,
                    enabled = swipeControlsEnabled,
                    testTag = "deck_other_folder_button",
                    onClick = { onOpenSendToOtherFolder(topItem) }
                )
            }
        } else {
            // Empty / Done State
            EmptyDeckState(
                hasSkipped = uiState.skippedCount > 0,
                skippedCount = uiState.skippedCount,
                hasHistory = uiState.folders.any { it.itemCount > 0 } || uiState.trashedItems.isNotEmpty(),
                onPickGalleryMedia = onPickGalleryMedia,
                onPickDeviceFolder = onPickDeviceFolder,
                onRequeueSkipped = onRequeueSkipped,
                onPickWholeGallery = onPickWholeGallery,
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
                    .widthIn(max = 520.dp)
            )
        }
    }

    if (showClearQueueConfirm) {
        AlertDialog(
            onDismissRequest = { showClearQueueConfirm = false },
            title = { Text("¿Vaciar cola actual?") },
            text = { Text("Se quitarán de la cola los elementos pendientes sin borrar tus archivos originales.") },
            confirmButton = {
                Button(
                    onClick = {
                        showClearQueueConfirm = false
                        onClearQueue()
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
                ) {
                    Text("Vaciar cola")
                }
            },
            dismissButton = {
                TextButton(onClick = { showClearQueueConfirm = false }) {
                    Text(stringResource(R.string.action_cancel))
                }
            }
        )
    }
}

@Composable
private fun ActionBanner(
    text: String,
    actionLabel: String,
    actionEnabled: Boolean,
    onAction: () -> Unit,
    testTag: String,
    modifier: Modifier = Modifier,
    accent: Color = MaterialTheme.colorScheme.primary
) {
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = accent.copy(alpha = 0.12f),
        border = BorderStroke(1.dp, accent.copy(alpha = 0.4f)),
        modifier = modifier
            .fillMaxWidth()
            .testTag(testTag)
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.padding(start = 14.dp, end = 6.dp, top = 6.dp, bottom = 6.dp)
        ) {
            Text(
                text = text,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.weight(1f)
            )
            TextButton(
                onClick = onAction,
                enabled = actionEnabled,
                modifier = Modifier.testTag("${testTag}_action")
            ) {
                Text(actionLabel)
            }
        }
    }
}

@Composable
private fun DeckActionCircle(
    icon: ImageVector,
    contentDescription: String,
    tint: Color,
    containerColor: Color,
    size: Dp,
    enabled: Boolean,
    testTag: String,
    onClick: () -> Unit,
    iconSize: Dp = 24.dp,
    borderColor: Color? = null
) {
    Surface(
        shape = CircleShape,
        color = containerColor,
        border = borderColor?.let { BorderStroke(1.5.dp, it) },
        shadowElevation = if (enabled && size > 50.dp) 6.dp else 0.dp,
        modifier = Modifier.size(size)
    ) {
        IconButton(
            onClick = onClick,
            enabled = enabled,
            modifier = Modifier
                .fillMaxSize()
                .testTag(testTag)
        ) {
            Icon(
                imageVector = icon,
                contentDescription = contentDescription,
                tint = tint,
                modifier = Modifier.size(iconSize)
            )
        }
    }
}

@Composable
private fun EmptyDeckState(
    hasSkipped: Boolean,
    skippedCount: Int,
    hasHistory: Boolean,
    onPickGalleryMedia: () -> Unit,
    onPickDeviceFolder: () -> Unit,
    onRequeueSkipped: () -> Unit,
    modifier: Modifier = Modifier,
    onPickWholeGallery: (() -> Unit)? = null
) {
    Box(
        contentAlignment = Alignment.Center,
        modifier = modifier
            .verticalScroll(rememberScrollState())
            .padding(vertical = 8.dp)
    ) {
        Surface(
            shape = RoundedCornerShape(28.dp),
            color = MaterialTheme.colorScheme.surfaceContainerLow,
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.45f)),
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                modifier = Modifier.padding(20.dp)
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(150.dp)
                        .clip(RoundedCornerShape(20.dp))
                ) {
                    Image(
                        painter = painterResource(id = R.drawable.img_empty_deck),
                        contentDescription = null,
                        contentScale = ContentScale.Crop,
                        modifier = Modifier.fillMaxSize()
                    )
                    Box(
                        modifier = Modifier
                            .fillMaxSize()
                            .background(
                                Brush.verticalGradient(
                                    listOf(Color.Transparent, Color.Black.copy(alpha = 0.35f))
                                )
                            )
                    )
                }

                Spacer(modifier = Modifier.height(20.dp))

                Text(
                    text = stringResource(
                        if (hasHistory) R.string.deck_done_title else R.string.deck_empty_title
                    ),
                    style = MaterialTheme.typography.headlineSmall,
                    textAlign = TextAlign.Center
                )

                Spacer(modifier = Modifier.height(8.dp))

                Text(
                    text = stringResource(
                        if (hasHistory) R.string.deck_done_subtitle else R.string.deck_empty_subtitle
                    ),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = TextAlign.Center
                )

                Spacer(modifier = Modifier.height(22.dp))

                if (onPickWholeGallery != null) {
                    // Opción recomendada: trabaja con los originales, sin duplicar espacio
                    Button(
                        onClick = onPickWholeGallery,
                        shape = RoundedCornerShape(16.dp),
                        contentPadding = PaddingValues(vertical = 14.dp, horizontal = 20.dp),
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 52.dp)
                            .testTag("empty_pick_whole_gallery_button")
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.Collections,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp)
                        )
                        Spacer(modifier = Modifier.width(10.dp))
                        Text(
                            text = stringResource(R.string.deck_pick_whole_gallery),
                            style = MaterialTheme.typography.labelLarge
                        )
                    }
                    Spacer(modifier = Modifier.height(10.dp))
                }

                val pickButtonModifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 52.dp)
                    .testTag("empty_pick_gallery_button")
                if (onPickWholeGallery != null) {
                    OutlinedButton(
                        onClick = onPickGalleryMedia,
                        shape = RoundedCornerShape(16.dp),
                        contentPadding = PaddingValues(vertical = 14.dp, horizontal = 20.dp),
                        colors = ButtonDefaults.outlinedButtonColors(
                            contentColor = MaterialTheme.colorScheme.onSurface
                        ),
                        modifier = pickButtonModifier
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.PhotoLibrary,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp)
                        )
                        Spacer(modifier = Modifier.width(10.dp))
                        Text(
                            text = stringResource(R.string.deck_pick_media),
                            style = MaterialTheme.typography.labelLarge
                        )
                    }
                } else Button(
                    onClick = onPickGalleryMedia,
                    shape = RoundedCornerShape(16.dp),
                    contentPadding = PaddingValues(vertical = 14.dp, horizontal = 20.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = 52.dp)
                        .testTag("empty_pick_gallery_button")
                ) {
                    Icon(
                        imageVector = Icons.Rounded.PhotoLibrary,
                        contentDescription = null,
                        modifier = Modifier.size(20.dp)
                    )
                    Spacer(modifier = Modifier.width(10.dp))
                    Text(
                        text = stringResource(R.string.deck_pick_media),
                        style = MaterialTheme.typography.labelLarge
                    )
                }

                Spacer(modifier = Modifier.height(10.dp))

                OutlinedButton(
                    onClick = onPickDeviceFolder,
                    shape = RoundedCornerShape(16.dp),
                    contentPadding = PaddingValues(vertical = 14.dp, horizontal = 20.dp),
                    colors = ButtonDefaults.outlinedButtonColors(
                        contentColor = MaterialTheme.colorScheme.onSurface
                    ),
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = 52.dp)
                        .testTag("empty_pick_folder_button")
                ) {
                    Icon(
                        imageVector = Icons.Rounded.FolderOpen,
                        contentDescription = null,
                        modifier = Modifier.size(20.dp)
                    )
                    Spacer(modifier = Modifier.width(10.dp))
                    Text(
                        text = stringResource(R.string.deck_pick_folder),
                        style = MaterialTheme.typography.labelLarge
                    )
                }

                if (hasSkipped) {
                    Spacer(modifier = Modifier.height(8.dp))
                    TextButton(
                        onClick = onRequeueSkipped,
                        modifier = Modifier.testTag("requeue_skipped_button")
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.Refresh,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp)
                        )
                        Spacer(modifier = Modifier.width(6.dp))
                        Text("Revisar $skippedCount omitido(s)")
                    }
                }
            }
        }
    }
}
