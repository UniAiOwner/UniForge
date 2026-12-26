package com.unidesign.showcase.runtime

import com.unidesign.showcase.ui.adaptation.Arrangement
import com.unidesign.showcase.ui.adaptation.ContinuityState
import com.unidesign.showcase.ui.adaptation.ExperienceLevel
import java.io.ByteArrayOutputStream
import java.io.DataOutputStream
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/** Validation dispositions emitted by the P3 contract validator. */
enum class RuntimeDisposition {
    ACCEPT,
    ACCEPT_WITH_RESTRICTIONS,
    REJECT,
    NEEDS_CLARIFICATION,
    VALIDATOR_UNAVAILABLE
}

/** Bounded declarative presentation operations from P3 operation.schema.json. */
enum class OperationType {
    PRIORITIZE,
    GROUP,
    EXPAND,
    COLLAPSE,
    ANNOTATE,
    DENSITY,
    VARIANT
}

enum class WindowClass {
    COMPACT,
    MEDIUM,
    EXPANDED
}

enum class RuntimeFailureClass {
    UNVALIDATED_DISPOSITION,
    VERSION_MISMATCH,
    REGISTRY_REJECTED,
    CONTEXT_STALE,
    STABILITY_SUPPRESSED,
    AUTH_INVALID,
    RENDER_FAILED
}

enum class RuntimeEventType {
    PROPOSED,
    APPROVED,
    RENDERED,
    FAILED,
    REVERTED,
    HOST_CONFIRMED
}

data class NormalizedOperation(
    val operationId: String,
    val opType: OperationType,
    val targetComponentId: String,
    val targetRecordId: String,
    val variant: String? = null,
    val priorityRank: Int? = null,
    val expanded: Boolean? = null,
    val groupKey: String? = null,
    val annotationText: String? = null,
    val tone: String? = null,
    val reversible: Boolean = true
)

data class ValidatorReceipt(
    val validatorVersion: String,
    val receiptDigest: String
)

data class RuntimeValidationReport(
    val schemaVersion: String,
    val proposalId: String,
    val proposalVersion: String,
    val catalogueVersion: String,
    val policyVersion: String,
    val targetLevel: ExperienceLevel,
    val targetArrangement: Arrangement,
    val disposition: RuntimeDisposition,
    val fallbackLevel: ExperienceLevel = ExperienceLevel.L0,
    val normalizedOperations: List<NormalizedOperation> = emptyList(),
    val explanationReason: String = "",
    val validatorReceipt: ValidatorReceipt? = null
)

data class ConfirmationEnvelope(
    val proposalId: String,
    val proposalVersion: String,
    val targetScope: String,
    val expiresAtEpochMs: Long,
    val hostAuthorized: Boolean
)

data class RuntimeContextBinding(
    val taskReference: String,
    val contextRevision: Long,
    val observedAtEpochMs: Long,
    val expiresAtEpochMs: Long,
    val windowClass: WindowClass,
    val platformId: String = "android_compose",
    val reducedMotion: Boolean = false,
    val fontScale: Float = 1.0f,
    val optOutInference: Boolean = false,
    val pinnedLevel: ExperienceLevel? = null
)

data class UniAerRuntimeInput(
    val report: RuntimeValidationReport,
    val context: RuntimeContextBinding,
    val confirmation: ConfirmationEnvelope? = null,
    val nowEpochMs: Long
)

data class UniAerEvent(
    val eventType: RuntimeEventType,
    val proposalId: String,
    val taskReference: String,
    val level: ExperienceLevel,
    val detail: String,
    val timestampEpochMs: Long
)

data class UniAerRuntimeState(
    val activeLevel: ExperienceLevel = ExperienceLevel.L0,
    val activeArrangement: Arrangement = Arrangement.Workbench,
    val activeProposalId: String? = null,
    val activeOperations: List<NormalizedOperation> = emptyList(),
    val continuity: ContinuityState = ContinuityState("showcase-task", null, "", 0, 0f),
    val lastTransitionEpochMs: Long = 0L,
    val events: List<UniAerEvent> = emptyList()
)

sealed interface UniAerDecision {
    val state: UniAerRuntimeState
    val events: List<UniAerEvent>

    data class Applied(
        override val state: UniAerRuntimeState,
        val admittedOperations: List<NormalizedOperation>,
        override val events: List<UniAerEvent>
    ) : UniAerDecision

    data class FallbackL0(
        override val state: UniAerRuntimeState,
        val failureClass: RuntimeFailureClass,
        val reason: String,
        override val events: List<UniAerEvent>
    ) : UniAerDecision
}

/** Verify-only capability exposed to runtime consumers and SDKs. Cannot sign receipts. */
interface ReceiptVerifier {
    fun verify(report: RuntimeValidationReport): Boolean
}

/**
 * Cryptographic HMAC-SHA256 provenance authority (P4.0).
 * Internal to the trusted validator boundary; callers cannot instantiate or invoke sign() from outside.
 */
internal class ValidatorReceiptAuthority(secretKeyBytes: ByteArray = generateSecretKey()) : ReceiptVerifier {
    private val keySpec = SecretKeySpec(secretKeyBytes.copyOf(), HMAC_ALGORITHM)

    init {
        require(secretKeyBytes.size >= MIN_KEY_BYTES) { "HMAC key must be at least $MIN_KEY_BYTES bytes" }
    }

    fun sign(
        report: RuntimeValidationReport,
        validatorVersion: String = UniAerContracts.SUPPORTED_VALIDATOR_VERSION
    ): RuntimeValidationReport {
        val macBytes = computeHmac(report, validatorVersion)
        val hex = macBytes.joinToString("") { "%02x".format(it) }
        return report.copy(validatorReceipt = ValidatorReceipt(validatorVersion, hex))
    }

    override fun verify(report: RuntimeValidationReport): Boolean {
        val receipt = report.validatorReceipt ?: return false
        if (receipt.validatorVersion != UniAerContracts.SUPPORTED_VALIDATOR_VERSION) return false
        val expected = computeHmac(report, receipt.validatorVersion)
        val actual = hexToBytes(receipt.receiptDigest) ?: return false
        return MessageDigest.isEqual(expected, actual)
    }

    fun asVerifyOnly(): ReceiptVerifier = object : ReceiptVerifier {
        override fun verify(report: RuntimeValidationReport): Boolean = this@ValidatorReceiptAuthority.verify(report)
    }

    private fun computeHmac(report: RuntimeValidationReport, validatorVersion: String): ByteArray {
        val baos = ByteArrayOutputStream()
        DataOutputStream(baos).use { out ->
            writeString(out, validatorVersion)
            writeString(out, report.schemaVersion)
            writeString(out, report.proposalId)
            writeString(out, report.proposalVersion)
            writeString(out, report.catalogueVersion)
            writeString(out, report.policyVersion)
            writeString(out, report.targetLevel.name)
            writeString(out, report.targetArrangement.name)
            writeString(out, report.disposition.name)
            writeString(out, report.fallbackLevel.name)
            writeString(out, report.explanationReason)
            out.writeInt(report.normalizedOperations.size)
            for (op in report.normalizedOperations) {
                writeString(out, op.operationId)
                writeString(out, op.opType.name)
                writeString(out, op.targetComponentId)
                writeString(out, op.targetRecordId)
                writeNullableString(out, op.variant)
                writeNullableInt(out, op.priorityRank)
                writeNullableBoolean(out, op.expanded)
                writeNullableString(out, op.groupKey)
                writeNullableString(out, op.annotationText)
                writeNullableString(out, op.tone)
                out.writeBoolean(op.reversible)
            }
        }
        val mac = Mac.getInstance(HMAC_ALGORITHM)
        mac.init(keySpec)
        return mac.doFinal(baos.toByteArray())
    }

    private fun writeString(out: DataOutputStream, value: String) {
        val bytes = value.toByteArray(Charsets.UTF_8)
        out.writeInt(bytes.size)
        out.write(bytes)
    }

    private fun writeNullableString(out: DataOutputStream, value: String?) {
        if (value == null) {
            out.writeByte(0)
        } else {
            out.writeByte(1)
            writeString(out, value)
        }
    }

    private fun writeNullableInt(out: DataOutputStream, value: Int?) {
        if (value == null) {
            out.writeByte(0)
        } else {
            out.writeByte(1)
            out.writeInt(value)
        }
    }

    private fun writeNullableBoolean(out: DataOutputStream, value: Boolean?) {
        if (value == null) {
            out.writeByte(0)
        } else {
            out.writeByte(1)
            out.writeBoolean(value)
        }
    }

    private fun hexToBytes(hex: String): ByteArray? {
        if (hex.length % 2 != 0) return null
        return try {
            ByteArray(hex.length / 2) { i -> hex.substring(i * 2, i * 2 + 2).toInt(16).toByte() }
        } catch (_: NumberFormatException) {
            null
        }
    }

    companion object {
        private const val HMAC_ALGORITHM = "HmacSHA256"
        private const val MIN_KEY_BYTES = 32

        private fun generateSecretKey(): ByteArray = ByteArray(MIN_KEY_BYTES).also { SecureRandom().nextBytes(it) }
    }
}

/**
 * Trusted composition root owning the process-scoped validator signing key.
 * Exposes ONLY verify-only [ReceiptVerifier] publicly; signing stays internal to trusted validators.
 */
object TrustedValidatorBoundary {
    private val authority = ValidatorReceiptAuthority()
    private val verifyOnlyHandle = authority.asVerifyOnly()

    fun verifier(): ReceiptVerifier = verifyOnlyHandle

    internal fun signValidatedReport(report: RuntimeValidationReport): RuntimeValidationReport =
        authority.sign(report)
}

/** Pure P4.0 contract invariants (P4-INV-01..05). */
object UniAerContracts {
    const val SUPPORTED_SCHEMA_MAJOR: Int = 0
    const val SUPPORTED_VALIDATOR_VERSION: String = "0.1.0"

    fun isAdmissibleDisposition(disposition: RuntimeDisposition): Boolean =
        disposition == RuntimeDisposition.ACCEPT || disposition == RuntimeDisposition.ACCEPT_WITH_RESTRICTIONS

    fun canAdmit(report: RuntimeValidationReport): Boolean =
        isAdmissibleDisposition(report.disposition) &&
            TrustedValidatorBoundary.verifier().verify(report) &&
            report.fallbackLevel == ExperienceLevel.L0 &&
            report.normalizedOperations.all { it.reversible }

    fun isConfirmationValid(
        envelope: ConfirmationEnvelope,
        report: RuntimeValidationReport,
        requiredScope: String,
        nowEpochMs: Long
    ): Boolean =
        envelope.hostAuthorized &&
            envelope.proposalId == report.proposalId &&
            envelope.proposalVersion == report.proposalVersion &&
            envelope.targetScope == requiredScope &&
            envelope.expiresAtEpochMs > nowEpochMs

    fun failClosedToL0(
        current: UniAerRuntimeState,
        proposalId: String,
        taskReference: String,
        failureClass: RuntimeFailureClass,
        reason: String,
        nowEpochMs: Long
    ): UniAerDecision.FallbackL0 {
        val event = UniAerEvent(
            eventType = RuntimeEventType.FAILED,
            proposalId = proposalId,
            taskReference = taskReference,
            level = ExperienceLevel.L0,
            detail = "${failureClass.name}: $reason",
            timestampEpochMs = nowEpochMs
        )
        val nextState = current.copy(
            activeLevel = ExperienceLevel.L0,
            activeArrangement = Arrangement.Workbench,
            activeProposalId = null,
            activeOperations = emptyList(),
            events = current.events + event
        )
        return UniAerDecision.FallbackL0(
            state = nextState,
            failureClass = failureClass,
            reason = reason,
            events = listOf(event)
        )
    }
}
