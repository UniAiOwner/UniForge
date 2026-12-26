package com.unidesign.showcase.ui

import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.mapSaver

/**
 * Presentation-only state for the UniDesign showcase.
 *
 * It deliberately excludes host business data, permissions, authorization decisions,
 * and transaction state. Every event below changes only local showcase presentation.
 */
data class ShowcaseUiState(
    val selectedDestinationId: String = OVERVIEW_DESTINATION_ID,
    val prioritiesOpened: Boolean = false,
    val assistantMode: String = DEFAULT_ASSISTANT_MODE,
    val syntheticDomainOpen: Boolean = false,
    val syntheticDomainDestinationId: String = SYNTHETIC_DOMAIN_OVERVIEW_ID
) {
    fun reduce(event: ShowcaseUiEvent): ShowcaseUiState = when (event) {
        is ShowcaseUiEvent.SelectDestination -> copy(selectedDestinationId = event.destinationId)
        ShowcaseUiEvent.OpenPriorities -> copy(prioritiesOpened = true)
        is ShowcaseUiEvent.SelectAssistantMode -> copy(assistantMode = event.mode)
        ShowcaseUiEvent.OpenSyntheticDomain -> copy(syntheticDomainOpen = true)
        ShowcaseUiEvent.CloseSyntheticDomain -> copy(syntheticDomainOpen = false)
        is ShowcaseUiEvent.SelectSyntheticDomainDestination -> copy(syntheticDomainDestinationId = event.destinationId)
    }

    companion object {
        const val OVERVIEW_DESTINATION_ID = "overview"
        const val DEFAULT_ASSISTANT_MODE = "Ask"
        const val SYNTHETIC_DOMAIN_OVERVIEW_ID = "overview"
        private val allowedAssistantModes = setOf("Ask", "Plan", "Run")

        val Saver: Saver<ShowcaseUiState, *> = mapSaver(
            save = { state ->
                mapOf(
                    "selectedDestinationId" to state.selectedDestinationId,
                    "prioritiesOpened" to state.prioritiesOpened,
                    "assistantMode" to state.assistantMode,
                    "syntheticDomainOpen" to state.syntheticDomainOpen,
                    "syntheticDomainDestinationId" to state.syntheticDomainDestinationId
                )
            },
            restore = { saved ->
                val mode = saved["assistantMode"] as? String
                ShowcaseUiState(
                    selectedDestinationId = saved["selectedDestinationId"] as? String ?: OVERVIEW_DESTINATION_ID,
                    prioritiesOpened = saved["prioritiesOpened"] as? Boolean ?: false,
                    assistantMode = mode?.takeIf { it in allowedAssistantModes } ?: DEFAULT_ASSISTANT_MODE,
                    syntheticDomainOpen = saved["syntheticDomainOpen"] as? Boolean ?: false,
                    syntheticDomainDestinationId = saved["syntheticDomainDestinationId"] as? String
                        ?: SYNTHETIC_DOMAIN_OVERVIEW_ID
                )
            }
        )
    }
}

/** UI intents only; none represents or authorizes a business operation. */
sealed interface ShowcaseUiEvent {
    data class SelectDestination(val destinationId: String) : ShowcaseUiEvent
    data class SelectAssistantMode(val mode: String) : ShowcaseUiEvent
    data object OpenPriorities : ShowcaseUiEvent
    data object OpenSyntheticDomain : ShowcaseUiEvent
    data object CloseSyntheticDomain : ShowcaseUiEvent
    data class SelectSyntheticDomainDestination(val destinationId: String) : ShowcaseUiEvent
}
