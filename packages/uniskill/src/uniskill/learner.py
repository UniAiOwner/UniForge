"""Governed Skill Learning Candidate Extractor (WP-3 P2).

Extracts candidate patterns from project dev_logs.txt and routes them through
the WP-1 LearningProposalLedger and WP-2 candidate staging — never appending
directly to canonical LESSONS_LEARNED.md or auto-syncing environments.
"""

import hashlib
import logging
from pathlib import Path
import re
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

from uniskill.learning_lifecycle import (
    EpisodeObservationRef,
    LearningLifecycleError,
    LearningProposalLedger,
)
from uniskill.promotion_engine import DurablePromotionEngine
from uniskill.registry import DEFAULT_DB_PATH, get_skill
from uniskill.router import route_skills_for_task


def parse_latest_dev_log(project_root: Path) -> Optional[Dict[str, str]]:
    """Extracts the latest session entry from dev_logs.txt."""
    log_file = project_root / "dev_logs.txt"
    if not log_file.exists():
        return None

    content = log_file.read_text(encoding="utf-8", errors="ignore")
    # Entries start with ## 📅 Date:
    entries = re.split(r"(?=## 📅 Date:)", content)
    valid_entries = [e.strip() for e in entries if e.strip().startswith("## 📅 Date:")]
    if not valid_entries:
        return None

    latest_entry = valid_entries[-1]
    title_match = re.search(r"## 📅 Date:\s*([^\n]+)", latest_entry)
    title = title_match.group(1).strip() if title_match else "Session Update"

    return {
        "title": title,
        "raw_text": latest_entry,
    }


def distill_lesson_into_skill(
    project_root: Path,
    target_skill_name: Optional[str] = None,
    db_path: Path = DEFAULT_DB_PATH,
    *,
    state_db_path: Optional[Path] = None,
    canonical_root: Optional[Path] = None,
    source_component: str = "uniskill.cli",
) -> Tuple[bool, str, Dict[str, Any]]:
    """Extracts latest dev_logs pattern and submits a governed WP-1 proposal (never direct-writes canonical skills)."""
    latest = parse_latest_dev_log(project_root)
    if not latest:
        return False, f"No dev_logs.txt found in {project_root}", {"promoted": False, "synced": False}

    skill_name = target_skill_name
    if not skill_name:
        routed = route_skills_for_task(latest["raw_text"], top_k=1, db_path=db_path)
        if not routed:
            return False, "Could not determine relevant skill for dev log content.", {"promoted": False, "synced": False}
        skill_name = routed[0]["skill_name"]

    skill = get_skill(skill_name, db_path=db_path)
    if not skill:
        return False, f"Target skill '{skill_name}' not found in catalog.", {"promoted": False, "synced": False}

    skill_file = Path(skill["file_path"])
    skill_dir = skill_file.parent
    canon_root = canonical_root or skill_dir.parent

    if state_db_path is None:
        from unibus.contracts import resolve_gov_dir

        gov_state_db = resolve_gov_dir(project_root) / "state.db"
    else:
        gov_state_db = Path(state_db_path)

    entry_formatted = (
        f"### Lesson from {project_root.name} ({latest['title']})\n"
        f"{latest['raw_text']}\n"
    )
    obs_id = f"devlog-{hashlib.sha256(latest['raw_text'].encode('utf-8')).hexdigest()[:12]}"
    obs = [
        EpisodeObservationRef(
            episode_id=obs_id,
            source_component=source_component,
            error_category="DEV_LOG",
            failure_signature=obs_id,
        )
    ]

    try:
        ledger = LearningProposalLedger(gov_state_db)
        prop = ledger.create_proposal(
            skill_id=skill_name,
            baseline_version=str(skill.get("version") or "1.0.0"),
            target_version="1.0.1-proposed",
            candidate_lesson=entry_formatted,
            source_component=source_component,
            observations=obs,
        )
        promo_engine = DurablePromotionEngine(gov_state_db, canon_root)
        staged_path = promo_engine.stage_candidate_artifact(prop.proposal_id)
    except LearningLifecycleError as exc:
        return False, f"Candidate rejected for '{skill_name}': {exc}", {
            "skill_name": skill_name,
            "project": project_root.name,
            "promoted": False,
            "synced": False,
            "status": "REJECTED",
        }

    return True, (
        f"Governed proposal '{prop.proposal_id}' created for '{skill_name}' "
        f"(status={prop.status.value}, promoted=False, synced=False)."
    ), {
        "skill_name": skill_name,
        "project": project_root.name,
        "proposal_id": prop.proposal_id,
        "status": prop.status.value,
        "classification": prop.classification.value,
        "candidate_digest": prop.candidate_digest,
        "staged_path": str(staged_path),
        "promoted": False,
        "synced": False,
    }
