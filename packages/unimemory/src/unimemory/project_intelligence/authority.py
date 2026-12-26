"""
UM-PIE Source Authority, Lifecycle Dimensions & Evidence-Based Transition Rules.

Enforces strict separation between:
  PlanStatus | ImplementationStatus | VerificationStatus | DeploymentStatus
Never confuses proposed with approved, approved with implemented, or implemented with verified.
"""

from __future__ import annotations

from typing import Literal, Set

SourceCategory = Literal[
    "PROJECT_VISION",
    "MASTER_PLAN",
    "ARCHITECTURE",
    "REQUIREMENT",
    "TECHNICAL_SPEC",
    "ADR",
    "TASK_PLAN",
    "IMPLEMENTATION_REPORT",
    "TEST_REPORT",
    "AUDIT_REPORT",
    "SOURCE_CODE",
    "GIT_COMMIT",
    "GIT_DIFF",
    "EXECUTION_OUTCOME",
]

PlanStatus = Literal["DRAFT", "PROPOSED", "APPROVED", "REJECTED", "SUPERSEDED", "DEPRECATED"]
ImplementationStatus = Literal["NOT_STARTED", "IN_PROGRESS", "IMPLEMENTED", "PARTIALLY_IMPLEMENTED", "BLOCKED", "REMOVED"]
VerificationStatus = Literal["NOT_VERIFIED", "TESTING", "VERIFIED", "FAILED", "VERIFICATION_BLOCKED"]
DeploymentStatus = Literal["NOT_DEPLOYED", "STAGED", "DEPLOYED", "ROLLED_BACK"]

PLAN_AUTHORITY_SOURCES: Set[str] = {
    "PROJECT_VISION",
    "MASTER_PLAN",
    "ARCHITECTURE",
    "REQUIREMENT",
    "TECHNICAL_SPEC",
    "MODULE_SPEC",
    "INTERFACE_SPEC",
    "ADR",
    "TASK_PLAN",
    "INVARIANT_DOC",
}

IMPLEMENTATION_AUTHORITY_SOURCES: Set[str] = {
    "SOURCE_CODE",
    "IMPLEMENTATION_REPORT",
    "GIT_COMMIT",
    "GIT_DIFF",
    "RELEASE_NOTE",
    "INCIDENT_REPORT",
    "MAINTENANCE_RECORD",
}

VERIFICATION_AUTHORITY_SOURCES: Set[str] = {
    "TEST_REPORT",
    "VERIFICATION_REPORT",
    "AUDIT_REPORT",
    "EXECUTION_OUTCOME",
}


def classify_source_category(relative_path: str, frontmatter: dict) -> str:
    """Deterministically classify a source file's category from frontmatter or path."""
    all_categories = PLAN_AUTHORITY_SOURCES | IMPLEMENTATION_AUTHORITY_SOURCES | VERIFICATION_AUTHORITY_SOURCES
    for key in ("source_type", "document_type"):
        explicit = str(frontmatter.get(key, "")).strip().upper()
        if explicit in all_categories:
            return explicit

    low = relative_path.lower()
    if low.endswith((".py", ".kt", ".kts", ".rs", ".ts", ".tsx", ".js", ".sql")):
        return "SOURCE_CODE"
    if "adr" in low or "decision" in low:
        return "ADR"
    if "vision" in low:
        return "PROJECT_VISION"
    if "invariant" in low:
        return "INVARIANT_DOC"
    if "release" in low:
        return "RELEASE_NOTE"
    if "incident" in low:
        return "INCIDENT_REPORT"
    if "maintenance" in low:
        return "MAINTENANCE_RECORD"
    if "event://univerify/" in low or ("verif" in low and "report" in low):
        return "VERIFICATION_REPORT"
    if "test" in low and ("report" in low or low.endswith(".json")):
        return "TEST_REPORT"
    if "audit" in low:
        return "AUDIT_REPORT"
    if "event://uniexec/" in low or ("impl" in low and "report" in low):
        return "IMPLEMENTATION_REPORT"
    if "wbs" in low or "task_plan" in low:
        return "TASK_PLAN"
    if "module" in low and "spec" in low:
        return "MODULE_SPEC"
    if ("interface" in low or "api" in low) and "spec" in low:
        return "INTERFACE_SPEC"
    if "master" in low or "plan" in low:
        return "MASTER_PLAN"
    if "arch" in low:
        return "ARCHITECTURE"
    if "req" in low:
        return "REQUIREMENT"
    if "spec" in low:
        return "TECHNICAL_SPEC"
    return "TECHNICAL_SPEC"


def determine_allowed_statuses(
    source_category: str,
    frontmatter: dict,
) -> tuple[str, str, str, list[str]]:
    """
    Compute `(plan_status, implementation_status, verification_status, authority_warnings)`
    strictly bounded by `source_category` authority.
    """
    warnings: list[str] = []
    raw_status = str(frontmatter.get("status", "")).strip().upper()
    approved_by = str(frontmatter.get("approved_by", "")).strip()

    plan_status = "PROPOSED"
    impl_status = "NOT_STARTED"
    ver_status = "NOT_VERIFIED"

    if source_category in PLAN_AUTHORITY_SOURCES:
        if raw_status == "APPROVED" and approved_by:
            plan_status = "APPROVED"
        elif raw_status == "APPROVED" and not approved_by:
            warnings.append("AUTHORITY_DENIED: Plan claims APPROVED without 'approved_by' evidence; kept PROPOSED.")
            plan_status = "PROPOSED"
        elif raw_status in ("DRAFT", "PROPOSED", "REJECTED", "DEPRECATED", "SUPERSEDED"):
            plan_status = raw_status

        if str(frontmatter.get("implementation_status", "")).upper() in ("IMPLEMENTED", "IN_PROGRESS"):
            warnings.append("AUTHORITY_DENIED: Plan source cannot establish implementation_status; kept NOT_STARTED.")
        if str(frontmatter.get("verification_status", "")).upper() == "VERIFIED":
            warnings.append("AUTHORITY_DENIED: Plan source cannot establish verification_status; kept NOT_VERIFIED.")

    elif source_category in IMPLEMENTATION_AUTHORITY_SOURCES:
        req_impl = str(frontmatter.get("implementation_status", "IMPLEMENTED")).upper()
        impl_status = req_impl if req_impl in ("IN_PROGRESS", "IMPLEMENTED", "PARTIALLY_IMPLEMENTED", "BLOCKED", "REMOVED") else "IMPLEMENTED"
        if str(frontmatter.get("verification_status", "")).upper() == "VERIFIED":
            warnings.append("AUTHORITY_DENIED: Implementation source cannot establish verification_status; kept NOT_VERIFIED.")

    elif source_category in VERIFICATION_AUTHORITY_SOURCES:
        req_ver = str(frontmatter.get("verification_status", raw_status or "VERIFIED")).upper()
        ver_status = req_ver if req_ver in ("TESTING", "VERIFIED", "FAILED", "VERIFICATION_BLOCKED") else "NOT_VERIFIED"

    return plan_status, impl_status, ver_status, warnings
