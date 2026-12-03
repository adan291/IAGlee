package com.example.ui.components

import android.graphics.Bitmap
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.AnimationVector2D
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.VectorConverter
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.InsertDriveFile
import androidx.compose.material.icons.automirrored.rounded.VolumeOff
import androidx.compose.material.icons.automirrored.rounded.VolumeUp
import androidx.compose.material.icons.rounded.Fullscreen
import androidx.compose.material.icons.rounded.Image
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Stop
import androidx.compose.material.icons.rounded.Videocam
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.zIndex
import com.example.R
import com.example.data.local.MediaItemEntity
import com.example.data.local.MediaKind
import com.example.ui.theme.CrimsonDanger
import com.example.ui.theme.ElectricMint
import com.example.ui.theme.WarmAmber
import kotlinx.coroutines.launch
import kotlin.math.abs

enum class SwipeDirection {
    RIGHT,
    LEFT,
    UP
}

data class ProgrammaticSwipeRequest(
    val itemId: Long,
    val direction: SwipeDirection,
    val nonce: Long = System.nanoTime()
)

@Composable
fun SwipeDeckStack(
    items: List<MediaItemEntity>,
    activeFolderName: String,
    programmaticSwipe: ProgrammaticSwipeRequest?,
    loadVideoThumb: suspend (String) -> Bitmap?,
    onSwiped: (MediaItemEntity, SwipeDirection) -> Unit,
    onCardTapped: (MediaItemEntity) -> Unit,
    modifier: Modifier = Modifier
) {
    val visibleCards = items.take(3)

    BoxWithConstraints(
        modifier = modifier,
        contentAlignment = Alignment.Center
    ) {
        val density = LocalDensity.current
        val cardWidthPx = with(density) { maxWidth.toPx() }
        val cardHeightPx = with(density) { maxHeight.toPx() }

        visibleCards.reversed().forEachIndexed { reversedIdx, item ->
            val stackDepth = visibleCards.size - 1 - reversedIdx
            key(item.id) {
                if (stackDepth == 0) {
                    TopDraggableCard(
                        item = item,
                        activeFolderName = activeFolderName,
                        cardWidthPx = cardWidthPx,
                        cardHeightPx = cardHeightPx,
                        programmaticSwipe = programmaticSwipe?.takeIf { it.itemId == item.id },
                        loadVideoThumb = loadVideoThumb,
                        onSwiped = { dir -> onSwiped(item, dir) },
                        onTap = { onCardTapped(item) },
                        modifier = Modifier
                            .fillMaxSize()
                            .zIndex(10f)
                            .testTag("top_swipe_card")
                    )
                } else {
                    val scale = 1f - (stackDepth * 0.045f)
                    val offsetY = (stackDepth * 14).dp
                    val alpha = 1f - (stackDepth * 0.18f)
                    DeckCardShell(
                        item = item,
                        loadVideoThumb = loadVideoThumb,
                        isPlayingInlineVideo = false,
                        isInlineVideoMuted = false,
                        onToggleInlineVideo = {},
                        onToggleInlineMute = {},
                        onOpenFullScreen = {},
                        modifier = Modifier
                            .fillMaxSize()
                            .offset(y = offsetY)
                            .scale(scale)
                            .alpha(alpha)
                            .zIndex((10 - stackDepth).toFloat())
                    )
                }
            }
        }
    }
}

@Composable
private fun TopDraggableCard(
    item: MediaItemEntity,
    activeFolderName: String,
    cardWidthPx: Float,
    cardHeightPx: Float,
    programmaticSwipe: ProgrammaticSwipeRequest?,
    loadVideoThumb: suspend (String) -> Bitmap?,
    onSwiped: (SwipeDirection) -> Unit,
    onTap: () -> Unit,
    modifier: Modifier = Modifier
) {
    val scope = rememberCoroutineScope()
    val offsetAnim: Animatable<Offset, AnimationVector2D> = remember {
        Animatable(Offset.Zero, Offset.VectorConverter)
    }
    var isPlayingVideo by remember { mutableStateOf(false) }
    var isVideoMuted by remember { mutableStateOf(false) }
    var isDismissed by remember { mutableStateOf(false) }

    val horizontalThreshold = (cardWidthPx * 0.28f).coerceAtLeast(150f)
    val verticalThreshold = (cardHeightPx * 0.22f).coerceAtLeast(140f)

    suspend fun animateDismiss(direction: SwipeDirection) {
        if (isDismissed) return
        isDismissed = true
        isPlayingVideo = false
        val target = when (direction) {
            SwipeDirection.RIGHT -> Offset(cardWidthPx * 1.45f, offsetAnim.value.y + 80f)
            SwipeDirection.LEFT -> Offset(-cardWidthPx * 1.45f, offsetAnim.value.y + 80f)
            SwipeDirection.UP -> Offset(offsetAnim.value.x * 0.3f, -cardHeightPx * 1.35f)
        }
        offsetAnim.animateTo(
            targetValue = target,
            animationSpec = tween(durationMillis = 220)
        )
        onSwiped(direction)
    }

    LaunchedEffect(programmaticSwipe?.nonce) {
        if (programmaticSwipe != null && !isDismissed) {
            animateDismiss(programmaticSwipe.direction)
        }
    }

    val currentOffset = offsetAnim.value
    val rotationDeg = (currentOffset.x / (cardWidthPx.coerceAtLeast(1f) * 0.055f)).coerceIn(-16f, 16f)

    val likeProgress = (currentOffset.x / horizontalThreshold).coerceIn(0f, 1f)
    val trashProgress = (-currentOffset.x / horizontalThreshold).coerceIn(0f, 1f)
    val skipProgress = if (abs(currentOffset.x) < horizontalThreshold * 0.6f) {
        (-currentOffset.y / verticalThreshold).coerceIn(0f, 1f)
    } else 0f

    Box(
        modifier = modifier
            .graphicsLayer {
                translationX = currentOffset.x
                translationY = currentOffset.y
                rotationZ = rotationDeg
            }
            .pointerInput(item.id) {
                detectDragGestures(
                    onDragEnd = {
                        if (isDismissed) return@detectDragGestures
                        scope.launch {
                            val x = offsetAnim.value.x
                            val y = offsetAnim.value.y
                            when {
                                x > horizontalThreshold -> animateDismiss(SwipeDirection.RIGHT)
                                x < -horizontalThreshold -> animateDismiss(SwipeDirection.LEFT)
                                y < -verticalThreshold && abs(x) < horizontalThreshold * 0.7f ->
                                    animateDismiss(SwipeDirection.UP)
                                else -> offsetAnim.animateTo(
                                    targetValue = Offset.Zero,
                                    animationSpec = spring(
                                        dampingRatio = Spring.DampingRatioMediumBouncy,
                                        stiffness = Spring.StiffnessMedium
                                    )
                                )
                            }
                        }
                    },
                    onDragCancel = {
                        scope.launch {
                            offsetAnim.animateTo(
                                Offset.Zero,
                                spring(dampingRatio = Spring.DampingRatioMediumBouncy)
                            )
                        }
                    },
                    onDrag = { change, dragAmount ->
                        if (isDismissed) return@detectDragGestures
                        change.consume()
                        scope.launch {
                            offsetAnim.snapTo(offsetAnim.value + dragAmount)
                        }
                    }
                )
            }
    ) {
        DeckCardShell(
            item = item,
            loadVideoThumb = loadVideoThumb,
            isPlayingInlineVideo = isPlayingVideo,
            isInlineVideoMuted = isVideoMuted,
            onToggleInlineVideo = { isPlayingVideo = !isPlayingVideo },
            onToggleInlineMute = { isVideoMuted = !isVideoMuted },
            onOpenFullScreen = {
                isPlayingVideo = false
                onTap()
            },
            modifier = Modifier.fillMaxSize()
        )

        if (likeProgress > 0.06f) {
            SwipeStampBadge(
                label = stringResource(R.string.stamp_like),
                subLabel = activeFolderName,
                color = ElectricMint,
                alpha = likeProgress,
                rotation = -14f,
                modifier = Modifier
                    .align(Alignment.TopStart)
                    .padding(24.dp)
            )
        }
        if (trashProgress > 0.06f) {
            SwipeStampBadge(
                label = stringResource(R.string.stamp_nope),
                subLabel = null,
                color = CrimsonDanger,
                alpha = trashProgress,
                rotation = 14f,
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .padding(24.dp)
            )
        }
        if (skipProgress > 0.08f) {
            SwipeStampBadge(
                label = stringResource(R.string.stamp_skip),
                subLabel = null,
                color = WarmAmber,
                alpha = skipProgress,
                rotation = 0f,
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .padding(bottom = 110.dp)
            )
        }
    }
}

@Composable
private fun DeckCardShell(
    item: MediaItemEntity,
    loadVideoThumb: suspend (String) -> Bitmap?,
    isPlayingInlineVideo: Boolean,
    isInlineVideoMuted: Boolean,
    onToggleInlineVideo: () -> Unit,
    onToggleInlineMute: () -> Unit,
    onOpenFullScreen: () -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        shape = RoundedCornerShape(28.dp),
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = 6.dp,
        shadowElevation = 12.dp,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.45f)),
        modifier = modifier
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .clip(RoundedCornerShape(28.dp))
                .clickable(onClick = onOpenFullScreen)
        ) {
            if (item.mediaKind == MediaKind.VIDEO && isPlayingInlineVideo) {
                VideoPreviewPlayer(
                    uriString = item.effectiveUriString,
                    autoPlay = true,
                    startMuted = isInlineVideoMuted,
                    showControls = false,
                    externalIsMuted = isInlineVideoMuted,
                    externalIsPlaying = true,
                    modifier = Modifier.fillMaxSize()
                )
            } else {
                MediaThumbnail(
                    item = item,
                    loadVideoThumb = loadVideoThumb,
                    showVideoPlayBadge = false,
                    modifier = Modifier.fillMaxSize()
                )
            }

            // Top subtle vignette + quick action controls
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(92.dp)
                    .background(
                        Brush.verticalGradient(
                            listOf(Color.Black.copy(alpha = 0.56f), Color.Transparent)
                        )
                    )
            )

            Row(
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier
                    .fillMaxWidth()
                    .align(Alignment.TopCenter)
                    .padding(horizontal = 16.dp, vertical = 14.dp)
            ) {
                Surface(
                    shape = RoundedCornerShape(50),
                    color = Color.Black.copy(alpha = 0.52f)
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                    ) {
                        Icon(
                            imageVector = when (item.mediaKind) {
                                MediaKind.IMAGE -> Icons.Rounded.Image
                                MediaKind.VIDEO -> Icons.Rounded.Videocam
                                MediaKind.OTHER -> Icons.AutoMirrored.Rounded.InsertDriveFile
                            },
                            contentDescription = null,
                            tint = Color.White,
                            modifier = Modifier.size(16.dp)
                        )
                        Spacer(modifier = Modifier.width(6.dp))
                        val badgeText = when (item.mediaKind) {
                            MediaKind.IMAGE -> "FOTO"
                            MediaKind.VIDEO -> if (item.durationMs > 0L) {
                                "VIDEO · ${formatDuration(item.durationMs)}"
                            } else "VIDEO"
                            MediaKind.OTHER -> "ARCHIVO"
                        }
                        Text(
                            text = badgeText,
                            style = MaterialTheme.typography.labelSmall,
                            color = Color.White,
                            fontWeight = FontWeight.Bold
                        )
                    }
                }

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (item.mediaKind == MediaKind.VIDEO && isPlayingInlineVideo) {
                        Surface(
                            shape = CircleShape,
                            color = Color.Black.copy(alpha = 0.58f)
                        ) {
                            IconButton(
                                onClick = onToggleInlineMute,
                                modifier = Modifier
                                    .size(48.dp)
                                    .testTag("card_inline_mute_toggle")
                            ) {
                                Icon(
                                    imageVector = if (isInlineVideoMuted) {
                                        Icons.AutoMirrored.Rounded.VolumeOff
                                    } else {
                                        Icons.AutoMirrored.Rounded.VolumeUp
                                    },
                                    contentDescription = stringResource(
                                        if (isInlineVideoMuted) R.string.viewer_unmute else R.string.viewer_mute
                                    ),
                                    tint = Color.White
                                )
                            }
                        }
                    }

                    if (item.mediaKind == MediaKind.VIDEO) {
                        Surface(
                            shape = CircleShape,
                            color = MaterialTheme.colorScheme.primary.copy(alpha = 0.9f)
                        ) {
                            IconButton(
                                onClick = onToggleInlineVideo,
                                modifier = Modifier
                                    .size(48.dp)
                                    .testTag("card_inline_video_toggle")
                            ) {
                                Icon(
                                    imageVector = if (isPlayingInlineVideo) Icons.Rounded.Stop else Icons.Rounded.PlayArrow,
                                    contentDescription = if (isPlayingInlineVideo) "Detener" else "Reproducir",
                                    tint = Color.White
                                )
                            }
                        }
                    }

                    Surface(
                        shape = CircleShape,
                        color = Color.Black.copy(alpha = 0.52f)
                    ) {
                        IconButton(
                            onClick = onOpenFullScreen,
                            modifier = Modifier
                                .size(48.dp)
                                .testTag("card_fullscreen_button")
                        ) {
                            Icon(
                                imageVector = Icons.Rounded.Fullscreen,
                                contentDescription = "Pantalla completa",
                                tint = Color.White
                            )
                        }
                    }
                }
            }

            // Bottom gradient info scrim
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .align(Alignment.BottomCenter)
                    .background(
                        Brush.verticalGradient(
                            listOf(
                                Color.Transparent,
                                Color.Black.copy(alpha = 0.72f),
                                Color.Black.copy(alpha = 0.90f)
                            )
                        )
                    )
                    .padding(horizontal = 20.dp, vertical = 18.dp)
            ) {
                Column {
                    Text(
                        text = item.displayName,
                        style = MaterialTheme.typography.titleMedium,
                        color = Color.White,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            text = item.sourceLabel,
                            style = MaterialTheme.typography.bodySmall,
                            color = Color.White.copy(alpha = 0.8f),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            text = "•",
                            style = MaterialTheme.typography.bodySmall,
                            color = Color.White.copy(alpha = 0.6f)
                        )
                        Text(
                            text = formatFileSize(item.sizeBytes),
                            style = MaterialTheme.typography.bodySmall,
                            color = Color.White.copy(alpha = 0.8f)
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun SwipeStampBadge(
    label: String,
    subLabel: String?,
    color: Color,
    alpha: Float,
    rotation: Float,
    modifier: Modifier = Modifier
) {
    Surface(
        shape = RoundedCornerShape(12.dp),
        color = Color.Black.copy(alpha = 0.62f * alpha),
        border = BorderStroke(3.dp, color.copy(alpha = alpha)),
        modifier = modifier
            .widthIn(max = 220.dp)
            .rotate(rotation)
            .alpha(alpha)
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp)
        ) {
            Text(
                text = label.uppercase(),
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.ExtraBold,
                color = color,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            if (!subLabel.isNullOrBlank()) {
                Text(
                    text = subLabel,
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.Bold,
                    color = Color.White.copy(alpha = 0.92f),
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }
    }
}
