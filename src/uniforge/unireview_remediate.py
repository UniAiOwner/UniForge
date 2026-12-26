"""Backward-compatibility re-export shim for standalone `unireview.remediate`."""

from unireview.remediate import (
    RemediationAction,
    RemediationPlan,
    UniReviewCertificationReport,
    build_remediation_plan,
    remediate_and_certify,
)

__all__ = [
    "RemediationAction",
    "RemediationPlan",
    "UniReviewCertificationReport",
    "build_remediation_plan",
    "remediate_and_certify",
]
