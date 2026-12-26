package com.unidesign.showcase.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.shape.RoundedCornerShape
import com.unidesign.showcase.R

/**
 * UniDesign semantic seed tokens.
 *
 * These are prototype values, not a claim of completed WCAG verification.
 * Keep semantic names stable while values are measured and refined.
 */
object UniColors {
    // Light foundations (Warm Ivory + Crisp White + Deep Navy)
    val CanvasLight = Color(0xFFFFF8F4)
    val SurfaceLight = Color(0xFFFFFFFF)
    val SurfaceSubtleLight = Color(0xFFFFF1E8)
    val SurfaceRaisedLight = Color(0xFFFFFFFF)
    val Ink = Color(0xFF172033)
    val InkSecondary = Color(0xFF525D73)
    val BorderLight = Color(0xFFEFE3DC)
    val BorderStrongLight = Color(0xFFD7C4B9)
    val SecondaryContainerLight = Color(0xFFE3EAF4)

    // Brand and supporting accents (Coral-Terracotta + Soft Peach + Deep Navy)
    val Primary = Color(0xFFC24521)
    val PrimarySoft = Color(0xFFFFE4D5)
    val Peach = Color(0xFFFFE4D5)
    val Sage = Color(0xFF6A8D7B)
    val Evergreen = Color(0xFF1D2B44)
    val Marigold = Color(0xFFE0AC43)
    val MistBlue = Color(0xFFB7D0DC)

    // Semantic status colors
    val Success = Color(0xFF1A744B)
    val Warning = Color(0xFF9A5B0B)
    val Danger = Color(0xFFB91C2C)
    val Info = Color(0xFF1E5B99)
    val ErrorOnLight = Color.White

    // Enhanced Warm Editorial multi-hue & atmospheric tokens (Light)
    val AtmosphericPeachLight = Color(0xFFFFE6D8)
    val AtmosphericLavenderLight = Color(0xFFECEEFE)
    val CoralSoftLight = Color(0xFFFDECE7)
    val OnCoralSoftLight = Color(0xFF9C2F14)
    val RoseLight = Color(0xFFC22E58)
    val RoseSoftLight = Color(0xFFFCEAF0)
    val OnRoseSoftLight = Color(0xFF8F1D3E)
    val IndigoLight = Color(0xFF434EC8)
    val IndigoSoftLight = Color(0xFFECEEFE)
    val OnIndigoSoftLight = Color(0xFF2D3699)
    val AmberSoftLight = Color(0xFFFEF2DF)
    val OnAmberSoftLight = Color(0xFF7C4505)
    val EmeraldSoftLight = Color(0xFFE5F5EC)
    val OnEmeraldSoftLight = Color(0xFF105837)
    val SkeletonBaseLight = Color(0xFFEFE7DF)
    val SkeletonHighlightLight = Color(0xFFF8F3EE)

    // Dark semantic foundations (Warm Obsidian & Espresso Bark; independently composed).
    val CanvasDark = Color(0xFF141110)
    val SurfaceDark = Color(0xFF1D1816)
    val SurfaceRaisedDark = Color(0xFF261F1C)
    val SurfaceSubtleDark = Color(0xFF2B231F)
    val InkDark = Color(0xFFFFF6F0)
    val InkSecondaryDark = Color(0xFFCFC3BA)
    val BorderDark = Color(0xFF3B302B)
    val BorderStrongDark = Color(0xFF4D3F38)
    val PrimaryDark = Color(0xFFFF9E7D)
    val OnPrimaryDark = Color(0xFF4A1708)
    val PrimaryContainerDark = Color(0xFF6B2914)
    val OnPrimaryContainerDark = Color(0xFFFFE4D5)
    val SecondaryDark = Color(0xFFAFC4E4)
    val OnSecondaryDark = Color(0xFF142238)
    val SecondaryContainerDark = Color(0xFF293A57)
    val OnSecondaryContainerDark = Color(0xFFDCE7F7)
    val TertiaryDark = Color(0xFFA8CEDB)
    val OnTertiaryDark = Color(0xFF132D36)
    val ErrorDark = Color(0xFFFFB4AB)
    val OnErrorDark = Color(0xFF690005)
    val SuccessDark = Color(0xFF85D4A8)
    val OnSuccessDark = Color(0xFF0B3822)
    val WarningDark = Color(0xFFF3C363)
    val OnWarningDark = Color(0xFF422A02)
    val InfoDark = Color(0xFF96C7F2)
    val OnInfoDark = Color(0xFF0C2D4D)
    val BorderSubtleDark = Color(0xFF322824)

    // Enhanced Warm Editorial multi-hue & atmospheric tokens (Dark)
    val AtmosphericPeachDark = Color(0xFF2E1C16)
    val AtmosphericLavenderDark = Color(0xFF231D28)
    val CoralSoftDark = Color(0xFF452019)
    val OnCoralSoftDark = Color(0xFFFFB8A1)
    val RoseDark = Color(0xFFFF8FB1)
    val OnRoseDark = Color(0xFF4A081C)
    val RoseSoftDark = Color(0xFF451B2B)
    val OnRoseSoftDark = Color(0xFFFFC2D4)
    val IndigoDark = Color(0xFFA5AEFF)
    val OnIndigoDark = Color(0xFF12184A)
    val IndigoSoftDark = Color(0xFF22294D)
    val OnIndigoSoftDark = Color(0xFFD6DBFF)
    val AmberSoftDark = Color(0xFF3D2B10)
    val OnAmberSoftDark = Color(0xFFF7CE7E)
    val EmeraldSoftDark = Color(0xFF143525)
    val OnEmeraldSoftDark = Color(0xFF9CE3BA)
    val SkeletonBaseDark = Color(0xFF2B231F)
    val SkeletonHighlightDark = Color(0xFF382D28)

    // Source compatibility while existing showcase surfaces migrate.
    val Coral = Primary
}

private val LightScheme = lightColorScheme(
    primary = UniColors.Primary,
    onPrimary = Color.White,
    primaryContainer = UniColors.PrimarySoft,
    onPrimaryContainer = UniColors.Evergreen,
    secondary = UniColors.Evergreen,
    onSecondary = Color.White,
    secondaryContainer = UniColors.SecondaryContainerLight,
    onSecondaryContainer = UniColors.Evergreen,
    tertiary = UniColors.MistBlue,
    onTertiary = UniColors.Evergreen,
    background = UniColors.CanvasLight,
    onBackground = UniColors.Ink,
    surface = UniColors.SurfaceLight,
    onSurface = UniColors.Ink,
    surfaceVariant = UniColors.SurfaceSubtleLight,
    onSurfaceVariant = UniColors.InkSecondary,
    outline = UniColors.BorderStrongLight,
    outlineVariant = UniColors.BorderLight,
    error = UniColors.Danger,
    onError = UniColors.ErrorOnLight
)

private val DarkScheme = darkColorScheme(
    primary = UniColors.PrimaryDark,
    onPrimary = UniColors.OnPrimaryDark,
    primaryContainer = UniColors.PrimaryContainerDark,
    onPrimaryContainer = UniColors.OnPrimaryContainerDark,
    secondary = UniColors.SecondaryDark,
    onSecondary = UniColors.OnSecondaryDark,
    secondaryContainer = UniColors.SecondaryContainerDark,
    onSecondaryContainer = UniColors.OnSecondaryContainerDark,
    tertiary = UniColors.TertiaryDark,
    onTertiary = UniColors.OnTertiaryDark,
    background = UniColors.CanvasDark,
    onBackground = UniColors.InkDark,
    surface = UniColors.SurfaceDark,
    onSurface = UniColors.InkDark,
    surfaceVariant = UniColors.SurfaceSubtleDark,
    onSurfaceVariant = UniColors.InkSecondaryDark,
    outline = UniColors.BorderDark,
    outlineVariant = UniColors.BorderSubtleDark,
    error = UniColors.ErrorDark,
    onError = UniColors.OnErrorDark
)

private val UniShapes = Shapes(
    extraSmall = RoundedCornerShape(UniDimensions.RadiusXs),
    small = RoundedCornerShape(UniDimensions.RadiusSm),
    medium = RoundedCornerShape(UniDimensions.RadiusMd),
    large = RoundedCornerShape(UniDimensions.RadiusLg),
    extraLarge = RoundedCornerShape(UniDimensions.RadiusXl)
)

/** Semantic layout tokens mirrored by the canonical JSON registry. */
object UniDimensions {
    val Unit = 4.dp
    val SpaceXs = 4.dp
    val SpaceSm = 8.dp
    val SpaceMd = 12.dp
    val SpaceLg = 16.dp
    val SpaceXl = 24.dp
    val SpaceXxl = 32.dp
    val SpaceXxxl = 40.dp
    val RadiusXs = 6.dp
    val RadiusSm = 10.dp
    val RadiusMd = 14.dp
    val RadiusLg = 20.dp
    val RadiusXl = 28.dp
}

object UniMotion {
    const val InstantMs = 0
    const val ShortMs = 120
    const val StandardMs = 200
    const val EmphasizedMs = 300
    const val PillStiffness = 380f
    const val PillDampingRatio = 0.92f
}

object UniElevation {
    val None = 0.dp
    val Low = 1.dp
    val Raised = 3.dp
    val Overlay = 8.dp
}

@OptIn(ExperimentalTextApi::class)
val UniDisplayFontFamily = FontFamily(
    Font(R.font.manrope_variable, FontWeight.Normal, variationSettings = FontVariation.Settings(FontVariation.weight(400))),
    Font(R.font.manrope_variable, FontWeight.SemiBold, variationSettings = FontVariation.Settings(FontVariation.weight(600))),
    Font(R.font.manrope_variable, FontWeight.Bold, variationSettings = FontVariation.Settings(FontVariation.weight(700)))
)

@OptIn(ExperimentalTextApi::class)
val UniBodyFontFamily = FontFamily(
    Font(R.font.inter_variable, FontWeight.Normal, variationSettings = FontVariation.Settings(FontVariation.weight(400))),
    Font(R.font.inter_variable, FontWeight.Medium, variationSettings = FontVariation.Settings(FontVariation.weight(500))),
    Font(R.font.inter_variable, FontWeight.SemiBold, variationSettings = FontVariation.Settings(FontVariation.weight(600))),
    Font(R.font.inter_variable, FontWeight.Bold, variationSettings = FontVariation.Settings(FontVariation.weight(700)))
)

private val UniTypography = Typography(
    displayLarge = TextStyle(fontSize = 57.sp, lineHeight = 64.sp, letterSpacing = (-0.25).sp, fontWeight = FontWeight.Normal, fontFamily = UniDisplayFontFamily),
    headlineLarge = TextStyle(fontSize = 32.sp, lineHeight = 40.sp, letterSpacing = (-0.2).sp, fontWeight = FontWeight.Bold, fontFamily = UniDisplayFontFamily),
    headlineMedium = TextStyle(fontSize = 28.sp, lineHeight = 36.sp, letterSpacing = (-0.15).sp, fontWeight = FontWeight.Bold, fontFamily = UniDisplayFontFamily),
    headlineSmall = TextStyle(fontSize = 24.sp, lineHeight = 32.sp, letterSpacing = (-0.1).sp, fontWeight = FontWeight.Bold, fontFeatureSettings = "tnum", fontFamily = UniDisplayFontFamily),
    titleLarge = TextStyle(fontSize = 22.sp, lineHeight = 28.sp, letterSpacing = (-0.1).sp, fontWeight = FontWeight.SemiBold, fontFamily = UniBodyFontFamily),
    titleMedium = TextStyle(fontSize = 16.sp, lineHeight = 24.sp, fontWeight = FontWeight.SemiBold, fontFamily = UniBodyFontFamily),
    titleSmall = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold, fontFamily = UniBodyFontFamily),
    bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 24.sp, fontWeight = FontWeight.Normal, fontFamily = UniBodyFontFamily),
    bodyMedium = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.Normal, fontFamily = UniBodyFontFamily),
    bodySmall = TextStyle(fontSize = 12.sp, lineHeight = 16.sp, fontWeight = FontWeight.Normal, fontFamily = UniBodyFontFamily),
    labelLarge = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum", fontFamily = UniBodyFontFamily),
    labelMedium = TextStyle(fontSize = 12.sp, lineHeight = 16.sp, letterSpacing = 0.1.sp, fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum", fontFamily = UniBodyFontFamily),
    labelSmall = TextStyle(fontSize = 11.sp, lineHeight = 16.sp, letterSpacing = 0.2.sp, fontWeight = FontWeight.Medium, fontFeatureSettings = "tnum", fontFamily = UniBodyFontFamily)
)

@Composable
fun UniDesignTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    val semanticColors = if (darkTheme) DarkUniSemanticColors else LightUniSemanticColors
    CompositionLocalProvider(LocalUniSemanticColors provides semanticColors) {
        MaterialTheme(
            colorScheme = if (darkTheme) DarkScheme else LightScheme,
            typography = UniTypography,
            shapes = UniShapes,
            content = content
        )
    }
}
