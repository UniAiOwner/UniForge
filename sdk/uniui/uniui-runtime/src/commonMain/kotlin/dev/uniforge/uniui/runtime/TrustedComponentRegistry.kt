package dev.uniforge.uniui.runtime

import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

enum class ComponentLifecycleStatus {
    ACTIVE,
    DEPRECATED,
    EXPERIMENTAL_NON_SHARED;

    companion object {
        fun fromContractValue(raw: String): ComponentLifecycleStatus? = when (raw) {
            "active" -> ACTIVE
            "deprecated" -> DEPRECATED
            "experimental_non_shared" -> EXPERIMENTAL_NON_SHARED
            else -> null
        }
    }
}

data class ComponentCapability(
    val allowedDimensions: Set<OperationType>,
    val allowedVariants: Set<String>,
    val allowedProperties: Set<String>,
    val protectedProperties: Set<String>,
    val reorderable: Boolean,
    val hideable: Boolean,
    val maxExperienceLevel: ExperienceLevel
)

data class RegisteredComponent(
    val componentId: String,
    val componentType: String,
    val semanticVersion: String,
    val contractVersion: String,
    val platformSupport: Set<String>,
    val lifecycleStatus: ComponentLifecycleStatus,
    val sharedConformanceEvidenced: Boolean,
    val capability: ComponentCapability
)

sealed interface RegistryResolutionResult {
    data class Resolved(val components: List<RegisteredComponent>) : RegistryResolutionResult
    data class Rejected(
        val failureClass: RuntimeFailureClass,
        val reason: String
    ) : RegistryResolutionResult
}

/**
 * P4.1 Trusted Component Registry & Version Resolver.
 * Parses the canonical P2/P3 JSON catalogue and enforces fail-closed version, lifecycle,
 * platform, and capability bounds.
 */
class TrustedComponentRegistry(
    val schemaVersion: String,
    val catalogueVersion: String,
    private val components: Map<String, RegisteredComponent>
) {
    fun find(componentId: String): RegisteredComponent? = components[componentId]

    fun allComponentIds(): Set<String> = components.keys

    fun resolveForReport(
        report: RuntimeValidationReport,
        platformId: String
    ): RegistryResolutionResult {
        val reportSchemaMajor = parseMajorVersion(report.schemaVersion)
        val registrySchemaMajor = parseMajorVersion(schemaVersion)
        if (reportSchemaMajor == null || reportSchemaMajor != registrySchemaMajor) {
            return RegistryResolutionResult.Rejected(
                RuntimeFailureClass.VERSION_MISMATCH,
                "Schema major version mismatch: report=${report.schemaVersion}, registry=$schemaVersion"
            )
        }

        val reportCatMajor = parseMajorVersion(report.catalogueVersion)
        val registryCatMajor = parseMajorVersion(catalogueVersion)
        if (reportCatMajor == null || reportCatMajor != registryCatMajor) {
            return RegistryResolutionResult.Rejected(
                RuntimeFailureClass.VERSION_MISMATCH,
                "Catalogue major version mismatch: report=${report.catalogueVersion}, registry=$catalogueVersion"
            )
        }

        val reportPolicyMajor = parseMajorVersion(report.policyVersion)
        if (reportPolicyMajor == null || reportPolicyMajor != UniAerContracts.SUPPORTED_SCHEMA_MAJOR) {
            return RegistryResolutionResult.Rejected(
                RuntimeFailureClass.VERSION_MISMATCH,
                "Policy major version unsupported: ${report.policyVersion}"
            )
        }

        val resolved = mutableListOf<RegisteredComponent>()
        for (op in report.normalizedOperations) {
            val comp = components[op.targetComponentId]
                ?: return RegistryResolutionResult.Rejected(
                    RuntimeFailureClass.REGISTRY_REJECTED,
                    "Unknown component '${op.targetComponentId}'"
                )

            val compContractMajor = parseMajorVersion(comp.contractVersion)
            if (compContractMajor == null || compContractMajor != UniAerContracts.SUPPORTED_SCHEMA_MAJOR) {
                return RegistryResolutionResult.Rejected(
                    RuntimeFailureClass.VERSION_MISMATCH,
                    "Component '${comp.componentId}' contractVersion '${comp.contractVersion}' is incompatible"
                )
            }
            if (comp.lifecycleStatus != ComponentLifecycleStatus.ACTIVE) {
                return RegistryResolutionResult.Rejected(
                    RuntimeFailureClass.REGISTRY_REJECTED,
                    "Component '${comp.componentId}' is ${comp.lifecycleStatus.name}"
                )
            }
            if (!comp.sharedConformanceEvidenced) {
                return RegistryResolutionResult.Rejected(
                    RuntimeFailureClass.REGISTRY_REJECTED,
                    "Component '${comp.componentId}' lacks shared conformance evidence"
                )
            }
            if (platformId !in comp.platformSupport) {
                return RegistryResolutionResult.Rejected(
                    RuntimeFailureClass.REGISTRY_REJECTED,
                    "Component '${comp.componentId}' does not support platform '$platformId'"
                )
            }

            val cap = comp.capability
            if (op.opType !in cap.allowedDimensions) {
                return RegistryResolutionResult.Rejected(
                    RuntimeFailureClass.REGISTRY_REJECTED,
                    "Operation '${op.opType}' not allowed for '${comp.componentId}'"
                )
            }
            if (op.opType == OperationType.PRIORITIZE && !cap.reorderable) {
                return RegistryResolutionResult.Rejected(
                    RuntimeFailureClass.REGISTRY_REJECTED,
                    "Component '${comp.componentId}' is not reorderable"
                )
            }
            if (report.targetLevel.ordinal > cap.maxExperienceLevel.ordinal) {
                return RegistryResolutionResult.Rejected(
                    RuntimeFailureClass.REGISTRY_REJECTED,
                    "Level '${report.targetLevel}' exceeds max '${cap.maxExperienceLevel}' for '${comp.componentId}'"
                )
            }
            if (op.variant != null && op.variant !in cap.allowedVariants) {
                return RegistryResolutionResult.Rejected(
                    RuntimeFailureClass.REGISTRY_REJECTED,
                    "Variant '${op.variant}' not allowed for '${comp.componentId}'"
                )
            }
            resolved.add(comp)
        }
        return RegistryResolutionResult.Resolved(resolved)
    }

    companion object {
        fun parseMajorVersion(version: String): Int? {
            val parts = version.split(".")
            if (parts.size != 3) return null
            return parts[0].toIntOrNull()
        }

        fun fromCatalogueJson(jsonText: String): TrustedComponentRegistry {
            val root = Json.parseToJsonElement(jsonText).jsonObject
            val schemaVer = root.requireString("schema_version")
            val catalogueVer = root.requireString("catalogue_version")
            val rawComponents = root["components"]?.jsonArray
                ?: throw IllegalArgumentException("Missing 'components' array")
            val map = linkedMapOf<String, RegisteredComponent>()

            for (element in rawComponents) {
                val comp = parseComponent(element.jsonObject)
                map[comp.componentId] = comp
            }
            return TrustedComponentRegistry(schemaVer, catalogueVer, map)
        }

        private fun parseComponent(obj: JsonObject): RegisteredComponent {
            val capObj = obj["capability"]?.jsonObject
                ?: throw IllegalArgumentException("Missing 'capability' object")
            val rawLifecycle = obj.requireString("lifecycle_status")
            val lifecycle = ComponentLifecycleStatus.fromContractValue(rawLifecycle)
                ?: throw IllegalArgumentException("Unsupported lifecycle_status: $rawLifecycle")

            val dims = parseStringSet(capObj.requireArray("allowed_dimensions"))
                .map { OperationType.valueOf(it.uppercase()) }
                .toSet()

            val capability = ComponentCapability(
                allowedDimensions = dims,
                allowedVariants = parseStringSet(capObj.requireArray("allowed_variants")),
                allowedProperties = parseStringSet(capObj.requireArray("allowed_properties")),
                protectedProperties = parseStringSet(capObj.requireArray("protected_properties")),
                reorderable = capObj.requireBoolean("reorderable"),
                hideable = capObj.requireBoolean("hideable"),
                maxExperienceLevel = ExperienceLevel.valueOf(capObj.requireString("max_experience_level"))
            )

            return RegisteredComponent(
                componentId = obj.requireString("component_id"),
                componentType = obj.requireString("component_type"),
                semanticVersion = obj.requireString("semantic_version"),
                contractVersion = obj.requireString("contract_version"),
                platformSupport = parseStringSet(obj.requireArray("platform_support")),
                lifecycleStatus = lifecycle,
                sharedConformanceEvidenced = obj.requireBoolean("shared_conformance_evidenced"),
                capability = capability
            )
        }

        private fun parseStringSet(arr: JsonArray): Set<String> {
            val out = linkedSetOf<String>()
            for (item in arr) {
                out.add(item.jsonPrimitive.content)
            }
            return out
        }

        private fun JsonObject.requireString(key: String): String =
            this[key]?.jsonPrimitive?.content
                ?: throw IllegalArgumentException("Missing string field '$key'")

        private fun JsonObject.requireBoolean(key: String): Boolean =
            this[key]?.jsonPrimitive?.boolean
                ?: throw IllegalArgumentException("Missing boolean field '$key'")

        private fun JsonObject.requireArray(key: String): JsonArray =
            this[key]?.jsonArray
                ?: throw IllegalArgumentException("Missing array field '$key'")
    }
}
