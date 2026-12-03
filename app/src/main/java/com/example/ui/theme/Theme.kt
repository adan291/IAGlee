package com.example.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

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

val AppShapes = Shapes(
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(18.dp),
    large = RoundedCornerShape(26.dp),
    extraLarge = RoundedCornerShape(32.dp)
)

@Composable
fun SwipeFolioTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    val colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme

    MaterialTheme(
        colorScheme = colorScheme,
        typography = AppTypography,
        shapes = AppShapes,
        content = content
    )
}
