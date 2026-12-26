package com.unidesign.showcase.ui.theme

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

/**
 * Functional semantic color mapping strictly derived from [UniColors] and
 * `design/tokens/unidesign.tokens.json`.
 *
 * This does not introduce new brand colors or replace the canonical JSON registry.
 * Status colors are separate from brand accents and must always be paired with
 * a text label or icon so color is never the sole carrier of meaning.
 */
@Immutable
data class UniSemanticColors(
    val success: Color,
    val onSuccess: Color,
    val warning: Color,
    val onWarning: Color,
    val danger: Color,
    val onDanger: Color,
    val info: Color,
    val onInfo: Color,
    val neutral: Color,
    val onNeutral: Color,
    val atmosphericPeach: Color,
    val atmosphericLavender: Color,
    val coralSoft: Color,
    val onCoralSoft: Color,
    val rose: Color,
    val onRose: Color,
    val roseSoft: Color,
    val onRoseSoft: Color,
    val indigo: Color,
    val onIndigo: Color,
    val indigoSoft: Color,
    val onIndigoSoft: Color,
    val amberSoft: Color,
    val onAmberSoft: Color,
    val emeraldSoft: Color,
    val onEmeraldSoft: Color,
    val skeletonBase: Color,
    val skeletonHighlight: Color,
    val surfaceRaised: Color,
    val borderStrong: Color,
    val isDark: Boolean
)

internal val LightUniSemanticColors = UniSemanticColors(
    success = UniColors.Success,
    onSuccess = Color.White,
    warning = UniColors.Warning,
    onWarning = Color.White,
    danger = UniColors.Danger,
    onDanger = UniColors.ErrorOnLight,
    info = UniColors.Info,
    onInfo = Color.White,
    neutral = UniColors.SurfaceSubtleLight,
    onNeutral = UniColors.Ink,
    atmosphericPeach = UniColors.AtmosphericPeachLight,
    atmosphericLavender = UniColors.AtmosphericLavenderLight,
    coralSoft = UniColors.CoralSoftLight,
    onCoralSoft = UniColors.OnCoralSoftLight,
    rose = UniColors.RoseLight,
    onRose = Color.White,
    roseSoft = UniColors.RoseSoftLight,
    onRoseSoft = UniColors.OnRoseSoftLight,
    indigo = UniColors.IndigoLight,
    onIndigo = Color.White,
    indigoSoft = UniColors.IndigoSoftLight,
    onIndigoSoft = UniColors.OnIndigoSoftLight,
    amberSoft = UniColors.AmberSoftLight,
    onAmberSoft = UniColors.OnAmberSoftLight,
    emeraldSoft = UniColors.EmeraldSoftLight,
    onEmeraldSoft = UniColors.OnEmeraldSoftLight,
    skeletonBase = UniColors.SkeletonBaseLight,
    skeletonHighlight = UniColors.SkeletonHighlightLight,
    surfaceRaised = UniColors.SurfaceRaisedLight,
    borderStrong = UniColors.BorderStrongLight,
    isDark = false
)

internal val DarkUniSemanticColors = UniSemanticColors(
    success = UniColors.SuccessDark,
    onSuccess = UniColors.OnSuccessDark,
    warning = UniColors.WarningDark,
    onWarning = UniColors.OnWarningDark,
    danger = UniColors.ErrorDark,
    onDanger = UniColors.OnErrorDark,
    info = UniColors.InfoDark,
    onInfo = UniColors.OnInfoDark,
    neutral = UniColors.SurfaceSubtleDark,
    onNeutral = UniColors.InkDark,
    atmosphericPeach = UniColors.AtmosphericPeachDark,
    atmosphericLavender = UniColors.AtmosphericLavenderDark,
    coralSoft = UniColors.CoralSoftDark,
    onCoralSoft = UniColors.OnCoralSoftDark,
    rose = UniColors.RoseDark,
    onRose = UniColors.OnRoseDark,
    roseSoft = UniColors.RoseSoftDark,
    onRoseSoft = UniColors.OnRoseSoftDark,
    indigo = UniColors.IndigoDark,
    onIndigo = UniColors.OnIndigoDark,
    indigoSoft = UniColors.IndigoSoftDark,
    onIndigoSoft = UniColors.OnIndigoSoftDark,
    amberSoft = UniColors.AmberSoftDark,
    onAmberSoft = UniColors.OnAmberSoftDark,
    emeraldSoft = UniColors.EmeraldSoftDark,
    onEmeraldSoft = UniColors.OnEmeraldSoftDark,
    skeletonBase = UniColors.SkeletonBaseDark,
    skeletonHighlight = UniColors.SkeletonHighlightDark,
    surfaceRaised = UniColors.SurfaceRaisedDark,
    borderStrong = UniColors.BorderStrongDark,
    isDark = true
)

val LocalUniSemanticColors = staticCompositionLocalOf { LightUniSemanticColors }

object UniTheme {
    val semanticColors: UniSemanticColors
        @Composable
        @ReadOnlyComposable
        get() = LocalUniSemanticColors.current
}
