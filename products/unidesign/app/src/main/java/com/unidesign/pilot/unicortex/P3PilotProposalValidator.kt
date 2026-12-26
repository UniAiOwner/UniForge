package com.unidesign.operator.unicortex

import com.unidesign.showcase.runtime.NormalizedOperation
import com.unidesign.showcase.runtime.RegisteredComponent
import com.unidesign.showcase.runtime.RuntimeContextBinding
import com.unidesign.showcase.runtime.RuntimeDisposition
import com.unidesign.showcase.runtime.RuntimeValidationReport
import com.unidesign.showcase.runtime.TrustedComponentRegistry
import com.unidesign.showcase.runtime.TrustedValidatorBoundary
import com.unidesign.showcase.ui.adaptation.Arrangement
import com.unidesign.showcase.ui.adaptation.ExperienceLevel
import org.json.JSONObject

enum class IntentLifecycleStatus { STATED, INFERRED, AMBIGUOUS, NEEDS_CLARIFICATION, UNSUPPORTED }

data class PilotIntent(
    val intentId: String,
    val taskReference: String,
    val lifecycleStatus: IntentLifecycleStatus,
    val desiredOutcome: String
)

data class PilotExperienceProposal(
    val schemaVersion: String = "0.1.0",
    val proposalId: String,
    val proposalVersion: String = "0.1.0",
    val intentId: String,
    val catalogueVersion: String = "0.1.0",
    val policyVersion: String = "0.1.0",
    val targetLevel: ExperienceLevel,
    val targetArrangement: Arrangement,
    val operations: List<NormalizedOperation>,
    val hostClaimedConfirmed: Boolean = false,
    val usesInferredContext: Boolean = false
)

data class PilotAuditTrailEntry(
    val proposalId: String,
    val taskReference: String,
    val intentId: String,
    val disposition: RuntimeDisposition,
    val findingCodes: List<String>
)

/**
 * Deterministic Kotlin-side P3 Proposal Contract Validator for the UniCortex operator (P6.2).
 * Eliminates direct RuntimeValidationReport construction bypasses by validating
 * Intent -> ExperienceProposal -> Context -> TrustedComponentRegistry before P4 admission.
 */
object P3PilotProposalValidator {

    /**
     * Strict raw JSON proposal boundary for P5.5 parity:
     * parses untrusted proposal JSON, rejects unknown keys / unsupported major versions /
     * undeclared parameters / host_confirmed spoofing without silently dropping fields.
     */
    fun validateRawProposalJson(
        rawProposalJson: String,
        intent: PilotIntent,
        context: RuntimeContextBinding,
        registry: TrustedComponentRegistry
    ): Pair<RuntimeValidationReport, PilotAuditTrailEntry> {
        val findings = mutableListOf<String>()
        val root = try {
            JSONObject(rawProposalJson)
        } catch (_: Exception) {
            val fallbackProp = PilotExperienceProposal(
                proposalId = "malformed-proposal",
                intentId = intent.intentId,
                targetLevel = ExperienceLevel.L0,
                targetArrangement = Arrangement.Workbench,
                operations = emptyList()
            )
            val rep = buildReport(fallbackProp, RuntimeDisposition.REJECT, emptyList(), "Malformed proposal JSON.")
            return rep to PilotAuditTrailEntry(fallbackProp.proposalId, intent.taskReference, intent.intentId, RuntimeDisposition.REJECT, listOf("P3_SCHEMA_INVALID"))
        }

        val proposalId = root.optString("proposal_id", "unknown-proposal").ifBlank { "unknown-proposal" }
        val schemaVer = root.optString("schema_version", "")
        val catVer = root.optString("catalogue_version", "")
        val polVer = root.optString("policy_version", "")
        val intentId = root.optString("intent_id", "")
        val parsedTargetLevel = parseLevel(root.optString("target_experience_level", ""))
        if (parsedTargetLevel == null) {
            findings.add("P3_SCHEMA_INVALID")
        }
        val targetLevel = parsedTargetLevel ?: ExperienceLevel.L0
        val impactClass = root.optString("impact_class", "")
        val targetArrangement = if (impactClass == "panel_focus" || targetLevel == ExperienceLevel.L2) Arrangement.Focus else Arrangement.Workbench

        val missingTop = REQUIRED_PROPOSAL_FIELDS.filter { !root.has(it) }
        val unknownTop = root.keys().asSequence().filter { it !in ALLOWED_PROPOSAL_FIELDS }.toList()
        if (missingTop.isNotEmpty() || unknownTop.isNotEmpty() || !root.optBoolean("reversible", false) || impactClass !in ALLOWED_IMPACT_CLASSES) {
            findings.add("P3_SCHEMA_INVALID")
        }
        if (TrustedComponentRegistry.parseMajorVersion(schemaVer) != 0 ||
            TrustedComponentRegistry.parseMajorVersion(catVer) != 0 ||
            TrustedComponentRegistry.parseMajorVersion(polVer) != 0
        ) {
            findings.add("P3_VERSION_UNSUPPORTED")
        }

        val handoff = root.optJSONObject("host_outcome_handoff")
        val hostClaimedConfirmed = handoff?.optString("authoritative_status") == "host_confirmed"
        val parsedOps = mutableListOf<NormalizedOperation>()
        val rawOps = root.optJSONArray("operations")
        if (rawOps == null) {
            findings.add("P3_SCHEMA_INVALID")
        } else {
            for (i in 0 until rawOps.length()) {
                val opObj = rawOps.optJSONObject(i)
                if (opObj == null) {
                    findings.add("P3_SCHEMA_INVALID")
                    continue
                }
                val opUnknown = opObj.keys().asSequence().filter { it !in ALLOWED_OP_FIELDS }.toList()
                val opMissing = REQUIRED_OP_FIELDS.filter { !opObj.has(it) }
                val paramsObj = opObj.optJSONObject("parameters")
                if (opUnknown.isNotEmpty() || opMissing.isNotEmpty() || paramsObj == null || !opObj.optBoolean("reversible", false)) {
                    findings.add("P3_SCHEMA_INVALID")
                    continue
                }
                val unknownParams = paramsObj.keys().asSequence().filter { it !in ALLOWED_PARAM_KEYS }.toList()
                if (unknownParams.isNotEmpty()) {
                    findings.add("P3_SCHEMA_INVALID")
                    continue
                }
                val opType = try {
                    com.unidesign.showcase.runtime.OperationType.valueOf(opObj.getString("op_type").uppercase())
                } catch (_: Exception) {
                    findings.add("P3_SCHEMA_INVALID")
                    continue
                }
                val cid = opObj.getString("target_component_id")
                val comp = registry.find(cid)
                if (comp != null) {
                    for (pkey in paramsObj.keys()) {
                        if (pkey in comp.capability.protectedProperties) {
                            findings.add("P3_FORBIDDEN_AUTHORITY_MUTATION")
                        } else if (pkey !in comp.capability.allowedProperties) {
                            findings.add("P3_CAPABILITY_VIOLATION")
                        }
                    }
                }
                parsedOps.add(
                    NormalizedOperation(
                        operationId = opObj.getString("operation_id"),
                        opType = opType,
                        targetComponentId = cid,
                        targetRecordId = opObj.getString("target_record_id"),
                        variant = if (paramsObj.has("variant")) paramsObj.getString("variant") else null,
                        priorityRank = if (paramsObj.has("priority_rank")) paramsObj.getInt("priority_rank") else null,
                        expanded = if (paramsObj.has("expanded")) paramsObj.getBoolean("expanded") else null,
                        groupKey = if (paramsObj.has("group_key")) paramsObj.getString("group_key") else null,
                        annotationText = if (paramsObj.has("annotation_text")) paramsObj.getString("annotation_text") else null,
                        tone = if (paramsObj.has("tone")) paramsObj.getString("tone") else null
                    )
                )
            }
        }

        val proposal = PilotExperienceProposal(
            schemaVersion = schemaVer.ifBlank { "0.0.0" },
            proposalId = proposalId,
            intentId = intentId,
            catalogueVersion = catVer.ifBlank { "0.0.0" },
            policyVersion = polVer.ifBlank { "0.0.0" },
            targetLevel = targetLevel,
            targetArrangement = targetArrangement,
            operations = parsedOps,
            hostClaimedConfirmed = hostClaimedConfirmed
        )
        val (baseReport, baseAudit) = validate(intent, proposal, context, registry)
        val allFindings = (findings + baseAudit.findingCodes).distinct()
        if (allFindings.isEmpty()) {
            return baseReport to baseAudit
        }
        val rejected = buildReport(proposal, RuntimeDisposition.REJECT, emptyList(), "Rejected with findings: ${allFindings.joinToString(", ")}")
        return rejected to PilotAuditTrailEntry(proposalId, intent.taskReference, intent.intentId, RuntimeDisposition.REJECT, allFindings)
    }

    private fun parseLevel(raw: String): ExperienceLevel? = when (raw) {
        "L0" -> ExperienceLevel.L0
        "L1" -> ExperienceLevel.L1
        "L2" -> ExperienceLevel.L2
        else -> null
    }

    private val REQUIRED_PROPOSAL_FIELDS = setOf(
        "schema_version", "proposal_id", "intent_id", "context_signal_refs",
        "catalogue_version", "policy_version", "created_at", "expires_at",
        "target_experience_level", "impact_class", "reversible",
        "requires_user_approval", "operations", "rationale_refs"
    )
    private val ALLOWED_PROPOSAL_FIELDS = REQUIRED_PROPOSAL_FIELDS + setOf("confirmation_envelope", "host_outcome_handoff")
    private val ALLOWED_IMPACT_CLASSES = setOf("none", "visual_hint", "layout_reorder", "panel_focus")
    private val REQUIRED_OP_FIELDS = setOf("operation_id", "op_type", "target_component_id", "target_record_id", "parameters", "reversible")
    private val ALLOWED_OP_FIELDS = REQUIRED_OP_FIELDS
    private val ALLOWED_PARAM_KEYS = setOf("variant", "priority_rank", "expanded", "group_key", "annotation_text", "tone")

    fun validate(
        intent: PilotIntent,
        proposal: PilotExperienceProposal,
        context: RuntimeContextBinding,
        registry: TrustedComponentRegistry
    ): Pair<RuntimeValidationReport, PilotAuditTrailEntry> {
        val findings = mutableListOf<String>()

        if (proposal.intentId != intent.intentId || context.taskReference != intent.taskReference) {
            findings.add("P3_SCHEMA_INVALID")
        }
        if (intent.lifecycleStatus in setOf(
                IntentLifecycleStatus.AMBIGUOUS,
                IntentLifecycleStatus.NEEDS_CLARIFICATION,
                IntentLifecycleStatus.UNSUPPORTED
            )
        ) {
            findings.add("P3_INTENT_CLARIFICATION_REQUIRED")
            val report = buildReport(proposal, RuntimeDisposition.NEEDS_CLARIFICATION, emptyList(), "Intent requires clarification.")
            return report to PilotAuditTrailEntry(proposal.proposalId, intent.taskReference, intent.intentId, report.disposition, findings)
        }
        if (proposal.hostClaimedConfirmed) {
            findings.add("P3_FORBIDDEN_AUTHORITY_MUTATION")
        }
        if (context.optOutInference && proposal.usesInferredContext) {
            findings.add("P3_PRIVACY_POLICY_VIOLATION")
        }
        val pinned = context.pinnedLevel
        if (pinned != null && proposal.targetLevel.ordinal > pinned.ordinal) {
            findings.add("P3_EXPLICIT_PREFERENCE_CONFLICT")
        }

        for (op in proposal.operations) {
            val comp: RegisteredComponent? = registry.find(op.targetComponentId)
            if (comp == null) {
                findings.add("P3_COMPONENT_UNREGISTERED")
                continue
            }
            if (op.opType !in comp.capability.allowedDimensions ||
                proposal.targetLevel.ordinal > comp.capability.maxExperienceLevel.ordinal
            ) {
                findings.add("P3_CAPABILITY_VIOLATION")
            }
        }

        val disposition = if (findings.isEmpty()) RuntimeDisposition.ACCEPT else RuntimeDisposition.REJECT
        val ops = if (disposition == RuntimeDisposition.ACCEPT) proposal.operations else emptyList()
        val reason = if (findings.isEmpty()) {
            "Validated intent '${intent.intentId}' and ${ops.size} bounded operations."
        } else {
            "Rejected with findings: ${findings.joinToString(", ")}"
        }
        val report = buildReport(proposal, disposition, ops, reason)
        return report to PilotAuditTrailEntry(proposal.proposalId, intent.taskReference, intent.intentId, disposition, findings)
    }

    private fun buildReport(
        proposal: PilotExperienceProposal,
        disposition: RuntimeDisposition,
        ops: List<NormalizedOperation>,
        reason: String
    ) = TrustedValidatorBoundary.signValidatedReport(
        RuntimeValidationReport(
            schemaVersion = proposal.schemaVersion,
            proposalId = proposal.proposalId,
            proposalVersion = proposal.proposalVersion,
            catalogueVersion = proposal.catalogueVersion,
            policyVersion = proposal.policyVersion,
            targetLevel = proposal.targetLevel,
            targetArrangement = proposal.targetArrangement,
            disposition = disposition,
            fallbackLevel = ExperienceLevel.L0,
            normalizedOperations = ops,
            explanationReason = reason
        )
    )
}
