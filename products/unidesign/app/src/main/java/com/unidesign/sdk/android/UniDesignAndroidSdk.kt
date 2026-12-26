package com.unidesign.sdk.android

import com.unidesign.showcase.runtime.*
import com.unidesign.showcase.ui.adaptation.*

/**
 * Immutable session snapshot exposed to Android host applications by [UniDesignAndroidSdk].
 */
data class SdkSessionSnapshot(
    val state: UniAerRuntimeState,
    val renderPlan: RenderPlan?,
    val explanation: String
)

/**
 * P5.2 Android Adapter SDK wrapping the UniAER runtime pipeline for Compose host apps.
 */
class UniDesignAndroidSdk(
    catalogueJson: String = GeneratedSharedContracts.CATALOGUE_JSON,
    cooldownMs: Long = AdmissionAndStabilityController.DEFAULT_COOLDOWN_MS,
    authorizationGateway: HostAuthorizationGateway = StrictHostAuthorizationGateway()
) {
    private val registry: TrustedComponentRegistry =
        TrustedComponentRegistry.fromCatalogueJson(catalogueJson)
    private val admissionController: AdmissionAndStabilityController =
        AdmissionAndStabilityController(
            registry = registry,
            cooldownMs = cooldownMs
        )
    private val engine: UniAerEngine =
        UniAerEngine(admissionController = admissionController, authorizationGateway = authorizationGateway)

    fun initialSession(continuity: ContinuityState): SdkSessionSnapshot {
        val initialState = UniAerRuntimeState(continuity = continuity)
        return SdkSessionSnapshot(
            state = initialState,
            renderPlan = null,
            explanation = engine.eventBus.buildUserExplanation(initialState)
        )
    }

    fun applyProposal(
        current: SdkSessionSnapshot,
        input: UniAerRuntimeInput,
        requiredScope: String = UniAerEngine.DEFAULT_SCOPE,
        usesInferredSignals: Boolean = false
    ): Pair<UniAerDecision, SdkSessionSnapshot> {
        val decision = engine.process(
            input = input,
            currentState = current.state,
            requiredScope = requiredScope,
            usesInferredSignals = usesInferredSignals
        )
        val snapshot = when (decision) {
            is UniAerDecision.Applied -> {
                val plan = buildRenderPlan(
                    targetLevel = decision.state.activeLevel,
                    targetArrangement = decision.state.activeArrangement,
                    ops = decision.admittedOperations
                ).getOrNull()
                SdkSessionSnapshot(
                    state = decision.state,
                    renderPlan = plan,
                    explanation = engine.eventBus.buildUserExplanation(decision.state)
                )
            }

            is UniAerDecision.FallbackL0 -> {
                SdkSessionSnapshot(
                    state = decision.state,
                    renderPlan = null,
                    explanation = engine.eventBus.buildUserExplanation(decision.state)
                )
            }
        }
        return decision to snapshot
    }

    fun revertToL0(
        current: SdkSessionSnapshot,
        nowEpochMs: Long,
        reason: String = "User reverted to L0"
    ): SdkSessionSnapshot {
        val revertedState = engine.revertToL0(
            currentState = current.state,
            nowEpochMs = nowEpochMs,
            reason = reason
        )
        return SdkSessionSnapshot(
            state = revertedState,
            renderPlan = null,
            explanation = engine.eventBus.buildUserExplanation(revertedState)
        )
    }

    fun supportedComponentsForAndroid(): Set<String> =
        registry.allComponentIds()
            .filter { componentId ->
                val component = registry.find(componentId)
                component != null && ANDROID_PLATFORM_ID in component.platformSupport
            }
            .toSet()

    companion object {
        const val ANDROID_PLATFORM_ID: String = "android_compose"
    }
}
