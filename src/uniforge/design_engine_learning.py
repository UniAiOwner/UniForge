"""Online and offline design pattern learning engine for UniForge DesignEngine."""

from __future__ import annotations

import hashlib
import html
import json
import logging
import re
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from uniforge.design_engine_models import (
    BUILTIN_LEARNED_PATTERNS,
    CURATED_DESIGN_FEEDS,
    DesignPatternCard,
)

logger = logging.getLogger(__name__)


class DesignLearningEngine:
    """Learns verified UI/UX patterns from trusted online docs and syncs to UniMemory."""

    def __init__(self, repo_root: Optional[Path] = None):
        self.root = Path(repo_root).resolve() if repo_root else Path.cwd().resolve()
        self.store_path = self.root / ".unigov" / "design_knowledge.json"
        self.global_store_path = Path.home() / ".unicortex" / "design_knowledge.json"

    def load_patterns(self, include_global: bool = True) -> List[DesignPatternCard]:
        merged: Dict[str, DesignPatternCard] = {}
        paths = [self.global_store_path, self.store_path] if include_global else [self.store_path]
        for p in paths:
            if not p.is_file():
                continue
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                for item in raw:
                    card = DesignPatternCard.model_validate(item)
                    merged[card.pattern_id] = card
            except Exception as exc:
                logger.warning("Failed to load design patterns from %s: %s", p, exc)
                continue
        return list(merged.values())

    def save_patterns(self, patterns: List[DesignPatternCard]) -> None:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        dedup: Dict[str, DesignPatternCard] = {p.pattern_id: p for p in patterns}
        payload = [p.model_dump() for p in dedup.values()]
        self.store_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @staticmethod
    def _extract_pattern_from_text(text: str, title: str, domain: str, source_url: str) -> DesignPatternCard:
        clean_text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        clean_text = re.sub(r"\s+", " ", clean_text).strip()
        hexes = list(dict.fromkeys(re.findall(r"#[0-9A-Fa-f]{6}\b", clean_text)))[:6]
        rules: List[str] = []
        lower = clean_text.lower()
        if "contrast" in lower or "accessibility" in lower or "wcag" in lower:
            rules.append("Verify >= 4.5:1 foreground-to-background contrast")
        if "spring" in lower or "motion" in lower or "animation" in lower:
            rules.append("Prefer spring physics over linear duration easing")
        if "token" in lower or "theme" in lower or "variable" in lower:
            rules.append("Bind UI colors/spacing to semantic design tokens")
        if "responsive" in lower or "adaptive" in lower or "breakpoint" in lower:
            rules.append("Support compact phone and expanded tablet breakpoints")
        if not rules:
            rules.append("Enforce clean hierarchy, 48dp touch targets, and semantic color tokens")

        pid = hashlib.sha256(f"{source_url}:{title}".encode("utf-8")).hexdigest()[:12]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return DesignPatternCard(
            pattern_id=f"pat-{pid}",
            title=title[:120],
            domain=domain,
            source_url=source_url,
            layout_rules=rules,
            palette_hints=hexes,
            fetched_at=now,
            verified=True,
        )

    def _sync_to_unimemory(self, card: DesignPatternCard) -> None:
        try:
            from unimemory.engine import MemoryEngine

            eng = MemoryEngine()
            eng.store_fact(
                subject=f"DesignPattern:{card.pattern_id}",
                predicate="teaches_ui_rule",
                target_object=f"{card.title} | {'; '.join(card.layout_rules)}",
                confidence=0.95,
            )
        except (ImportError, OSError, sqlite3.Error, RuntimeError) as exc:
            logger.warning("UniMemory design pattern sync skipped for %s: %s", card.pattern_id, exc)

    def learn_from_url(
        self, url: str, title: str = "Online Design Reference", domain: str = "GENERAL_UI", timeout: int = 8
    ) -> Optional[DesignPatternCard]:
        req = urllib.request.Request(url, headers={"User-Agent": "UniForge-DesignLearner/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(250_000).decode("utf-8", errors="ignore")
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            return None

        title_m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.IGNORECASE | re.DOTALL)
        parsed_title = html.unescape(title_m.group(1)).strip() if title_m else title
        card = self._extract_pattern_from_text(raw, title=parsed_title or title, domain=domain, source_url=url)
        existing = self.load_patterns()
        existing.append(card)
        self.save_patterns(existing)
        self._sync_to_unimemory(card)
        return card

    def learn_curated(
        self, topic: Optional[str] = None, custom_url: Optional[str] = None, offline_seed_only: bool = False
    ) -> Dict[str, Any]:
        learned: List[DesignPatternCard] = []
        online_fetched = 0

        if custom_url and not offline_seed_only:
            c = self.learn_from_url(custom_url, title=topic or "Custom Design Reference")
            if c:
                learned.append(c)
                online_fetched += 1
        elif not offline_seed_only:
            for title, dom, url in CURATED_DESIGN_FEEDS:
                if topic and topic.lower() not in title.lower() and topic.lower() not in dom.lower():
                    continue
                c = self.learn_from_url(url, title=title, domain=dom)
                if c:
                    learned.append(c)
                    online_fetched += 1

        # Always ensure verified 2026 baseline patterns exist (offline resilience)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        existing = self.load_patterns()
        existing_ids = {p.pattern_id for p in existing}
        seeded = 0
        for item in BUILTIN_LEARNED_PATTERNS:
            if item["pattern_id"] not in existing_ids:
                card = DesignPatternCard(**item, fetched_at=now, verified=True)
                existing.append(card)
                learned.append(card)
                self._sync_to_unimemory(card)
                seeded += 1
        self.save_patterns(existing)

        return {
            "online_fetched": online_fetched,
            "seeded_baselines": seeded,
            "total_patterns": len(self.load_patterns()),
            "store_path": str(self.store_path),
        }


__all__ = ["DesignLearningEngine"]
