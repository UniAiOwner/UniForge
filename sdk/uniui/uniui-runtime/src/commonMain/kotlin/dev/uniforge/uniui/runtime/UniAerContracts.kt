package dev.uniforge.uniui.runtime

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ContinuityState
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel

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
    private val keyBytes = secretKeyBytes.copyOf()

    init {
        require(secretKeyBytes.size >= MIN_KEY_BYTES) { "HMAC key must be at least $MIN_KEY_BYTES bytes" }
    }

    fun sign(
        report: RuntimeValidationReport,
        validatorVersion: String = UniAerContracts.SUPPORTED_VALIDATOR_VERSION
    ): RuntimeValidationReport {
        val macBytes = computeHmac(report, validatorVersion)
        val hex = macBytes.toHexString()
        return report.copy(validatorReceipt = ValidatorReceipt(validatorVersion, hex))
    }

    override fun verify(report: RuntimeValidationReport): Boolean {
        val receipt = report.validatorReceipt ?: return false
        if (receipt.validatorVersion != UniAerContracts.SUPPORTED_VALIDATOR_VERSION) return false
        val expected = computeHmac(report, receipt.validatorVersion)
        val actual = hexToBytes(receipt.receiptDigest) ?: return false
        return constantTimeEquals(expected, actual)
    }

    fun asVerifyOnly(): ReceiptVerifier = object : ReceiptVerifier {
        override fun verify(report: RuntimeValidationReport): Boolean = this@ValidatorReceiptAuthority.verify(report)
    }

    private fun computeHmac(report: RuntimeValidationReport, validatorVersion: String): ByteArray {
        val writer = ByteWriter()
        writer.writeString(validatorVersion)
        writer.writeString(report.schemaVersion)
        writer.writeString(report.proposalId)
        writer.writeString(report.proposalVersion)
        writer.writeString(report.catalogueVersion)
        writer.writeString(report.policyVersion)
        writer.writeString(report.targetLevel.name)
        writer.writeString(report.targetArrangement.name)
        writer.writeString(report.disposition.name)
        writer.writeString(report.fallbackLevel.name)
        writer.writeString(report.explanationReason)
        writer.writeInt(report.normalizedOperations.size)
        for (op in report.normalizedOperations) {
            writer.writeString(op.operationId)
            writer.writeString(op.opType.name)
            writer.writeString(op.targetComponentId)
            writer.writeString(op.targetRecordId)
            writer.writeNullableString(op.variant)
            writer.writeNullableInt(op.priorityRank)
            writer.writeNullableBoolean(op.expanded)
            writer.writeNullableString(op.groupKey)
            writer.writeNullableString(op.annotationText)
            writer.writeNullableString(op.tone)
            writer.writeBoolean(op.reversible)
        }
        return hmacSha256(keyBytes, writer.toByteArray())
    }

    private fun hmacSha256(key: ByteArray, message: ByteArray): ByteArray {
        val blockSize = 64
        val normalizedKey = if (key.size > blockSize) sha256(key) else key
        val paddedKey = ByteArray(blockSize)
        normalizedKey.copyInto(paddedKey)

        val oKeyPad = ByteArray(blockSize) { i -> (paddedKey[i].toInt() xor 0x5c).toByte() }
        val iKeyPad = ByteArray(blockSize) { i -> (paddedKey[i].toInt() xor 0x36).toByte() }

        val innerInput = ByteArray(blockSize + message.size)
        iKeyPad.copyInto(innerInput, 0)
        message.copyInto(innerInput, blockSize)
        val innerHash = sha256(innerInput)

        val outerInput = ByteArray(blockSize + innerHash.size)
        oKeyPad.copyInto(outerInput, 0)
        innerHash.copyInto(outerInput, blockSize)
        return sha256(outerInput)
    }

    private fun constantTimeEquals(a: ByteArray, b: ByteArray): Boolean {
        if (a.size != b.size) return false
        var diff = 0
        for (i in a.indices) {
            diff = diff or (a[i].toInt() xor b[i].toInt())
        }
        return diff == 0
    }

    private fun ByteArray.toHexString(): String {
        val hexChars = "0123456789abcdef"
        val out = StringBuilder(size * 2)
        for (b in this) {
            val v = b.toInt() and 0xFF
            out.append(hexChars[v ushr 4])
            out.append(hexChars[v and 0x0F])
        }
        return out.toString()
    }

    private fun hexToBytes(hex: String): ByteArray? {
        if (hex.length % 2 != 0) return null
        return try {
            ByteArray(hex.length / 2) { i -> hex.substring(i * 2, i * 2 + 2).toInt(16).toByte() }
        } catch (_: NumberFormatException) {
            null
        }
    }

    private class ByteWriter {
        private var buffer = ByteArray(256)
        private var size = 0

        fun writeByte(value: Int) {
            ensureCapacity(1)
            buffer[size++] = value.toByte()
        }

        fun writeBoolean(value: Boolean) {
            writeByte(if (value) 1 else 0)
        }

        fun writeInt(value: Int) {
            ensureCapacity(4)
            buffer[size++] = (value ushr 24).toByte()
            buffer[size++] = (value ushr 16).toByte()
            buffer[size++] = (value ushr 8).toByte()
            buffer[size++] = value.toByte()
        }

        fun writeBytes(bytes: ByteArray) {
            ensureCapacity(bytes.size)
            bytes.copyInto(buffer, size)
            size += bytes.size
        }

        fun writeString(value: String) {
            val bytes = value.encodeToByteArray()
            writeInt(bytes.size)
            writeBytes(bytes)
        }

        fun writeNullableString(value: String?) {
            if (value == null) {
                writeByte(0)
            } else {
                writeByte(1)
                writeString(value)
            }
        }

        fun writeNullableInt(value: Int?) {
            if (value == null) {
                writeByte(0)
            } else {
                writeByte(1)
                writeInt(value)
            }
        }

        fun writeNullableBoolean(value: Boolean?) {
            if (value == null) {
                writeByte(0)
            } else {
                writeByte(1)
                writeBoolean(value)
            }
        }

        fun toByteArray(): ByteArray = buffer.copyOf(size)

        private fun ensureCapacity(additional: Int) {
            val required = size + additional
            if (required <= buffer.size) return
            var newSize = buffer.size * 2
            while (newSize < required) {
                newSize *= 2
            }
            buffer = buffer.copyOf(newSize)
        }
    }

    companion object {
        private const val MIN_KEY_BYTES = 32

        private fun generateSecretKey(): ByteArray = secureRandomBytes(MIN_KEY_BYTES)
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

    fun signValidatedReport(report: RuntimeValidationReport): RuntimeValidationReport =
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
