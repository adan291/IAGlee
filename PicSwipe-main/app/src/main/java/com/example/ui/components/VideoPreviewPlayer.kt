package com.example.ui.components

import android.media.MediaPlayer
import android.net.Uri
import android.view.Gravity
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.VideoView
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.VolumeOff
import androidx.compose.material.icons.automirrored.rounded.VolumeUp
import androidx.compose.material.icons.rounded.ErrorOutline
import androidx.compose.material.icons.rounded.Pause
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.example.R

@Composable
fun VideoPreviewPlayer(
    uriString: String,
    modifier: Modifier = Modifier,
    autoPlay: Boolean = true,
    startMuted: Boolean = false,
    showControls: Boolean = true,
    externalIsMuted: Boolean? = null,
    externalIsPlaying: Boolean? = null
) {
    var internalIsPlaying by remember(uriString) { mutableStateOf(autoPlay) }
    var internalIsMuted by remember(uriString) { mutableStateOf(startMuted) }
    var isPrepared by remember(uriString) { mutableStateOf(false) }
    var hasError by remember(uriString) { mutableStateOf(false) }
    var mediaPlayerRef by remember(uriString) { mutableStateOf<MediaPlayer?>(null) }
    var videoViewRef by remember(uriString) { mutableStateOf<VideoView?>(null) }

    val effectiveIsPlaying = externalIsPlaying ?: internalIsPlaying
    val effectiveIsMuted = externalIsMuted ?: internalIsMuted

    val latestIsPlaying by rememberUpdatedState(effectiveIsPlaying)
    val latestIsMuted by rememberUpdatedState(effectiveIsMuted)

    DisposableEffect(uriString) {
        onDispose {
            runCatching { videoViewRef?.stopPlayback() }
            mediaPlayerRef = null
            videoViewRef = null
            isPrepared = false
        }
    }

    Box(
        modifier = modifier.background(Color.Black),
        contentAlignment = Alignment.Center
    ) {
        if (hasError) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center,
                modifier = Modifier.padding(24.dp)
            ) {
                Icon(
                    imageVector = Icons.Rounded.ErrorOutline,
                    contentDescription = null,
                    tint = Color.White.copy(alpha = 0.7f),
                    modifier = Modifier.size(40.dp)
                )
                Spacer(modifier = Modifier.height(8.dp))
                Text(
                    text = "No se pudo reproducir el video",
                    style = MaterialTheme.typography.bodyMedium,
                    color = Color.White.copy(alpha = 0.8f)
                )
            }
        } else {
            AndroidView(
                factory = { ctx ->
                    val container = FrameLayout(ctx).apply {
                        layoutParams = ViewGroup.LayoutParams(
                            ViewGroup.LayoutParams.MATCH_PARENT,
                            ViewGroup.LayoutParams.MATCH_PARENT
                        )
                    }
                    val videoView = VideoView(ctx).apply {
                        layoutParams = FrameLayout.LayoutParams(
                            ViewGroup.LayoutParams.MATCH_PARENT,
                            ViewGroup.LayoutParams.MATCH_PARENT,
                            Gravity.CENTER
                        )
                        tag = uriString
                        videoViewRef = this
                        setVideoURI(Uri.parse(uriString))
                        setOnPreparedListener { mp ->
                            isPrepared = true
                            mediaPlayerRef = mp
                            mp.isLooping = true
                            val vol = if (latestIsMuted) 0f else 1f
                            runCatching { mp.setVolume(vol, vol) }
                            if (latestIsPlaying) {
                                runCatching { start() }
                            }
                        }
                        setOnErrorListener { _, _, _ ->
                            hasError = true
                            true
                        }
                    }
                    container.addView(videoView)
                    container
                },
                update = { container ->
                    val view = container.getChildAt(0) as? VideoView ?: return@AndroidView
                    if (view.tag != uriString) {
                        view.tag = uriString
                        isPrepared = false
                        hasError = false
                        mediaPlayerRef = null
                        runCatching { view.stopPlayback() }
                        view.setVideoURI(Uri.parse(uriString))
                    }
                    if (isPrepared) {
                        mediaPlayerRef?.let { mp ->
                            val vol = if (effectiveIsMuted) 0f else 1f
                            runCatching { mp.setVolume(vol, vol) }
                        }
                        if (effectiveIsPlaying && !view.isPlaying) {
                            runCatching { view.start() }
                        } else if (!effectiveIsPlaying && view.isPlaying) {
                            runCatching { view.pause() }
                        }
                    }
                },
                modifier = Modifier.fillMaxSize()
            )
        }

        if (showControls && !hasError) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .padding(12.dp)
            ) {
                Surface(
                    shape = CircleShape,
                    color = Color.Black.copy(alpha = 0.62f)
                ) {
                    IconButton(
                        onClick = { internalIsMuted = !internalIsMuted },
                        modifier = Modifier
                            .size(48.dp)
                            .testTag("video_mute_button")
                    ) {
                        Icon(
                            imageVector = if (effectiveIsMuted) Icons.AutoMirrored.Rounded.VolumeOff else Icons.AutoMirrored.Rounded.VolumeUp,
                            contentDescription = stringResource(
                                if (effectiveIsMuted) R.string.viewer_unmute else R.string.viewer_mute
                            ),
                            tint = Color.White
                        )
                    }
                }
                Surface(
                    shape = CircleShape,
                    color = Color.Black.copy(alpha = 0.62f)
                ) {
                    IconButton(
                        onClick = { internalIsPlaying = !internalIsPlaying },
                        modifier = Modifier
                            .size(48.dp)
                            .testTag("video_play_pause_button")
                    ) {
                        Icon(
                            imageVector = if (effectiveIsPlaying) Icons.Rounded.Pause else Icons.Rounded.PlayArrow,
                            contentDescription = stringResource(
                                if (effectiveIsPlaying) R.string.viewer_pause else R.string.viewer_play
                            ),
                            tint = Color.White
                        )
                    }
                }
            }
        }
    }
}
