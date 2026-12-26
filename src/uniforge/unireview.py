"""Backward-compatibility re-export shim for standalone `unireview.engine`."""

from unireview.engine import (
    DIMENSION_WEIGHTS,
    IGNORE_DIRS,
    SUPPORTED_EXTENSIONS,
    PackageUQI,
    UniReviewEngine,
    UniReviewFileReport,
    UniReviewFinding,
    UniReviewRepoReport,
)

__all__ = [
    "DIMENSION_WEIGHTS",
    "IGNORE_DIRS",
    "SUPPORTED_EXTENSIONS",
    "PackageUQI",
    "UniReviewEngine",
    "UniReviewFileReport",
    "UniReviewFinding",
    "UniReviewRepoReport",
]
