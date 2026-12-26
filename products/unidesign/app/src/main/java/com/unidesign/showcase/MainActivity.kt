package com.unidesign.showcase

import android.content.res.Configuration
import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.DisposableEffect
import com.unidesign.showcase.ui.DashboardScreen
import com.unidesign.showcase.ui.theme.UniDesignTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val initialDark = (resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) ==
            Configuration.UI_MODE_NIGHT_YES
        applyEdgeToEdge(initialDark)
        val initialDestination = intent?.data?.lastPathSegment
            ?.takeIf { it in setOf("overview", "workspace", "apps", "intelligence", "system") }
            ?: "overview"
        setContent {
            val darkTheme = isSystemInDarkTheme()
            DisposableEffect(darkTheme) {
                applyEdgeToEdge(darkTheme)
                onDispose {}
            }
            UniDesignTheme(darkTheme = darkTheme) {
                DashboardScreen(initialDestinationId = initialDestination)
            }
        }
    }

    private fun applyEdgeToEdge(darkTheme: Boolean) {
        val barStyle = if (darkTheme) {
            SystemBarStyle.dark(Color.TRANSPARENT)
        } else {
            SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT)
        }
        enableEdgeToEdge(
            statusBarStyle = barStyle,
            navigationBarStyle = barStyle
        )
    }
}
