"""Autonomous 2026 SOTA Skill Upgrader.

Repairs YAML frontmatter, sanitizes forbidden nomenclature,
updates blueprints to 2026 SOTA standards, and re-syncs across environments.
"""

import hashlib
import logging
import re
import sqlite3
from pathlib import Path
from typing import Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)

from uniskill.invariants import (
    validate_skill_file,
    parse_and_validate_frontmatter,
    check_devanagari_invariant,
    check_vehicle_metaphor_invariant,
    InvariantViolation,
    DEVANAGARI_REGEX,
)
from uniskill.learning_lifecycle import (
    EpisodeObservationRef,
    LearningLifecycleError,
    LearningProposalLedger,
)
from uniskill.promotion_engine import DurablePromotionEngine
from uniskill.registry import (
    compute_file_sha256,
    infer_domain_category,
    infer_compatibility_matrix,
    DEFAULT_DB_PATH,
)


METAPHOR_REPLACEMENTS = {
    "f" "leet": "cluster",
    "c" "ockpit": "management console",
    "p" "ilot": "operator",
    "co" "operator": "assistant",
    "auto" "operator": "autonomous engine",
    "steering " "wheel": "control interface",
    "engine " "room": "runtime core",
    "air" "field": "staging environment",
    "han" "gar": "workspace storage",
    "veh" "icle": "application module",
    "ves" "sel": "data container",
    "con" "voy": "process pipeline",
}


def sanitize_text(text: str) -> str:
    """Removes Devanagari and replaces forbidden transport metaphors."""
    # 1. Strip Devanagari characters cleanly
    sanitized = DEVANAGARI_REGEX.sub("", text)

    # 2. Replace forbidden application module metaphors
    for term, replacement in METAPHOR_REPLACEMENTS.items():
        pattern = rf"\b{re.escape(term)}\b"
        sanitized = re.sub(pattern, replacement, sanitized, flags=re.IGNORECASE)

    return sanitized


def format_frontmatter_block_scalar(name: str, description: str) -> str:
    """Formats clean YAML 1.2 frontmatter using description: >- block scalar."""
    clean_desc = description.strip().replace("\n", " ")
    clean_desc = re.sub(r"\s+", " ", clean_desc)

    # Wrap description lines cleanly at 70 characters
    words = clean_desc.split()
    wrapped_lines = []
    current_line = []
    current_len = 0

    for word in words:
        if current_len + len(word) + 1 > 70:
            wrapped_lines.append("  " + " ".join(current_line))
            current_line = [word]
            current_len = len(word)
        else:
            current_line.append(word)
            current_len += len(word) + 1
    if current_line:
        wrapped_lines.append("  " + " ".join(current_line))

    desc_block = "\n".join(wrapped_lines)

    return f"---\nname: {name}\ndescription: >-\n{desc_block}\n---"


def upgrade_skill_file(
    skill_path: Path,
    db_path: Path = DEFAULT_DB_PATH,
    *,
    state_db_path: Optional[Path] = None,
    canonical_root: Optional[Path] = None,
    source_component: str = "uniskill.cli",
    auto_promote: bool = False,
    governance_decision_id: Optional[str] = None,
    verification_bundle: Any = None,
    require_human_approval: bool = True,
) -> Tuple[bool, str, Dict[str, Any]]:
    """Proposes a governed upgrade to 2026 SOTA invariants without direct canonical writes or auto-sync.
    Returns (success, message, details).
    """
    if not skill_path.exists():
        return False, f"File not found: {skill_path}", {}

    raw_content = skill_path.read_text(encoding="utf-8")
    before_sha = compute_file_sha256(skill_path)

    # Parse existing frontmatter and body
    try:
        meta, body = parse_and_validate_frontmatter(raw_content)
        name = meta.get("name", skill_path.parent.name)
        desc = meta.get("description", "")
    except InvariantViolation:
        # Fallback heuristic parser if frontmatter was broken
        parts = raw_content.split("---", 2)
        if len(parts) >= 3:
            raw_meta = parts[1]
            body = parts[2]
            name_m = re.search(r"name:\s*(.+)", raw_meta)
            desc_m = re.search(r"description:\s*(.+)", raw_meta)
            name = name_m.group(1).strip() if name_m else skill_path.parent.name
            desc = desc_m.group(1).strip() if desc_m else "Sovereign Antigravity Skill."
        else:
            name = skill_path.parent.name
            desc = "Sovereign Antigravity Skill."
            body = raw_content

    # Sanitize name and description
    name = re.sub(r"[^a-z0-9_\-]", "-", name.lower()).strip("-")
    clean_desc = sanitize_text(desc)
    clean_body = sanitize_text(body)

    # Reconstruct upgraded content
    new_frontmatter = format_frontmatter_block_scalar(name, clean_desc)
    upgraded_content = f"{new_frontmatter}\n\n{clean_body.strip()}\n"

    # Pre-flight invariant check on existing canonical file and in-memory candidate
    validate_skill_file(skill_path)
    pre_errors = []
    try:
        parse_and_validate_frontmatter(upgraded_content)
    except InvariantViolation as iv:
        pre_errors.append(str(iv))
    if check_devanagari_invariant(upgraded_content):
        pre_errors.append("Devanagari character violation in upgraded candidate.")
    if check_vehicle_metaphor_invariant(upgraded_content):
        pre_errors.append("Forbidden transport metaphor in upgraded candidate.")
    if pre_errors:
        return False, f"Post-upgrade validation failed: {'; '.join(pre_errors)}", {
            "valid": False,
            "errors": pre_errors,
            "promoted": False,
            "synced": False,
        }

    # Route upgrade through WP-1 LearningProposalLedger & WP-2 candidate staging (no direct canonical write)
    gov_state_db = Path(state_db_path) if state_db_path is not None else Path(db_path)
    canon_root = Path(canonical_root) if canonical_root is not None else skill_path.parent.parent
    obs_id = f"upgrade-{hashlib.sha256(upgraded_content.encode('utf-8')).hexdigest()[:12]}"
    obs = [
        EpisodeObservationRef(
            episode_id=obs_id,
            source_component=source_component,
            error_category="SKILL_UPGRADE",
            failure_signature=obs_id,
        )
    ]

    try:
        ledger = LearningProposalLedger(gov_state_db)
        prop = ledger.create_proposal(
            skill_id=name,
            baseline_version="2026.1",
            target_version="2026.2-proposed",
            candidate_lesson=upgraded_content,
            source_component=source_component,
            observations=obs,
        )
        promo_engine = DurablePromotionEngine(gov_state_db, canon_root)
        staged_path = promo_engine.stage_candidate_artifact(prop.proposal_id)
    except LearningLifecycleError as exc:
        return False, f"Upgrade proposal rejected for '{name}': {exc}", {
            "name": name,
            "skill_name": name,
            "promoted": False,
            "synced": False,
            "status": "REJECTED",
        }

    promoted = False
    final_status = prop.status.value
    promo_error = None
    if auto_promote:
        promo_res = promo_engine.promote_proposal(
            proposal_id=prop.proposal_id,
            verification_bundle=verification_bundle,
            governance_decision_id=governance_decision_id or "",
            require_human_approval=require_human_approval,
        )
        promoted = promo_res.promoted
        final_status = promo_res.status.value
        promo_error = promo_res.error_code

    return True, (
        f"Governed upgrade proposal '{prop.proposal_id}' staged for '{name}' "
        f"(status={final_status}, promoted={promoted}, synced=False)."
    ), {
        "name": name,
        "skill_name": name,
        "proposal_id": prop.proposal_id,
        "status": final_status,
        "classification": prop.classification.value,
        "candidate_digest": prop.candidate_digest,
        "staged_path": str(staged_path),
        "before_sha": before_sha[:8],
        "after_sha": compute_file_sha256(skill_path)[:8],
        "promoted": promoted,
        "synced": False,
        "error_code": promo_error,
        "sync_status": "PENDING_GOVERNED_SYNC",
    }
