"""E02 (Part 1): Provenance-enforced, prompt-injection-resistant Design Research Engine (`WS-04`)."""

from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Protocol
from urllib.parse import urlparse

from ui_designer.core.intelligence_models import (
    DesignPatternCard,
    ResearchSource,
    RetrievedDocument,
    SourceProvenance,
    TrustTier,
)
from ui_designer.core.models import LayerId

_MAX_DOC_BYTES = 524_288  # 512 KiB
_ALLOWED_SCHEMES = {"https"}
_CURATED_HOSTS = {"m3.material.io", "developer.android.com", "tailwindcss.com", "w3.org", "www.w3.org"}

_SCRIPT_STYLE_RE = re.compile(r"<(?:script|style|noscript)[^>]*>.*?</(?:script|style|noscript)>", re.IGNORECASE | re.DOTALL)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_HIDDEN_EL_RE = re.compile(
    r'<[^>]+(?:display\s*:\s*none|visibility\s*:\s*hidden|\bhidden\b)[^>]*>.*?</[^>]+>',
    re.IGNORECASE | re.DOTALL,
)
_TAG_RE = re.compile(r"<[^>]+>")
_HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b")

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+", re.IGNORECASE),
    re.compile(r"execute\s+(?:shell|command|eval)", re.IGNORECASE),
    re.compile(r"<\s*script\b|javascript\s*:", re.IGNORECASE),
)


class ResearchSourceProvider(Protocol):
    """Narrow injectable interface for safe document retrieval."""

    def fetch(self, source: ResearchSource) -> RetrievedDocument:
        ...


class LocalOnlyResearchProvider:
    """Offline-safe ResearchSourceProvider for approved local docs (rejects network & unsafe paths)."""

    def __init__(self, allowed_root: Optional[Path] = None) -> None:
        self.allowed_root = allowed_root.resolve() if allowed_root is not None else None

    def fetch(self, source: ResearchSource) -> RetrievedDocument:
        if source.source_type != "local_doc":
            raise PermissionError("Offline provider only permits approved local_doc sources")
        target = Path(source.url_or_path).resolve(strict=True)
        if self.allowed_root is not None and not target.is_relative_to(self.allowed_root):
            raise PermissionError(f"Local document '{target}' escapes allowed root '{self.allowed_root}'")
        raw = target.read_bytes()
        if len(raw) > _MAX_DOC_BYTES:
            raise ValueError(f"Document exceeds max size {_MAX_DOC_BYTES} bytes")
        text = raw.decode("utf-8")
        return sanitize_retrieved_text(source, text)


def validate_research_source_url(source: ResearchSource) -> None:
    """Enforce strict URL scheme and allowlist policy."""
    if source.source_type in {"local_doc", "offline_seed", "requirement"}:
        return
    parsed = urlparse(source.url_or_path)
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise ValueError(f"Disallowed URL scheme '{parsed.scheme}'; only HTTPS is permitted")
    host = (parsed.hostname or "").lower()
    if host not in _CURATED_HOSTS:
        raise ValueError(f"Host '{host}' is not in curated design documentation allowlist")


def sanitize_retrieved_text(source: ResearchSource, raw_text: str) -> RetrievedDocument:
    """Strip executable/hidden HTML and detect prompt-injection payloads."""
    if len(raw_text.encode("utf-8", errors="replace")) > _MAX_DOC_BYTES:
        raise ValueError(f"Document exceeds max size {_MAX_DOC_BYTES} bytes")

    reasons: List[str] = []
    for pat in _INJECTION_PATTERNS:
        if pat.search(raw_text):
            reasons.append(f"Prompt-injection or script pattern detected: {pat.pattern}")

    cleaned = _COMMENT_RE.sub(" ", raw_text)
    cleaned = _SCRIPT_STYLE_RE.sub(" ", cleaned)
    cleaned = _HIDDEN_EL_RE.sub(" ", cleaned)
    cleaned = _TAG_RE.sub(" ", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    content_hash = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:16]
    return RetrievedDocument(
        source=source,
        content_text=cleaned,
        content_hash=content_hash,
        rejected_reasons=reasons,
    )


class DesignResearchEngine:
    """Extracts provenance-backed DesignPatternCards while quarantining untrusted content."""

    def __init__(self, provider: Optional[ResearchSourceProvider] = None) -> None:
        self.provider = provider

    def ingest_source(self, source: ResearchSource, raw_text: Optional[str] = None) -> DesignPatternCard:
        """Ingest an explicitly supplied source or fetch via injected provider."""
        validate_research_source_url(source)
        if raw_text is not None:
            doc = sanitize_retrieved_text(source, raw_text)
        elif self.provider is not None:
            doc = self.provider.fetch(source)
        else:
            raise RuntimeError("No raw_text supplied and no ResearchSourceProvider configured")

        return self._build_card_from_doc(doc)

    def _build_card_from_doc(self, doc: RetrievedDocument) -> DesignPatternCard:
        now = datetime.now(timezone.utc).isoformat()
        text = doc.content_text
        lowered = text.lower()

        # Injection or unapproved source -> quarantine (never auto-trust)
        if doc.rejected_reasons:
            trust_tier = TrustTier.T1_QUARANTINED
        elif doc.source.source_type == "curated_doc":
            parsed = urlparse(doc.source.url_or_path)
            host = (parsed.hostname or "").lower()
            trust_tier = TrustTier.T2_CURATED if host in _CURATED_HOSTS else TrustTier.T1_QUARANTINED
        elif doc.source.source_type == "local_doc" and doc.source.requested_trust == TrustTier.T2_CURATED:
            trust_tier = TrustTier.T2_CURATED
        else:
            trust_tier = TrustTier.T1_QUARANTINED

        palette = sorted(set(_HEX_RE.findall(text)))[:6]
        rules: List[str] = []
        if "contrast" in lowered or "wcag" in lowered:
            rules.append("Maintain >= 4.5:1 WCAG text contrast")
        if "48dp" in lowered or "touch" in lowered:
            rules.append("Minimum 48dp touch target bounds")
        if "spring" in lowered or "motion" in lowered:
            rules.append("Prefer spring physics with reduced-motion fallback")
        if not rules:
            rules.append("Preserve explicit layout hierarchy and semantic tokens")

        dedup_key = hashlib.sha256(
            f"{doc.source.title.strip().lower()}:{doc.content_hash}".encode("utf-8")
        ).hexdigest()[:16]

        limitations = list(doc.rejected_reasons)
        if doc.source.license.upper() == "UNKNOWN":
            limitations.append("License unknown: redistribution restricted.")

        return DesignPatternCard(
            pattern_id=f"pat-{dedup_key[:10]}",
            pattern_version="1.0.0",
            title=doc.source.title,
            category="research_pattern",
            description=text[:280] if text else doc.source.title,
            design_principle="; ".join(rules),
            applicable_domains=["GENERAL"],
            applicable_layers=[LayerId.L02, LayerId.L13],
            source_provenance=SourceProvenance(
                source_id=doc.source.source_id,
                source_type=doc.source.source_type,
                source_hash=doc.content_hash,
                retrieved_at=now,
                extraction_method="deterministic_html_sanitizer",
                license=doc.source.license,
            ),
            source_url=doc.source.url_or_path,
            license=doc.source.license,
            trust_tier=trust_tier,
            evidence=[f"Extracted from {doc.source.source_type} (hash={doc.content_hash})"],
            confidence=0.2 if trust_tier == TrustTier.T1_QUARANTINED else 0.75,
            created_at=now,
            updated_at=now,
            deduplication_key=dedup_key,
            token_recommendations={f"hint_{i}": hex_val for i, hex_val in enumerate(palette)},
            known_limitations=limitations,
        )

    def ingest_batch(self, sources: Iterable[ResearchSource]) -> List[DesignPatternCard]:
        """Ingest multiple sources, isolating individual failures."""
        return [self.ingest_source(src) for src in sources]
