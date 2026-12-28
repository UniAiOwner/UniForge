package com.unidesign.showcase

import android.graphics.Rect
import android.os.Build
import android.view.DisplayCutout
import android.view.ViewGroup
import android.view.WindowInsets as PlatformWindowInsets
import androidx.activity.ComponentActivity
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import org.json.JSONArray
import org.json.JSONObject
import androidx.core.graphics.Insets
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.RoborazziTaskType
import com.github.takahirom.roborazzi.captureRoboImage
import com.unidesign.showcase.ui.DashboardScreen
import com.unidesign.showcase.ui.ShowcaseWindowClass
import dev.uniforge.uniui.tokens.UniDesignTheme
import java.io.File
import kotlin.math.max
import kotlin.math.roundToInt
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34])
class DashboardScreenSnapshotTest {
    @get:Rule
    val composeRule = createAndroidComposeRule<ComponentActivity>()

    @Test
    fun captureDashboardScreen() {
        val outputPath = System.getenv("UNIFORGE_SCREEN_STUDIO_OUTPUT")?.trim().orEmpty()
        val widthDp = System.getenv("UNIFORGE_SCREEN_STUDIO_WIDTH_DP")?.toIntOrNull() ?: 393
        val heightDp = System.getenv("UNIFORGE_SCREEN_STUDIO_HEIGHT_DP")?.toIntOrNull() ?: 873
        val densityScale = System.getenv("UNIFORGE_SCREEN_STUDIO_DENSITY")?.toFloatOrNull() ?: 2.625f
        val densityDpi = (densityScale * 160f).roundToInt().coerceAtLeast(120)
        val fontScale = System.getenv("UNIFORGE_SCREEN_STUDIO_FONT_SCALE")?.toFloatOrNull() ?: 1.0f
        val statusBarInsetDp = System.getenv("UNIFORGE_SCREEN_STUDIO_STATUS_BAR_INSET_DP")?.toIntOrNull() ?: 24
        val navBarInsetDp = System.getenv("UNIFORGE_SCREEN_STUDIO_NAVIGATION_BAR_INSET_DP")?.toIntOrNull() ?: 24
        val cutoutTopDp = System.getenv("UNIFORGE_SCREEN_STUDIO_DISPLAY_CUTOUT_TOP_DP")?.toIntOrNull() ?: 0
        val imeInsetDp = System.getenv("UNIFORGE_SCREEN_STUDIO_IME_INSET_DP")?.toIntOrNull() ?: 0
        val theme = System.getenv("UNIFORGE_SCREEN_STUDIO_THEME")?.trim()?.lowercase() ?: "light"
        val isDarkTheme = theme == "dark"
        val orientation = if (widthDp > heightDp) "land" else "port"
        val nightQualifier = if (isDarkTheme) "night" else "notnight"

        // Opt-in flags read by UniForge Screen Studio to verify adapter-applied profile, theme & insets.
        val appliesProfile = System.getenv("UNIFORGE_SCREEN_STUDIO_APPLIES_PROFILE") == "true"
        val appliesTheme = System.getenv("UNIFORGE_SCREEN_STUDIO_APPLIES_THEME") == "true"
        val appliesInsets = System.getenv("UNIFORGE_SCREEN_STUDIO_APPLIES_INSETS") == "true"
        check(outputPath.isBlank() || (appliesProfile && appliesTheme && appliesInsets)) {
            "Expected Screen Studio adapter profile/theme/insets opt-in flags when UNIFORGE_SCREEN_STUDIO_OUTPUT is set"
        }

        RuntimeEnvironment.setQualifiers(
            "w${widthDp}dp-h${heightDp}dp-${orientation}-${nightQualifier}-${densityDpi}dpi"
        )
        RuntimeEnvironment.setFontScale(fontScale)

        val statusBarPx = (statusBarInsetDp * densityScale).roundToInt().coerceAtLeast(0)
        val navBarPx = (navBarInsetDp * densityScale).roundToInt().coerceAtLeast(0)
        val cutoutTopPx = (cutoutTopDp * densityScale).roundToInt().coerceAtLeast(0)
        val imePx = (imeInsetDp * densityScale).roundToInt().coerceAtLeast(0)
        val widthPx = (widthDp * densityScale).roundToInt().coerceAtLeast(1)

        val configuredInsets = buildWindowInsets(
            statusBarPx = statusBarPx,
            navBarPx = navBarPx,
            cutoutTopPx = cutoutTopPx,
            imePx = imePx,
            widthPx = widthPx
        )

        composeRule.runOnUiThread {
            val window = composeRule.activity.window
            WindowCompat.setDecorFitsSystemWindows(window, false)
            val decorView = window.decorView as ViewGroup
            decorView.setOnApplyWindowInsetsListener { view, _ ->
                for (i in 0 until (view as ViewGroup).childCount) {
                    view.getChildAt(i).dispatchApplyWindowInsets(PlatformWindowInsets(configuredInsets))
                }
                configuredInsets
            }
            ViewCompat.requestApplyInsets(decorView)
        }

        val windowClass = when {
            widthDp < 600 -> ShowcaseWindowClass.Compact
            widthDp < 840 -> ShowcaseWindowClass.Medium
            else -> ShowcaseWindowClass.Expanded
        }

        var observedSafeDrawingTopPx = -1
        var observedSafeDrawingBottomPx = -1
        var observedImeBottomPx = -1

        composeRule.setContent {
            val density = Density(density = densityScale, fontScale = fontScale)
            CompositionLocalProvider(
                LocalDensity provides density
            ) {
                val layoutDirection = LocalLayoutDirection.current
                observedSafeDrawingTopPx = WindowInsets.safeDrawing.getTop(density)
                observedSafeDrawingBottomPx = WindowInsets.safeDrawing.getBottom(density)
                observedImeBottomPx = WindowInsets.ime.getBottom(density)
                val _left = WindowInsets.safeDrawing.getLeft(density, layoutDirection)
                val _right = WindowInsets.safeDrawing.getRight(density, layoutDirection)
                if (_left < 0 || _right < 0) error("Invalid horizontal insets")

                UniDesignTheme(darkTheme = isDarkTheme) {
                    Box(modifier = Modifier.size(widthDp.dp, heightDp.dp)) {
                        DashboardScreen(
                            windowClassOverride = windowClass,
                            reducedMotion = true
                        )
                    }
                }
            }
        }

        composeRule.runOnUiThread {
            ViewCompat.requestApplyInsets(composeRule.activity.window.decorView)
        }
        composeRule.waitForIdle()

        assertEquals(
            "Compose WindowInsets.safeDrawing top must reflect status bar / display cutout",
            max(statusBarPx, cutoutTopPx),
            observedSafeDrawingTopPx
        )
        assertEquals(
            "Compose WindowInsets.safeDrawing bottom must reflect navigation bar / IME",
            max(navBarPx, imePx),
            observedSafeDrawingBottomPx
        )
        assertEquals(
            "Compose WindowInsets.ime bottom must reflect IME inset",
            imePx,
            observedImeBottomPx
        )

        val targetFile = if (outputPath.isNotBlank()) {
            File(outputPath)
        } else {
            File(System.getProperty("java.io.tmpdir"), "DashboardScreenSnapshotTest.png")
        }
        targetFile.parentFile?.mkdirs()
        composeRule.onRoot().captureRoboImage(
            filePath = targetFile.absolutePath,
            roborazziOptions = RoborazziOptions(taskType = RoborazziTaskType.Record)
        )
        val semanticOut = System.getenv("UNIFORGE_SEMANTIC_BOX_OUTPUT").orEmpty()
        val semanticFile = if (semanticOut.isNotBlank()) {
            File(semanticOut)
        } else {
            File(targetFile.parentFile, "DashboardScreenSnapshotTest.semantic_boxes.json")
        }
        semanticFile.parentFile?.mkdirs()
        val boxesArray = JSONArray()
        fun collectBoxes(node: SemanticsNode) {
            val bounds = node.boundsInRoot
            if (node.children.isEmpty() && bounds.width > 0f && bounds.height > 0f) {
                val cfg = node.config
                val tag = if (cfg.contains(SemanticsProperties.TestTag)) cfg[SemanticsProperties.TestTag] else "node_${node.id}"
                val textList = if (cfg.contains(SemanticsProperties.Text)) cfg[SemanticsProperties.Text].joinToString(" ") { it.text } else ""
                val clickable = cfg.contains(SemanticsActions.OnClick)
                val obj = JSONObject()
                    .put("node_id", tag)
                    .put("left_dp", bounds.left / densityScale)
                    .put("top_dp", bounds.top / densityScale)
                    .put("right_dp", bounds.right / densityScale)
                    .put("bottom_dp", bounds.bottom / densityScale)
                    .put("interactive", clickable)
                    .put("text", textList)
                boxesArray.put(obj)
            }
            node.children.forEach(::collectBoxes)
        }
        collectBoxes(composeRule.onRoot().fetchSemanticsNode())
        semanticFile.writeText(boxesArray.toString(2))
    }

    private fun buildWindowInsets(
        statusBarPx: Int,
        navBarPx: Int,
        cutoutTopPx: Int,
        imePx: Int,
        widthPx: Int
    ): PlatformWindowInsets {
        val builder = WindowInsetsCompat.Builder()
            .setInsets(WindowInsetsCompat.Type.statusBars(), Insets.of(0, statusBarPx, 0, 0))
            .setInsets(WindowInsetsCompat.Type.navigationBars(), Insets.of(0, 0, 0, navBarPx))
            .setInsets(WindowInsetsCompat.Type.ime(), Insets.of(0, 0, 0, imePx))
        if (cutoutTopPx > 0) {
            builder.setInsets(WindowInsetsCompat.Type.displayCutout(), Insets.of(0, cutoutTopPx, 0, 0))
        }
        val platformInsets = builder.build().toWindowInsets()!!
        if (cutoutTopPx > 0 && Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            val cutout = DisplayCutout(
                android.graphics.Insets.of(0, cutoutTopPx, 0, 0),
                Rect(0, 0, widthPx, cutoutTopPx),
                null,
                null,
                null
            )
            return PlatformWindowInsets.Builder(platformInsets)
                .setDisplayCutout(cutout)
                .build()
        }
        return platformInsets
    }
}
