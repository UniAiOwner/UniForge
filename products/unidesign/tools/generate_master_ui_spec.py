#!/usr/bin/env python3
"""Generate UniDesign Master UI Specification v1.0 (MD + JSON DAG) from the 28-Part Checklist."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CHECKLIST_PATH = ROOT / "docs" / "design" / "COMPLETE_ANDROID_UI_ANATOMY_CHECKLIST.md"
SPEC_MD_PATH = ROOT / "docs" / "design" / "UNIDESIGN_MASTER_UI_SPECIFICATION_V1.md"
SPEC_JSON_PATH = ROOT / "PLANNING" / "unidesign_master_ui_spec_v1.json"

LAYER_DEPS = {
    "L0": [],
    "L1": ["UD-P01-01", "UD-P03-01", "UD-P04-01"],
    "L2": ["UD-P02-01", "UD-P03-01", "UD-P05-01"],
    "L3": ["UD-P02-02", "UD-P03-02", "UD-P05-01", "UD-P06-01"],
    "L4": ["UD-P06-01", "UD-P08-01", "UD-P13-01", "UD-P14-01"],
}

PART_DELIVERABLE = {
    1: ("docs/plan/VISUAL_CONSTITUTION.md", "pytest -q tools/ && python3 tools/validate_design_tokens.py"),
    2: ("docs/design/UNIVERSAL_APP_SHELL.md", "./gradlew testDebugUnitTest --no-daemon"),
    3: ("design/tokens/unidesign.tokens.json", "python3 tools/validate_design_tokens.py"),
    4: ("../../sdk/uniui/uniui-components/src/commonMain/kotlin/dev/uniforge/uniui/components/UniComponents.kt", "./gradlew testDebugUnitTest --no-daemon"),
    5: ("../../sdk/uniui/uniui-shell/src/commonMain/kotlin/dev/uniforge/uniui/shell/UniversalAppShell.kt", "./gradlew connectedDebugAndroidTest --no-daemon"),
    6: ("../../sdk/uniui/uniui-components/src/commonMain/kotlin/dev/uniforge/uniui/components/UniComponents.kt", "./gradlew testDebugUnitTest --no-daemon && npm test --prefix ../../sdk/uniui/sdk/web"),
    7: ("docs/design/BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md", "./gradlew connectedDebugAndroidTest --no-daemon"),
    8: ("docs/plan/DNA_V031_EXECUTION_PLAN.md", "./gradlew connectedDebugAndroidTest --no-daemon"),
    9: ("docs/plan/COMPONENT_ANATOMY_STATE_MATRIX.md", "./gradlew connectedDebugAndroidTest --no-daemon"),
    10: ("../../sdk/uniui/uniui-components/src/commonMain/kotlin/dev/uniforge/uniui/components/UniComponents.kt", "./gradlew testDebugUnitTest --no-daemon"),
    11: ("docs/plan/COMPONENT_ANATOMY_STATE_MATRIX.md", "./gradlew connectedDebugAndroidTest --no-daemon"),
    12: ("design/tokens/unidesign.tokens.json", "./gradlew connectedDebugAndroidTest --no-daemon"),
    13: ("docs/design/UNIVERSAL_APP_SHELL.md", "./gradlew connectedDebugAndroidTest --no-daemon"),
    14: ("docs/design/UNIDESIGN_TOKEN_SYSTEM.md", "python3 tools/validate_design_tokens.py && ./gradlew connectedDebugAndroidTest --no-daemon"),
    15: ("app/src/main/java/com/unidesign/showcase/MainActivity.kt", "./gradlew connectedDebugAndroidTest --no-daemon"),
    16: ("../../sdk/uniui/uniui-components/src/commonMain/kotlin/dev/uniforge/uniui/components/UniComponents.kt", "./gradlew connectedDebugAndroidTest --no-daemon"),
    17: ("docs/design/BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md", "./gradlew testDebugUnitTest --no-daemon"),
    18: ("docs/plan/COMPONENT_ANATOMY_STATE_MATRIX.md", "./gradlew connectedDebugAndroidTest --no-daemon"),
    19: ("../../sdk/uniui/uniui-components/src/commonMain/kotlin/dev/uniforge/uniui/components/UniComponents.kt", "./gradlew testDebugUnitTest --no-daemon && npm test --prefix ../../sdk/uniui/sdk/web"),
    20: ("tools/validate_design_tokens.py", "python3 tools/validate_design_tokens.py && python3 tools/validate_p7_gate_model.py"),
    21: ("app/src/androidTest/", "./gradlew connectedDebugAndroidTest --no-daemon"),
    22: ("docs/plan/ANDROID_COMPOSE_CONTRACT_MAPPING.md", "./gradlew testDebugUnitTest --no-daemon"),
    23: ("docs/design/UNIDESIGN_COMPONENT_CONTRACTS.md", "npm run typecheck --prefix ../../sdk/uniui/sdk/web"),
    24: ("docs/p7/external-preview-decision-pack.md", "./gradlew connectedDebugAndroidTest --no-daemon"),
    25: ("docs/p7/p7-6-field-operator-session-sheet.md", "python3 tools/validate_p7_gate_model.py"),
    26: ("docs/design/COMPLETE_ANDROID_UI_ANATOMY_CHECKLIST.md", "python3 tools/generate_master_ui_spec.py"),
    27: ("docs/design/COMPLETE_ANDROID_UI_ANATOMY_CHECKLIST.md", "./gradlew connectedDebugAndroidTest --no-daemon"),
    28: ("docs/design/UNIDESIGN_MASTER_UI_SPECIFICATION_V1.md", "python3 tools/generate_master_ui_spec.py"),
}

STATUS_TAGS = ("[VERIFIED]", "[IMPLEMENTED]", "[DESIGNED]", "[IN_PROGRESS]", "[NOT_STARTED]", "[N/A]")


def compute_group_status(line: str) -> str:
    found = [t for t in STATUS_TAGS if t in line]
    if not found:
        return "DESIGNED"
    if all(t == "[N/A]" for t in found):
        return "NOT_APPLICABLE"
    if "[NOT_STARTED]" in found:
        return "NOT_STARTED"
    if "[IN_PROGRESS]" in found:
        return "IN_PROGRESS"
    if "[DESIGNED]" in found:
        return "DESIGNED"
    if "[IMPLEMENTED]" in found:
        return "IMPLEMENTED"
    if "[VERIFIED]" in found:
        return "VERIFIED"
    return "IN_PROGRESS"


def parse_checklist() -> list[dict[str, Any]]:
    text = CHECKLIST_PATH.read_text(encoding="utf-8")
    sections = re.split(r"^##+ (Part \d+ .*)$", text, flags=re.MULTILINE)
    specs: list[dict[str, Any]] = []

    for i in range(1, len(sections), 2):
        header = sections[i].strip()
        body = sections[i + 1]
        m_part = re.match(r"Part (\d+)\s+—\s+([^\n(·]+)", header)
        if not m_part:
            continue
        part_num = int(m_part.group(1))
        part_title = m_part.group(2).strip()
        m_layer = re.search(r"Layer `(L\d)`", header)
        layer = m_layer.group(1) if m_layer else ("L4" if part_num >= 26 else "L2")
        m_level = re.search(r"Level `([^`]+)`", header)
        level = m_level.group(1) if m_level else ("A" if part_num >= 20 else "A / B")
        deliverable, verify_cmd = PART_DELIVERABLE.get(part_num, ("docs/design/COMPLETE_ANDROID_UI_ANATOMY_CHECKLIST.md", "git diff --check"))

        bullets = [ln.strip()[2:].strip() for ln in body.splitlines() if ln.strip().startswith("- ")]
        if part_num in (26, 27, 28) or not bullets:
            status = "VERIFIED" if part_num == 28 else compute_group_status(body)
            spec_id = f"UD-P{part_num:02d}-01"
            specs.append({
                "id": spec_id,
                "part": part_num,
                "part_title": part_title,
                "section": part_title,
                "layer": layer,
                "level": level,
                "status": status,
                "sub_items_raw": f"Full {part_title} matrix & governance verification",
                "dependencies": LAYER_DEPS.get(layer, []),
                "deliverable": deliverable,
                "verification": verify_cmd,
            })
            continue

        for idx, line in enumerate(bullets, start=1):
            spec_id = f"UD-P{part_num:02d}-{idx:02d}"
            title_part = line.split(":", 1)[0].replace("**", "").strip()
            if len(title_part) > 64:
                title_part = title_part[:61] + "..."
            status = compute_group_status(line)
            # Determine dependencies: prior item in same part or layer base
            deps = list(LAYER_DEPS.get(layer, []))
            if idx > 1:
                deps = [f"UD-P{part_num:02d}-{idx-1:02d}"]
            specs.append({
                "id": spec_id,
                "part": part_num,
                "part_title": part_title,
                "section": title_part,
                "layer": layer,
                "level": level,
                "status": status,
                "sub_items_raw": line.replace("**", ""),
                "dependencies": deps,
                "deliverable": deliverable,
                "verification": verify_cmd,
            })

    return specs


def write_outputs(specs: list[dict[str, Any]]) -> None:
    SPEC_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "unidesign.master_ui_specification.v1",
        "version": "1.0.0",
        "total_items": len(specs),
        "status_summary": {
            s: sum(1 for item in specs if item["status"] == s)
            for s in ("VERIFIED", "IMPLEMENTED", "DESIGNED", "IN_PROGRESS", "NOT_STARTED", "NOT_APPLICABLE")
        },
        "items": specs,
    }
    SPEC_JSON_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# UniDesign Master UI Specification v1.0",
        "",
        "> **Canonical Formal Specification** derived from the 28-Part [COMPLETE_ANDROID_UI_ANATOMY_CHECKLIST.md](./COMPLETE_ANDROID_UI_ANATOMY_CHECKLIST.md)  ",
        "> **Machine-Readable DAG:** [`PLANNING/unidesign_master_ui_spec_v1.json`](../../PLANNING/unidesign_master_ui_spec_v1.json)  ",
        f"> **Total Spec Units:** `{len(specs)}` (`UD-P01-01` .. `UD-P28-01`)",
        "",
        "## Specification Registry",
        "",
        "| Spec ID | Part | Section | Layer | Level | Status | Dependencies | Deliverable | Verification Gate |",
        "| :--- | :---: | :--- | :---: | :---: | :---: | :--- | :--- | :--- |",
    ]
    for item in specs:
        deps_str = ", ".join(f"`{d}`" for d in item["dependencies"]) if item["dependencies"] else "—"
        lines.append(
            f"| `{item['id']}` | P{item['part']:02d} | {item['section']} | `{item['layer']}` | `{item['level']}` | `{item['status']}` | {deps_str} | `{item['deliverable']}` | `{item['verification']}` |"
        )

    lines.extend([
        "",
        "## Detailed Sub-Item Traceability",
        "",
    ])
    current_part = None
    for item in specs:
        if item["part"] != current_part:
            current_part = item["part"]
            lines.append(f"### Part {current_part:02d} — {item['part_title']} (`{item['layer']}` · Level `{item['level']}`)")
            lines.append("")
        lines.append(f"- **`{item['id']}` [{item['status']}]**: {item['sub_items_raw']}")
    lines.append("")

    SPEC_MD_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    items = parse_checklist()
    write_outputs(items)
    print(f"GENERATED_MASTER_SPEC_V1: total={len(items)} items")
