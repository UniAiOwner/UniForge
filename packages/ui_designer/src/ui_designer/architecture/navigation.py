"""L06: Navigation & Information Topology Compiler (`WS-08`)."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.intelligence_models import NavigationTopology

_DEEP_LINK_RE = re.compile(r"^[a-z][a-z0-9+.-]*://[^\s]+$")


class NavigationCompiler:
    """Validates NavigationTopology and emits deterministic Compose NavHost Kotlin code."""

    def compile_spec(
        self,
        topology: NavigationTopology,
        contracts: List[UniDesignContract],
        *,
        form_factors: List[str],
    ) -> Dict[str, Any]:
        """Validate routes, deep links, auth constraints, and select adaptive nav container."""
        routes = list(topology.routes)
        if not routes:
            raise ValueError("NavigationTopology must define at least one route")
        if len(set(routes)) != len(routes):
            raise ValueError("Duplicate route declarations in NavigationTopology")
        if topology.entry_route not in routes:
            raise ValueError(f"Entry route '{topology.entry_route}' is missing from routes")

        contract_routes = {c.navigation.route for c in contracts if c.navigation is not None}
        if not (len(routes) == 1 and len(contracts) <= 1):
            for r in routes:
                if contract_routes and r not in contract_routes:
                    raise ValueError(f"Orphan navigation route '{r}' has no matching screen contract")

        deep_links: List[Dict[str, str]] = []
        for c in contracts:
            if c.navigation is None:
                continue
            for dl in c.navigation.deep_links:
                if not _DEEP_LINK_RE.fullmatch(dl):
                    raise ValueError(f"Invalid deep link URI '{dl}' on route '{c.navigation.route}'")
                deep_links.append({"route": c.navigation.route, "uri": dl})

        if len(routes) == 1:
            container = "single_screen"
        elif "expanded" in form_factors or "medium" in form_factors:
            container = "adaptive_navigation_suite"
        else:
            container = "bottom_bar"

        route_entries = []
        single_screen = len(routes) == 1 and len(contracts) == 1
        for c in contracts:
            r = routes[0] if single_screen else (c.navigation.route if c.navigation else c.contract_id)
            route_entries.append(
                {
                    "screen_id": c.contract_id.split(".")[-2] if "." in c.contract_id else c.contract_id,
                    "route": r,
                    "auth_required": c.security_privacy.sensitive_screen,
                }
            )

        return {
            "entry_route": topology.entry_route,
            "container_type": container,
            "routes": route_entries,
            "edges": [e.model_dump() for e in topology.edges],
            "deep_links": deep_links,
            "predictive_back": topology.predictive_back,
        }

    def emit_kotlin(
        self,
        package_name: str,
        nav_spec: Dict[str, Any],
        screen_symbols: Dict[str, str],
    ) -> str:
        """Emit deterministic `AppNavigation.kt` source."""
        entry = nav_spec["entry_route"]
        routes = nav_spec["routes"]
        predictive_block = (
            "    BackHandler(enabled = canNavigateBack) { onNavigateBack() }\n"
            if nav_spec.get("predictive_back", True)
            else ""
        )
        const_lines = []
        comp_lines = []
        for idx, item in enumerate(routes):
            route = item["route"]
            slug = re.sub(r'[^A-Za-z0-9]+', '_', route).upper().strip('_') or 'ROOT'
            const_name = f"ROUTE_{idx}_{slug}"
            screen_fn = screen_symbols.get(route, f"Screen{idx}Route")
            const_lines.append(f'    const val {const_name} = "{route}"')
            comp_lines.append(f'        composable("{route}") {{ {screen_fn}(onNavigate = onNavigate) }}')

        return "\n".join(
            [
                f"package {package_name}.navigation",
                "",
                "import androidx.activity.compose.BackHandler",
                "import androidx.compose.foundation.layout.BoxWithConstraints",
                "import androidx.compose.foundation.layout.Column",
                "import androidx.compose.foundation.layout.Row",
                "import androidx.compose.foundation.layout.fillMaxSize",
                "import androidx.compose.material3.NavigationRail",
                "import androidx.compose.material3.NavigationRailItem",
                "import androidx.compose.material3.Text",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.runtime.getValue",
                "import androidx.compose.ui.Modifier",
                "import androidx.compose.ui.unit.dp",
                "import androidx.navigation.NavHostController",
                "import androidx.navigation.compose.NavHost",
                "import androidx.navigation.compose.composable",
                "import androidx.navigation.compose.currentBackStackEntryAsState",
                "import androidx.navigation.compose.rememberNavController",
                *[f"import {package_name}.screens.{fn}" for fn in sorted(set(screen_symbols.values()))],
                "",
                "object AppRoutes {",
                *const_lines,
                "}",
                "",
                "@Composable",
                "fun AppNavigation(",
                "    modifier: Modifier = Modifier,",
                "    navController: NavHostController = rememberNavController(),",
                "    canNavigateBack: Boolean = navController.previousBackStackEntry != null,",
                "    onNavigateBack: () -> Unit = { navController.popBackStack() },",
                "    onNavigate: (String) -> Unit = { route -> navController.navigate(route) { launchSingleTop = true } },",
                ") {",
                predictive_block.rstrip("\n"),
                "    val backStackEntry by navController.currentBackStackEntryAsState()",
                f'    val currentRoute = backStackEntry?.destination?.route ?: "{entry}"',
                "    val railRoutes = listOf(" + ", ".join(f'"{r["route"]}"' for r in routes[:5]) + ")",
                "    BoxWithConstraints(modifier = modifier.fillMaxSize()) {",
                "        val useRail = maxWidth >= 600.dp && railRoutes.size > 1",
                "        Row(modifier = Modifier.fillMaxSize()) {",
                "            if (useRail) {",
                "                NavigationRail {",
                "                    railRoutes.forEach { r ->",
                "                        NavigationRailItem(",
                "                            selected = currentRoute == r,",
                "                            onClick = { onNavigate(r) },",
                "                            icon = { Text(r.substringAfterLast('/').take(1).uppercase()) },",
                "                            label = { Text(r.substringAfterLast('/')) },",
                "                        )",
                "                    }",
                "                }",
                "            }",
                "            Column(modifier = Modifier.weight(1f).fillMaxSize()) {",
                "                NavHost(",
                "                    navController = navController,",
                f'                    startDestination = "{entry}",',
                "                    modifier = Modifier.weight(1f),",
                "                ) {",
                *comp_lines,
                "                }",
                "            }",
                "        }",
                "    }",
                "}",
                "",
            ]
        )
