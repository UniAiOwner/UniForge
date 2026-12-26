"""Versioned, immutable contracts for the Uni-GIF Benchmark Lab.

The contracts describe frozen evaluation inputs and result artifacts. They do
not execute retrieval, authorize data access, or mutate authoritative memory.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import Field, model_validator

from unimemory.graph_intelligence.contracts import ContractModel, ProjectionScope


BENCHMARK_SCHEMA_VERSION = "1.0.0"
_DIGEST_PATTERN = r"^[a-f0-9]{64}$"
_COMMIT_PATTERN = r"^[a-f0-9]{40}([a-f0-9]{24})?$"


class BenchmarkRunStatus(StrEnum):
    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class BenchmarkSplitManifest(ContractModel):
    """Immutable membership manifest; one example may belong to one split only."""

    split_id: str = Field(min_length=1)
    dataset_id: str = Field(min_length=1)
    dataset_version: str = Field(min_length=1)
    train_ids: tuple[str, ...] = ()
    validation_ids: tuple[str, ...] = ()
    test_ids: tuple[str, ...] = ()
    holdout_dimensions: tuple[str, ...] = Field(min_length=1)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def validate_split_membership(self) -> "BenchmarkSplitManifest":
        groups = (self.train_ids, self.validation_ids, self.test_ids)
        flattened = [item for group in groups for item in group]
        if any(not item.strip() for item in flattened):
            raise ValueError("split example IDs must be non-empty")
        if len(flattened) != len(set(flattened)):
            raise ValueError("an example ID cannot appear in more than one split")
        if not flattened:
            raise ValueError("at least one split example is required")
        if any(not item.strip() for item in self.holdout_dimensions):
            raise ValueError("holdout dimensions must be non-empty")
        if len(self.holdout_dimensions) != len(set(self.holdout_dimensions)):
            raise ValueError("holdout dimensions must be unique")
        return self


class BenchmarkDatasetManifest(ContractModel):
    """Frozen dataset identity bound to one graph snapshot and one scope."""

    dataset_id: str = Field(min_length=1)
    dataset_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    task_id: str = Field(min_length=1)
    snapshot_id: str = Field(min_length=1)
    snapshot_digest: str = Field(pattern=_DIGEST_PATTERN)
    dataset_digest: str = Field(pattern=_DIGEST_PATTERN)
    split_manifest_digest: str = Field(pattern=_DIGEST_PATTERN)
    scope: ProjectionScope
    sample_count: int = Field(ge=1)
    synthetic_only: bool = False
    language_slices: tuple[str, ...] = ()
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def validate_language_slices(self) -> "BenchmarkDatasetManifest":
        if any(not item.strip() for item in self.language_slices):
            raise ValueError("language slice labels must be non-empty")
        if len(self.language_slices) != len(set(self.language_slices)):
            raise ValueError("language slice labels must be unique")
        return self


class BenchmarkRunManifest(ContractModel):
    """Complete reproducibility key for one benchmark execution."""

    schema_version: str = BENCHMARK_SCHEMA_VERSION
    benchmark_id: str = Field(min_length=1)
    benchmark_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    task_id: str = Field(min_length=1)
    source_commit: str = Field(pattern=_COMMIT_PATTERN)
    snapshot_id: str = Field(min_length=1)
    snapshot_digest: str = Field(pattern=_DIGEST_PATTERN)
    dataset_id: str = Field(min_length=1)
    dataset_version: str = Field(min_length=1)
    dataset_digest: str = Field(pattern=_DIGEST_PATTERN)
    split_manifest_digest: str = Field(pattern=_DIGEST_PATTERN)
    engine_id: str = Field(min_length=1)
    engine_version: str = Field(min_length=1)
    engine_config_digest: str = Field(pattern=_DIGEST_PATTERN)
    scope: ProjectionScope
    seed: int = Field(ge=0)
    repetition: int = Field(ge=1)
    python_version: str = Field(min_length=1)
    environment_digest: str = Field(pattern=_DIGEST_PATTERN)
    metric_definitions_version: str = Field(min_length=1)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class BenchmarkQueryResult(ContractModel):
    """One query's ranked candidates and graded relevance labels."""

    query_id: str = Field(min_length=1)
    ranked_candidate_ids: tuple[str, ...] = ()
    raw_scores: tuple[float, ...] = ()
    relevance_by_candidate: dict[str, int] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_ranked_candidates(self) -> "BenchmarkQueryResult":
        if len(self.ranked_candidate_ids) != len(set(self.ranked_candidate_ids)):
            raise ValueError("ranked candidate IDs must be unique")
        if len(self.raw_scores) != len(self.ranked_candidate_ids):
            raise ValueError("raw_scores must align one-to-one with ranked_candidate_ids")
        if any(not math.isfinite(score) for score in self.raw_scores):
            raise ValueError("raw candidate scores must be finite")
        if any(not candidate.strip() for candidate in self.relevance_by_candidate):
            raise ValueError("relevance candidate IDs must be non-empty")
        if any(not 0 <= grade <= 3 for grade in self.relevance_by_candidate.values()):
            raise ValueError("relevance grades must be between 0 and 3")
        return self


class BenchmarkResultRecord(ContractModel):
    """Machine-readable result summary with explicit failures and resource data."""

    run_manifest_digest: str = Field(pattern=_DIGEST_PATTERN)
    status: BenchmarkRunStatus
    total_query_count: int = Field(ge=1)
    completed_query_count: int = Field(ge=0)
    failed_query_count: int = Field(ge=0)
    skipped_query_count: int = Field(ge=0)
    metrics: dict[str, float] = Field(default_factory=dict)
    query_results: tuple[BenchmarkQueryResult, ...] = ()
    latency_p50_ms: float | None = Field(default=None, ge=0)
    latency_p95_ms: float | None = Field(default=None, ge=0)
    latency_p99_ms: float | None = Field(default=None, ge=0)
    peak_memory_bytes: int | None = Field(default=None, ge=0)
    artifact_size_bytes: int | None = Field(default=None, ge=0)
    warnings: tuple[str, ...] = ()
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def validate_result_integrity(self) -> "BenchmarkResultRecord":
        accounted = (
            self.completed_query_count
            + self.failed_query_count
            + self.skipped_query_count
        )
        if accounted != self.total_query_count:
            raise ValueError("completed, failed and skipped counts must sum to total_query_count")
        if len(self.query_results) != self.completed_query_count:
            raise ValueError("query_results count must equal completed_query_count")
        query_ids = [item.query_id for item in self.query_results]
        if len(query_ids) != len(set(query_ids)):
            raise ValueError("query result IDs must be unique")
        if any(not name.strip() or not math.isfinite(value) for name, value in self.metrics.items()):
            raise ValueError("metric names must be non-empty and metric values finite")
        latencies = (self.latency_p50_ms, self.latency_p95_ms, self.latency_p99_ms)
        known = [value for value in latencies if value is not None]
        if known != sorted(known):
            raise ValueError("latency percentiles must be monotonically non-decreasing")
        if self.status == BenchmarkRunStatus.SUCCESS and (
            self.failed_query_count or self.skipped_query_count
        ):
            raise ValueError("SUCCESS status cannot contain failed or skipped queries")
        if self.status == BenchmarkRunStatus.FAILED and (
            self.completed_query_count or self.failed_query_count == 0
        ):
            raise ValueError("FAILED status requires failures and cannot contain completed query results")
        if self.status == BenchmarkRunStatus.PARTIAL and (
            self.completed_query_count == 0
            or self.failed_query_count + self.skipped_query_count == 0
        ):
            raise ValueError("PARTIAL status requires completed and incomplete queries")
        if any(not warning.strip() for warning in self.warnings):
            raise ValueError("warnings must be non-empty strings")
        return self


def benchmark_digest(value: Any) -> str:
    """Return a stable SHA-256 digest for a contract model or JSON-compatible value."""
    payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
