package com.unidesign.showcase.ui.theme

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp

@Preview(name = "UniDesign · Warm Editorial · Light", showBackground = true, widthDp = 420)
@Composable
fun UniDesignLightTokenPreview() {
    UniDesignTheme(darkTheme = false) { UniDesignTokenSpecimen() }
}

@Preview(name = "UniDesign · Warm Editorial · Dark", showBackground = true, widthDp = 420)
@Composable
fun UniDesignDarkTokenPreview() {
    UniDesignTheme(darkTheme = true) { UniDesignTokenSpecimen() }
}

@Composable
private fun UniDesignTokenSpecimen() {
    Column(
        Modifier.fillMaxWidth()
            .background(MaterialTheme.colorScheme.background)
            .padding(UniDimensions.SpaceXl),
        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)
    ) {
        Text("Warm Editorial", style = MaterialTheme.typography.headlineLarge)
        Text("Semantic foundations", style = MaterialTheme.typography.titleMedium)
        Row(horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)) {
            TokenSwatch("Canvas", MaterialTheme.colorScheme.background, Modifier.weight(1f))
            TokenSwatch("Surface", MaterialTheme.colorScheme.surface, Modifier.weight(1f))
            TokenSwatch("Primary", MaterialTheme.colorScheme.primary, Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)) {
            TokenSwatch("Evergreen", UniColors.Evergreen, Modifier.weight(1f))
            TokenSwatch("Peach", UniColors.Peach, Modifier.weight(1f))
            TokenSwatch("Sage", UniColors.Sage, Modifier.weight(1f))
            TokenSwatch("Marigold", UniColors.Marigold, Modifier.weight(1f))
        }
        Text("Typography specimen", style = MaterialTheme.typography.titleLarge)
        Text("Editorial headline", style = MaterialTheme.typography.headlineMedium)
        Text("Readable body text with a clear hierarchy.", style = MaterialTheme.typography.bodyLarge)
        Text("Supporting label · 12sp", style = MaterialTheme.typography.labelMedium)
        Text("Shape and elevation", style = MaterialTheme.typography.titleMedium)
        Surface(
            modifier = Modifier.fillMaxWidth().height(64.dp),
            shape = RoundedCornerShape(UniDimensions.RadiusLg),
            color = MaterialTheme.colorScheme.surface,
            shadowElevation = UniElevation.Low
        ) {
            Text(
                "Large radius · low elevation",
                Modifier.padding(UniDimensions.SpaceLg),
                style = MaterialTheme.typography.bodyMedium
            )
        }
        Spacer(Modifier.size(UniDimensions.SpaceXs))
    }
}

@Composable
private fun TokenSwatch(label: String, color: Color, modifier: Modifier = Modifier) {
    Column(
        modifier,
        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
    ) {
        Surface(
            modifier = Modifier.fillMaxWidth().height(42.dp),
            color = color,
            shape = RoundedCornerShape(UniDimensions.RadiusMd)
        ) {}
        Text(label, style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}
