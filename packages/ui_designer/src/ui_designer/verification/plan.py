"""WS-01 & WS-04: Machine-Readable Runtime Verification Planner."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import List

from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import LayerId
from ui_designer.verification.models import RuntimeTestCase, RuntimeVerificationPlan


class RuntimeVerificationPlanner:
    """Builds a deterministic RuntimeVerificationPlan from a UDC + generated project."""

    def build_plan(
        self,
        contract: UniDesignContract,
        project_path: Path,
        *,
        project_hash: str = "unhashed",
    ) -> RuntimeVerificationPlan:
        cases: List[RuntimeTestCase] = [
            RuntimeTestCase(
                test_id="P5-NAV-001",
                layer_id=LayerId.L06,
                category="navigation",
                expected_behavior="Entry route renders and back-navigation preserves stack.",
                route_or_target=contract.navigation.route if contract.navigation else "entry",
            ),
            RuntimeTestCase(
                test_id="P5-STATE-001",
                layer_id=LayerId.L08,
                category="state",
                expected_behavior=f"Declared screen states render cleanly: {', '.join(contract.states)}.",
            ),
            RuntimeTestCase(
                test_id="P5-ADAPT-001",
                layer_id=LayerId.L05,
                category="adaptive",
                expected_behavior="Compact/Medium/Expanded layouts and IME insets avoid clipping.",
            ),
            RuntimeTestCase(
                test_id="P5-A11Y-001",
                layer_id=LayerId.L13,
                category="accessibility",
                expected_behavior="Runtime semantics labels & >=48dp touch bounds (TalkBack manual check separate).",
            ),
            RuntimeTestCase(
                test_id="P5-LIFE-001",
                layer_id=LayerId.L08,
                category="lifecycle",
                expected_behavior="Activity recreation & SavedStateHandle preserve transient UI state.",
            ),
            RuntimeTestCase(
                test_id="P5-PERF-001",
                layer_id=LayerId.L14,
                category="performance",
                expected_behavior="Frame timing & startup latency measured under explicit device conditions.",
            ),
            RuntimeTestCase(
                test_id="P5-PRIV-001",
                layer_id=LayerId.L12,
                category="privacy",
                expected_behavior="FLAG_SECURE and least-privilege manifest permissions verified against UDC.",
            ),
            RuntimeTestCase(
                test_id="P5-VIS-001",
                layer_id=LayerId.L14,
                category="visual",
                expected_behavior="Runtime screenshot matches approved visual baseline within threshold.",
            ),
        ]
        pid = hashlib.sha256(f"{contract.contract_id}:{project_hash}".encode("utf-8")).hexdigest()[:12]
        return RuntimeVerificationPlan(
            plan_id=f"plan-{pid}",
            project_path=str(Path(project_path)),
            contract_id=contract.contract_id,
            project_hash=project_hash,
            test_cases=cases,
        )
