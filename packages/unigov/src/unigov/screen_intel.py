"""
UniGov 2.0 Organ 2: Screen & Spatial UI Layout Intelligence Engine.
Autonomously parses Jetpack Compose and Next.js/React UI source code to extract
screen wireframes, layout hierarchies, navigation components, and spatial invariants.
"""

import os
import re
from enum import Enum
from pathlib import Path
from typing import Dict, List, Set, Optional, Tuple, Any
from pydantic import BaseModel, Field


class UIComponentType(str, Enum):
    SCAFFOLD = "SCAFFOLD"
    TOP_BAR = "TOP_BAR"
    BOTTOM_BAR = "BOTTOM_BAR"
    NAV_RAIL = "NAV_RAIL"
    CARD = "CARD"
    LAZY_LIST = "LAZY_LIST"
    BUTTON = "BUTTON"
    TEXT_INPUT = "TEXT_INPUT"
    DIALOG = "DIALOG"
    MODAL_SHEET = "MODAL_SHEET"
    GENERIC_CONTAINER = "GENERIC_CONTAINER"


class ScreenComponentNode(BaseModel):
    name: str
    component_type: UIComponentType
    line_number: int
    has_click_handler: bool = False
    has_touch_bounds_padding: bool = True
    insets_handled: bool = True
    attributes: Dict[str, str] = Field(default_factory=dict)


class ScreenLayoutModel(BaseModel):
    screen_name: str
    file_path: str
    framework: str  # COMPOSE or REACT
    components: List[ScreenComponentNode] = Field(default_factory=list)
    has_scaffold: bool = False
    has_top_bar: bool = False
    has_bottom_bar: bool = False
    has_scroll_container: bool = False
    edge_to_edge_compliant: bool = True
    touch_target_violations: List[str] = Field(default_factory=list)


class ScreenIntelligenceScanner:
    """
    Parses Jetpack Compose and React/TSX files into ScreenLayoutModels and audits
    spatial UX invariants.
    """

    def __init__(self, project_root: Path | str):
        self.project_root = Path(project_root).resolve()

    def parse_compose_screen(self, file_path: Path, content: str) -> Optional[ScreenLayoutModel]:
        """Extracts UI structure from a Jetpack Compose screen file."""
        if "@composable" not in content.lower():
            return None

        # Look for Screen function name
        screen_match = re.search(r"@Composable\s+fun\s+([A-Za-z0-9_]+Screen|[A-Za-z0-9_]+Content|[A-Za-z0-9_]+View)", content)
        screen_name = screen_match.group(1) if screen_match else file_path.stem

        components: List[ScreenComponentNode] = []
        touch_violations: List[str] = []

        lines = content.splitlines()
        has_scaffold = "Scaffold" in content
        has_top_bar = "topBar" in content or "TopAppBar" in content
        has_bottom_bar = "bottomBar" in content or "NavigationBar" in content
        has_scroll = any(kw in content for kw in ["LazyColumn", "LazyRow", "verticalScroll", "LazyVerticalGrid"])

        # Check edge-to-edge insets compliance
        # If Scaffold is present, verify contentPadding is utilized
        edge_to_edge = True
        if has_scaffold and "contentPadding" not in content and "innerPadding" not in content and "paddingValues" not in content:
            edge_to_edge = False

        for idx, line in enumerate(lines, start=1):
            line_str = line.strip()

            # Detect Buttons
            if any(btn_kw in line_str for btn_kw in ["Button(", "IconButton(", "ElevatedButton(", "OutlinedButton("]):
                has_small_size = re.search(r"\.size\(([0-3]?[0-9])\.dp\)", line_str)
                is_sub_48 = False
                if has_small_size:
                    dp_val = int(has_small_size.group(1))
                    if dp_val < 48 and "minimumInteractiveComponentSize" not in line_str:
                        is_sub_48 = True
                        touch_violations.append(
                            f"Line {idx}: Button size {dp_val}.dp violates WCAG 48x48dp touch bounds!"
                        )

                components.append(ScreenComponentNode(
                    name=line_str.split("(")[0],
                    component_type=UIComponentType.BUTTON,
                    line_number=idx,
                    has_click_handler=True,
                    has_touch_bounds_padding=not is_sub_48,
                ))

            # Detect LazyLists
            elif "LazyColumn" in line_str or "LazyVerticalGrid" in line_str:
                components.append(ScreenComponentNode(
                    name=line_str.split("(")[0],
                    component_type=UIComponentType.LAZY_LIST,
                    line_number=idx,
                ))

            # Detect TextInputs
            elif "TextField" in line_str or "OutlinedTextField" in line_str:
                components.append(ScreenComponentNode(
                    name=line_str.split("(")[0],
                    component_type=UIComponentType.TEXT_INPUT,
                    line_number=idx,
                ))

            # Detect Cards
            elif "Card(" in line_str or "ElevatedCard(" in line_str:
                components.append(ScreenComponentNode(
                    name=line_str.split("(")[0],
                    component_type=UIComponentType.CARD,
                    line_number=idx,
                ))

        return ScreenLayoutModel(
            screen_name=screen_name,
            file_path=str(file_path),
            framework="COMPOSE",
            components=components,
            has_scaffold=has_scaffold,
            has_top_bar=has_top_bar,
            has_bottom_bar=has_bottom_bar,
            has_scroll_container=has_scroll,
            edge_to_edge_compliant=edge_to_edge,
            touch_target_violations=touch_violations,
        )

    def scan_all_screens(self) -> List[ScreenLayoutModel]:
        """Discovers and parses all screen components across the project."""
        screens: List[ScreenLayoutModel] = []
        ignored_dirs = {".git", ".gradle", "build", "node_modules", ".pytest_cache", "__pycache__", ".unigov"}
        for root, dirs, files in os.walk(self.project_root):
            dirs[:] = [d for d in dirs if d not in ignored_dirs]
            for f in files:
                if f.endswith(".kt") or f.endswith(".tsx"):
                    abs_p = Path(root) / f
                    try:
                        rel_p = abs_p.relative_to(self.project_root)
                        rel_str = str(rel_p).replace("\\", "/").lower()
                        if "/test" in rel_str or rel_str.startswith("test") or "test_" in rel_str:
                            continue
                        text = abs_p.read_text(encoding="utf-8", errors="ignore")
                        parsed = self.parse_compose_screen(rel_p, text)
                        if parsed:
                            screens.append(parsed)
                    except Exception:
                        continue
        return screens
