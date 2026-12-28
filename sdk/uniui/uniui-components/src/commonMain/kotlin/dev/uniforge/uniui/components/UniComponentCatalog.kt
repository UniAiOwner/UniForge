package dev.uniforge.uniui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

/** Stable identifiers are API keys; display labels must never be used as registry identity. */
enum class UniComponentId(val stableId: String) {
    ActionButton("uni.action-button"),
    StatusBadge("uni.status-badge"),
    Panel("uni.panel"),
    MetricCard("uni.metric-card"),
    AttentionItem("uni.attention-item"),
    DataRow("uni.data-row"),
    BentoGrid("uni.bento-grid"),
    PosSplitPane("uni.pos-split-pane"),
    Orb("uni.orb"),
    CortexIntentDock("uni.cortex-intent-dock")
}

enum class UniComponentLifecycle { Stable, Deprecated }

data class UniComponentDefinition(
    val id: UniComponentId,
    val version: String,
    val lifecycle: UniComponentLifecycle = UniComponentLifecycle.Stable,
    val replacementId: UniComponentId? = null
)

sealed interface UniComponentResolution {
    data class Supported(val definition: UniComponentDefinition) : UniComponentResolution
    data class Unsupported(val requestedId: String) : UniComponentResolution
}

/** Versioned registry for the deliberately small P2.3 shared component subset. */
object UniComponentCatalog {
    const val CATALOG_VERSION = "0.1.0"

    val definitions: List<UniComponentDefinition> = UniComponentId.entries.map { id ->
        UniComponentDefinition(id = id, version = "1.0.0")
    }

    fun resolve(stableId: String): UniComponentResolution =
        resolve(definitions, stableId)

    /** Injectable registry snapshot keeps deprecation behavior deterministic and testable. */
    fun resolve(
        registry: List<UniComponentDefinition>,
        stableId: String
    ): UniComponentResolution {
        val definition = registry.firstOrNull { it.id.stableId == stableId }
            ?: return UniComponentResolution.Unsupported(stableId)
        return if (definition.lifecycle == UniComponentLifecycle.Deprecated) {
            UniComponentResolution.Unsupported(stableId)
        } else {
            UniComponentResolution.Supported(definition)
        }
    }
}

/** Fail-closed visual fallback for unknown or deprecated catalogue identifiers. */
@Composable
fun UnsupportedComponentFallback(
    requestedId: String,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surfaceVariant,
        contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
        shape = MaterialTheme.shapes.medium,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    ) {
        Column(Modifier.padding(16.dp)) {
            Text("Unsupported component", style = MaterialTheme.typography.titleSmall)
            Text(
                "The component '$requestedId' is not available in catalogue ${UniComponentCatalog.CATALOG_VERSION}.",
                style = MaterialTheme.typography.bodySmall
            )
        }
    }
}
