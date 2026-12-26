package com.unidesign.showcase.runtime

import com.unidesign.showcase.ui.adaptation.ExperienceLevel

sealed interface ContextBindingResult {
    data class Bound(val binding: RuntimeContextBinding) : ContextBindingResult
    data class Rejected(
        val failureClass: RuntimeFailureClass,
        val reason: String
    ) : ContextBindingResult
}

/**
 * P4.2 Intent & Context Binding Service.
 * Ensures stale, expired, mismatched, or opted-out context cannot be silently reused
 * and enforces explicit preference & accessibility precedence.
 */
class ContextBindingService {

    fun bind(
        input: UniAerRuntimeInput,
        currentState: UniAerRuntimeState,
        usesInferredSignals: Boolean = false
    ): ContextBindingResult {
        val ctx = input.context
        val report = input.report

        if (ctx.taskReference.isBlank()) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "Context taskReference must not be blank."
            )
        }
        if (ctx.taskReference != currentState.continuity.taskReference) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "Context taskReference '${ctx.taskReference}' does not match active '${currentState.continuity.taskReference}'."
            )
        }
        if (ctx.observedAtEpochMs > input.nowEpochMs) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "Context observedAtEpochMs (${ctx.observedAtEpochMs}) cannot be in the future (now=${input.nowEpochMs})."
            )
        }
        if (ctx.expiresAtEpochMs <= ctx.observedAtEpochMs || ctx.expiresAtEpochMs <= input.nowEpochMs) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "Context signal is expired or has an invalid expiry window."
            )
        }
        if (!ctx.fontScale.isFinite() || ctx.fontScale < MIN_FONT_SCALE || ctx.fontScale > MAX_FONT_SCALE) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "Invalid fontScale '${ctx.fontScale}'; must be finite in [$MIN_FONT_SCALE, $MAX_FONT_SCALE]."
            )
        }
        if (ctx.contextRevision < 0L) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "Context revision must be non-negative."
            )
        }
        if (ctx.optOutInference && usesInferredSignals) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "User opted out of inferred context signals."
            )
        }

        val pinned = ctx.pinnedLevel
        if (pinned != null && report.targetLevel.ordinal > pinned.ordinal) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "Explicit user pin ($pinned) prohibits target level ${report.targetLevel}."
            )
        }

        if (ctx.fontScale >= LARGE_FONT_SCALE_THRESHOLD &&
            report.normalizedOperations.any { it.variant == COMPACT_VARIANT }
        ) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "Compact variant is prohibited when fontScale >= $LARGE_FONT_SCALE_THRESHOLD."
            )
        }

        if (ctx.reducedMotion &&
            report.targetLevel == ExperienceLevel.L2 &&
            report.normalizedOperations.any { it.opType == OperationType.EXPAND || it.opType == OperationType.COLLAPSE }
        ) {
            return ContextBindingResult.Rejected(
                RuntimeFailureClass.CONTEXT_STALE,
                "Animated expand/collapse operations are prohibited when reducedMotion is enabled."
            )
        }

        return ContextBindingResult.Bound(ctx)
    }

    companion object {
        const val MIN_FONT_SCALE: Float = 0.85f
        const val MAX_FONT_SCALE: Float = 2.5f
        const val LARGE_FONT_SCALE_THRESHOLD: Float = 1.5f
        const val COMPACT_VARIANT: String = "Compact"
    }
}
