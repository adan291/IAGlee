package com.example.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

/** Temas elegibles por el usuario. [preview] es el color que se muestra en el selector. */
enum class AppTheme(val label: String, val preview: Color) {
    SYSTEM("Automático", Color(0xFF8E8E9A)),
    DARK("Oscuro", ObsidianBg),
    LIGHT("Claro", WarmPaperBg),
    ROSE("Rosa", Color(0xFFF7A8C4)),
    LAVENDER("Lavanda", Color(0xFFB9A7F2));

    companion object {
        fun fromKey(key: String?): AppTheme = entries.firstOrNull { it.name == key } ?: SYSTEM
    }
}

private val DarkColorScheme = darkColorScheme(
    primary = CoralVermilion,
    onPrimary = Color.White,
    primaryContainer = CoralContainerDark,
    onPrimaryContainer = Color(0xFFFFD9DD),
    secondary = ElectricMint,
    onSecondary = Color(0xFF042216),
    secondaryContainer = MintDark,
    onSecondaryContainer = MintLight,
    tertiary = WarmAmber,
    onTertiary = Color(0xFF281A00),
    tertiaryContainer = AmberDark,
    onTertiaryContainer = AmberLight,
    background = ObsidianBg,
    onBackground = BoneWhite,
    surface = CharcoalSurface,
    onSurface = BoneWhite,
    surfaceVariant = CharcoalSurfaceHigh,
    onSurfaceVariant = MutedSlate,
    surfaceContainerLow = CharcoalSurface,
    surfaceContainer = CharcoalSurfaceHigh,
    surfaceContainerHigh = CharcoalSurfaceHighest,
    outline = SubtleOutline,
    error = CrimsonDanger,
    onError = Color.White,
    errorContainer = CrimsonContainerDark,
    onErrorContainer = Color(0xFFFFDADC)
)

private val LightColorScheme = lightColorScheme(
    primary = CoralVermilion,
    onPrimary = Color.White,
    primaryContainer = CoralContainerLight,
    onPrimaryContainer = Color(0xFF410008),
    secondary = Color(0xFF059669),
    onSecondary = Color.White,
    secondaryContainer = MintLight,
    onSecondaryContainer = Color(0xFF022C1D),
    tertiary = Color(0xFFD97706),
    onTertiary = Color.White,
    tertiaryContainer = AmberLight,
    onTertiaryContainer = Color(0xFF2E1A00),
    background = WarmPaperBg,
    onBackground = InkBlack,
    surface = WarmCardSurface,
    onSurface = InkBlack,
    surfaceVariant = WarmSurfaceVariant,
    onSurfaceVariant = WarmGrayText,
    surfaceContainerLow = Color(0xFFF3F0E8),
    surfaceContainer = WarmSurfaceVariant,
    surfaceContainerHigh = Color(0xFFE5E0D5),
    outline = LightOutline,
    error = CrimsonDanger,
    onError = Color.White,
    errorContainer = Color(0xFFFFDAD9),
    onErrorContainer = Color(0xFF410006)
)

/** Rosa suave: fondo rosado claro, acento frambuesa (contraste AA sobre el fondo). */
private val RoseColorScheme = lightColorScheme(
    primary = Color(0xFFC2185B),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFFFD9E4),
    onPrimaryContainer = Color(0xFF3E0019),
    secondary = Color(0xFF0E8F6A),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFD3F5E7),
    onSecondaryContainer = Color(0xFF00281A),
    tertiary = Color(0xFFB35C00),
    onTertiary = Color.White,
    tertiaryContainer = Color(0xFFFFE3C7),
    onTertiaryContainer = Color(0xFF331A00),
    background = Color(0xFFFFF4F7),
    onBackground = Color(0xFF2B1720),
    surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF2B1720),
    surfaceVariant = Color(0xFFFCE4EC),
    onSurfaceVariant = Color(0xFF6E4D5A),
    surfaceContainerLow = Color(0xFFFFEDF2),
    surfaceContainer = Color(0xFFFCE4EC),
    surfaceContainerHigh = Color(0xFFF8D7E3),
    outline = Color(0xFFEBC3D2),
    error = Color(0xFFD32F2F),
    onError = Color.White,
    errorContainer = Color(0xFFFFDAD6),
    onErrorContainer = Color(0xFF410002)
)

/** Lavanda: fondo lila muy claro, acento violeta. */
private val LavenderColorScheme = lightColorScheme(
    primary = Color(0xFF6A4BC4),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFE6DEFF),
    onPrimaryContainer = Color(0xFF21005D),
    secondary = Color(0xFF0E8F6A),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFD3F5E7),
    onSecondaryContainer = Color(0xFF00281A),
    tertiary = Color(0xFFB35C00),
    onTertiary = Color.White,
    tertiaryContainer = Color(0xFFFFE3C7),
    onTertiaryContainer = Color(0xFF331A00),
    background = Color(0xFFF7F4FF),
    onBackground = Color(0xFF1F1A2E),
    surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF1F1A2E),
    surfaceVariant = Color(0xFFEDE7FB),
    onSurfaceVariant = Color(0xFF5A5470),
    surfaceContainerLow = Color(0xFFF1ECFC),
    surfaceContainer = Color(0xFFEDE7FB),
    surfaceContainerHigh = Color(0xFFE3DBF7),
    outline = Color(0xFFD2C8EE),
    error = Color(0xFFD32F2F),
    onError = Color.White,
    errorContainer = Color(0xFFFFDAD6),
    onErrorContainer = Color(0xFF410002)
)

val AppShapes = Shapes(
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(18.dp),
    large = RoundedCornerShape(26.dp),
    extraLarge = RoundedCornerShape(32.dp)
)

/** true si el tema elegido es oscuro (para los iconos de la barra de estado). */
@Composable
fun AppTheme.isDark(): Boolean = when (this) {
    AppTheme.SYSTEM -> isSystemInDarkTheme()
    AppTheme.DARK -> true
    else -> false
}

@Composable
private fun AppTheme.colorScheme(): ColorScheme = when (this) {
    AppTheme.SYSTEM -> if (isSystemInDarkTheme()) DarkColorScheme else LightColorScheme
    AppTheme.DARK -> DarkColorScheme
    AppTheme.LIGHT -> LightColorScheme
    AppTheme.ROSE -> RoseColorScheme
    AppTheme.LAVENDER -> LavenderColorScheme
}

@Composable
fun SwipeFolioTheme(
    appTheme: AppTheme = AppTheme.SYSTEM,
    content: @Composable () -> Unit
) {
    MaterialTheme(
        colorScheme = appTheme.colorScheme(),
        typography = AppTypography,
        shapes = AppShapes,
        content = content
    )
}
