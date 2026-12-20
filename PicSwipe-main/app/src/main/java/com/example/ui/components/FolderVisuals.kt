package com.example.ui.components

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.CloudUpload
import androidx.compose.material.icons.rounded.Favorite
import androidx.compose.material.icons.rounded.Flight
import androidx.compose.material.icons.rounded.Folder
import androidx.compose.material.icons.rounded.Pets
import androidx.compose.material.icons.rounded.Star
import androidx.compose.material.icons.rounded.Videocam
import androidx.compose.material.icons.rounded.Work
import androidx.compose.ui.graphics.vector.ImageVector
import java.util.Locale

data class FolderIconOption(
    val key: String,
    val label: String,
    val icon: ImageVector
)

val FolderIconOptions: List<FolderIconOption> = listOf(
    FolderIconOption("heart", "Favoritos", Icons.Rounded.Favorite),
    FolderIconOption("star", "Destacados", Icons.Rounded.Star),
    FolderIconOption("camera", "Fotos", Icons.Rounded.CameraAlt),
    FolderIconOption("video", "Videos", Icons.Rounded.Videocam),
    FolderIconOption("flight", "Viajes", Icons.Rounded.Flight),
    FolderIconOption("pets", "Mascotas", Icons.Rounded.Pets),
    FolderIconOption("work", "Trabajo", Icons.Rounded.Work),
    FolderIconOption("spark", "Especial", Icons.Rounded.AutoAwesome),
    FolderIconOption("folder", "Carpeta", Icons.Rounded.Folder),
    FolderIconOption("cloud", "Drive", Icons.Rounded.CloudUpload)
)

fun folderIconForKey(key: String): ImageVector {
    return FolderIconOptions.firstOrNull { it.key == key }?.icon ?: Icons.Rounded.Folder
}

fun formatFileSize(bytes: Long): String {
    if (bytes <= 0L) return "—"
    val kb = bytes / 1024.0
    val mb = kb / 1024.0
    val gb = mb / 1024.0
    return when {
        gb >= 1.0 -> String.format(Locale.getDefault(), "%.1f GB", gb)
        mb >= 1.0 -> String.format(Locale.getDefault(), "%.1f MB", mb)
        kb >= 1.0 -> String.format(Locale.getDefault(), "%.0f KB", kb)
        else -> "$bytes B"
    }
}

fun formatDuration(ms: Long): String {
    if (ms <= 0L) return "0:00"
    val totalSec = ms / 1000L
    val min = totalSec / 60L
    val sec = totalSec % 60L
    return String.format(Locale.getDefault(), "%d:%02d", min, sec)
}
