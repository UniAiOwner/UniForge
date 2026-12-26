"""Bridge connecting products/unidesign tokens with packages/ui_designer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from ui_designer.design_system.color_engine import contrast_ratio
from ui_designer.design_system.dtcg_codec import (
    DTCGDocument,
    compile_dtcg_to_compose_kotlin,
    parse_dtcg_json,
)

from integrations.unidesign.contracts import (
    ContrastVerificationResult,
    UniDesignBridgeReport,
    UniDesignTokenRegistry,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TOKENS_PATH = (
    REPO_ROOT / "products" / "unidesign" / "design" / "tokens" / "unidesign.tokens.json"
)


def load_unidesign_tokens(path: Optional[Path] = None) -> UniDesignTokenRegistry:
    """Load and validate UniDesign's canonical token registry JSON."""
    target = path or DEFAULT_TOKENS_PATH
    if not target.is_file():
        raise FileNotFoundError(f"UniDesign token registry not found: {target}")
    raw = json.loads(target.read_text(encoding="utf-8"))
    return UniDesignTokenRegistry.model_validate(raw)


def to_dtcg_dict(registry: UniDesignTokenRegistry) -> Dict[str, Any]:
    """Convert UniDesignTokenRegistry into a W3C DTCG-formatted dictionary."""
    color_group: Dict[str, Any] = {}
    for theme_name, theme_sections in registry.themes.items():
        colors = theme_sections.get("color", {})
        color_group[theme_name] = {
            token_name: {"$type": "color", "$value": hex_val}
            for token_name, hex_val in colors.items()
        }

    radius_dp = registry.shape.get("radiusDp", {})
    spacing_dp = registry.spacing.get("valuesDp", {})
    elevation_dp = registry.elevation.get("levelDp", {})
    duration_ms = registry.motion.get("durationMs", {})

    return {
        "$schema": "https://tr.designtokens.org/format/",
        "color": color_group,
        "dimension": {
            "radius": {
                k: {"$type": "dimension", "$value": f"{v}dp"}
                for k, v in radius_dp.items()
            },
            "spacing": {
                k: {"$type": "dimension", "$value": f"{v}dp"}
                for k, v in spacing_dp.items()
            },
            "elevation": {
                k: {"$type": "dimension", "$value": f"{v}dp"}
                for k, v in elevation_dp.items()
            },
        },
        "duration": {
            "motion": {
                k: {"$type": "duration", "$value": f"{v}ms"}
                for k, v in duration_ms.items()
            }
        },
    }


def to_dtcg_document(registry: UniDesignTokenRegistry) -> DTCGDocument:
    """Parse UniDesign tokens into a ui_designer DTCGDocument."""
    return parse_dtcg_json(json.dumps(to_dtcg_dict(registry)))


def compile_unidesign_compose_tokens(
    registry: UniDesignTokenRegistry,
    package_name: str = "com.unidesign.showcase.ui.theme",
    object_name: str = "UniDesignGeneratedTokens",
) -> str:
    """Compile UniDesign tokens into a Jetpack Compose Kotlin object via ui_designer."""
    doc = to_dtcg_document(registry)
    return compile_dtcg_to_compose_kotlin(
        doc,
        package_name=package_name,
        object_name=object_name,
    )


def verify_contrast_pairs(
    registry: UniDesignTokenRegistry,
    tolerance: float = 0.05,
) -> List[ContrastVerificationResult]:
    """Verify every declared contrast pair using ui_designer.color_engine.contrast_ratio."""
    results: List[ContrastVerificationResult] = []
    for pair in registry.contrast_pairs:
        computed = contrast_ratio(pair.foreground, pair.background)
        passed = (
            computed >= pair.target
            and abs(computed - pair.ratio) <= tolerance
        )
        results.append(
            ContrastVerificationResult(
                pair_name=pair.name,
                foreground=pair.foreground,
                background=pair.background,
                declared_ratio=pair.ratio,
                computed_ratio=computed,
                target=pair.target,
                passed=passed,
            )
        )
    return results


class UniDesignBridge:
    """Facade bridging products/unidesign tokens with packages/ui_designer."""

    def __init__(self, tokens_path: Optional[Path] = None) -> None:
        self.tokens_path = tokens_path or DEFAULT_TOKENS_PATH

    def load(self) -> UniDesignTokenRegistry:
        return load_unidesign_tokens(self.tokens_path)

    def to_dtcg(self) -> DTCGDocument:
        return to_dtcg_document(self.load())

    def compile_compose(
        self,
        package_name: str = "com.unidesign.showcase.ui.theme",
        object_name: str = "UniDesignGeneratedTokens",
    ) -> str:
        return compile_unidesign_compose_tokens(
            self.load(),
            package_name=package_name,
            object_name=object_name,
        )

    def verify_and_report(self, tolerance: float = 0.05) -> UniDesignBridgeReport:
        registry = self.load()
        doc = to_dtcg_document(registry)
        results = verify_contrast_pairs(registry, tolerance=tolerance)
        failed = sum(1 for item in results if not item.passed)
        return UniDesignBridgeReport(
            registry_name=registry.name,
            registry_version=registry.version,
            light_color_count=len(registry.themes.get("light", {}).get("color", {})),
            dark_color_count=len(registry.themes.get("dark", {}).get("color", {})),
            dtcg_token_count=len(doc.tokens),
            total_contrast_pairs=len(results),
            failed_contrast_pairs=failed,
            all_passed=failed == 0,
            results=results,
        )
