package dev.uniforge.uniui.tokens

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.remember
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import dev.uniforge.uniui.tokens.resources.Res
import dev.uniforge.uniui.tokens.resources.inter_variable
import dev.uniforge.uniui.tokens.resources.manrope_variable
import org.jetbrains.compose.resources.Font

/**
 * UniDesign semantic seed tokens.
 *
 * These are prototype values, not a claim of completed WCAG verification.
 * Keep semantic names stable while values are measured and refined.
 */
object UniColors {
    // Light foundations (WarmPorcelain + Crisp White + Deep Navy)
    val CanvasLight = Color(0xFFF5F3EE)
    val SurfaceLight = Color(0xFFFFFFFF)
    val SurfaceSubtleLight = Color(0xFFEDE9E0)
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

    // Dark semantic foundations (Stepped Obsidian S0..S3).
    val CanvasDark = Color(0xFF0E1116)
    val SurfaceDark = Color(0xFF141922)
    val SurfaceRaisedDark = Color(0xFF1B212C)
    val SurfaceSubtleDark = Color(0xFF232A36)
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

@Composable
fun uniDisplayFontFamily(): FontFamily {
    val normal = Font(Res.font.manrope_variable, FontWeight.Normal)
    val semiBold = Font(Res.font.manrope_variable, FontWeight.SemiBold)
    val bold = Font(Res.font.manrope_variable, FontWeight.Bold)
    return remember(normal, semiBold, bold) {
        FontFamily(normal, semiBold, bold)
    }
}

@Composable
fun uniBodyFontFamily(): FontFamily {
    val normal = Font(Res.font.inter_variable, FontWeight.Normal)
    val medium = Font(Res.font.inter_variable, FontWeight.Medium)
    val semiBold = Font(Res.font.inter_variable, FontWeight.SemiBold)
    val bold = Font(Res.font.inter_variable, FontWeight.Bold)
    return remember(normal, medium, semiBold, bold) {
        FontFamily(normal, medium, semiBold, bold)
    }
}

@Composable
fun uniTypography(): Typography {
    val display = uniDisplayFontFamily()
    val body = uniBodyFontFamily()
    return remember(display, body) {
        Typography(
            displayLarge = TextStyle(fontSize = 57.sp, lineHeight = 64.sp, letterSpacing = (-0.25).sp, fontWeight = FontWeight.Normal, fontFamily = display),
            headlineLarge = TextStyle(fontSize = 32.sp, lineHeight = 40.sp, letterSpacing = (-0.2).sp, fontWeight = FontWeight.Bold, fontFamily = display),
            headlineMedium = TextStyle(fontSize = 28.sp, lineHeight = 36.sp, letterSpacing = (-0.15).sp, fontWeight = FontWeight.Bold, fontFamily = display),
            headlineSmall = TextStyle(fontSize = 24.sp, lineHeight = 32.sp, letterSpacing = (-0.1).sp, fontWeight = FontWeight.Bold, fontFeatureSettings = "tnum, lnum", fontFamily = display),
            titleLarge = TextStyle(fontSize = 22.sp, lineHeight = 28.sp, letterSpacing = (-0.1).sp, fontWeight = FontWeight.SemiBold, fontFamily = body),
            titleMedium = TextStyle(fontSize = 16.sp, lineHeight = 24.sp, fontWeight = FontWeight.SemiBold, fontFamily = body),
            titleSmall = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold, fontFamily = body),
            bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 24.sp, fontWeight = FontWeight.Normal, fontFeatureSettings = "tnum, lnum", fontFamily = body),
            bodyMedium = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.Normal, fontFeatureSettings = "tnum, lnum", fontFamily = body),
            bodySmall = TextStyle(fontSize = 12.sp, lineHeight = 16.sp, fontWeight = FontWeight.Normal, fontFeatureSettings = "tnum, lnum", fontFamily = body),
            labelLarge = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum, lnum", fontFamily = body),
            labelMedium = TextStyle(fontSize = 12.sp, lineHeight = 16.sp, letterSpacing = 0.1.sp, fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum, lnum", fontFamily = body),
            labelSmall = TextStyle(fontSize = 11.sp, lineHeight = 16.sp, letterSpacing = 0.2.sp, fontWeight = FontWeight.Medium, fontFeatureSettings = "tnum, lnum", fontFamily = body)
        )
    }
}

fun defaultUniStyleContract(darkTheme: Boolean): UniStyleContract = UniStyleContract(
    schemaVersion = "2.0",
    stylePackId = if (darkTheme) "warm-editorial-dark" else "warm-editorial-light",
    compositionMode = UniCompositionMode.BENTO_GRID,
    territoryId = "T1_WARM_EDITORIAL",
    colors = if (darkTheme) {
        UniColorTokens(
            primary = UniColors.PrimaryDark,
            onPrimary = UniColors.OnPrimaryDark,
            surface = UniColors.SurfaceDark,
            onSurface = UniColors.InkDark,
            surfaceContainer = UniColors.SurfaceSubtleDark,
            outline = UniColors.BorderDark,
            error = UniColors.ErrorDark,
            success = UniColors.SuccessDark,
            warning = UniColors.WarningDark,
            scrimFallback = UniColors.SurfaceRaisedDark,
            surfaceSubtle = UniColors.SurfaceSubtleDark,
        )
    } else {
        UniColorTokens(
            primary = UniColors.Primary,
            onPrimary = Color.White,
            surface = UniColors.SurfaceLight,
            onSurface = UniColors.Ink,
            surfaceContainer = UniColors.SurfaceSubtleLight,
            outline = UniColors.BorderStrongLight,
            error = UniColors.Danger,
            success = UniColors.Success,
            warning = UniColors.Warning,
            scrimFallback = UniColors.SurfaceRaisedLight,
            surfaceSubtle = UniColors.SurfaceSubtleLight,
        )
    },
    surfacePhysics = UniSurfacePhysics(
        elevationMode = UniElevationMode.HAIRLINE_BORDER,
        cardRadiusDp = 20,
        borderWidthDp = 1,
        blurRadiusDp = 0,
        shadowOffsetDp = 1,
        minTouchTargetDp = 48,
    ),
    motion = UniMotionTokens(
        springStiffness = UniMotion.PillStiffness,
        springDampingRatio = UniMotion.PillDampingRatio,
        reducedMotionMs = 90,
    ),
    tabularNumerals = true,
)

@Composable
fun UniDesignTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    style: UniStyleContract = defaultUniStyleContract(darkTheme),
    content: @Composable () -> Unit
) {
    val dynamicColorScheme = remember(darkTheme, style) {
        val base = if (darkTheme) DarkScheme else LightScheme
        base.copy(
            primary = style.colors.primary,
            onPrimary = style.colors.onPrimary,
            background = style.colors.surfaceContainer,
            onBackground = style.colors.onSurface,
            surface = style.colors.surface,
            onSurface = style.colors.onSurface,
            surfaceVariant = style.colors.surfaceContainer,
            surfaceContainer = style.colors.surfaceContainer,
            outline = style.colors.outline,
            outlineVariant = style.colors.outline,
            error = style.colors.error,
        )
    }
    val dynamicShapes = remember(darkTheme, style) {
        val cardRadiusDp = style.surfacePhysics.cardRadiusDp.coerceAtLeast(0)
        Shapes(
            extraSmall = RoundedCornerShape((cardRadiusDp / 4).dp),
            small = RoundedCornerShape((cardRadiusDp / 2).dp),
            medium = RoundedCornerShape(((cardRadiusDp * 3) / 4).dp),
            large = RoundedCornerShape(cardRadiusDp.dp),
            extraLarge = RoundedCornerShape(if (cardRadiusDp == 0) 0.dp else (cardRadiusDp + 8).dp),
        )
    }
    val dynamicSemanticColors = remember(darkTheme, style) {
        val base = if (darkTheme) DarkUniSemanticColors else LightUniSemanticColors
        base.copy(
            success = style.colors.success,
            warning = style.colors.warning,
            danger = style.colors.error,
            neutral = style.colors.surfaceContainer,
            onNeutral = style.colors.onSurface,
            surfaceRaised = style.colors.surface,
            borderStrong = style.colors.outline,
            isDark = darkTheme,
        )
    }
    val typography = uniTypography()
    CompositionLocalProvider(
        LocalUniSemanticColors provides dynamicSemanticColors,
        LocalUniStyle provides style,
    ) {
        MaterialTheme(
            colorScheme = dynamicColorScheme,
            typography = typography,
            shapes = dynamicShapes,
            content = content
        )
    }
}
