"""MCP Tool Schema Manifest for UniGov."""

from __future__ import annotations


TOOLS_MANIFEST = [
    {
        "name": "unigov_status",
        "description": "Returns current project vision, locked constitutional constraints, and execution DAG status counts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {
                    "type": "string",
                    "description": "Target project root directory (default '.')"
                }
            },
        },
    },
    {
        "name": "unigov_get_ready_tasks",
        "description": "Returns all atomic software engineering tasks currently in READY state (all dependencies completed, phase-locks satisfied).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {
                    "type": "string",
                    "description": "Target project root directory (default '.')"
                },
                "limit": {
                    "type": "integer",
                    "description": "Max number of ready tasks to return (default 5)"
                }
            },
        },
    },
    {
        "name": "unigov_get_invariants",
        "description": "Returns all compiled machine-executable constitutional invariants (e.g. Law ACC-001 integer paise math, zero floating point).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {
                    "type": "string",
                    "description": "Target project root directory (default '.')"
                }
            },
        },
    },
    {
        "name": "unigov_check_drift",
        "description": "Scans staged Git diff for secret leaks, @Suppress / @ts-ignore shortcuts, and financial float drift.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {
                    "type": "string",
                    "description": "Target project root directory (default '.')"
                }
            },
        },
    },
    {
        "name": "unigov_claim_task",
        "description": "Atomically claims a READY task for exclusive execution using the canonical state machine.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "task_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "lease_seconds": {"type": "integer"},
                "expected_revision": {"type": "string"},
            },
            "required": ["task_id", "agent_id"],
        },
    },
    {
        "name": "unigov_transition_task",
        "description": "Transitions a task through the canonical state machine (COMPLETED requires verified evidence_run_id).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "task_id": {"type": "string"},
                "to_status": {"type": "string"},
                "actor": {"type": "string"},
                "reason": {"type": "string"},
                "expected_revision": {"type": "string"},
                "evidence_run_id": {"type": "string"},
            },
            "required": ["task_id", "to_status", "actor"],
        },
    },
    {
        "name": "unigov_rollback_task",
        "description": "Performs conflict-aware, task-scoped rollback using verified checkpoint ownership.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "task_id": {"type": "string"},
                "checkpoint_id": {"type": "string"},
                "actor": {"type": "string"},
            },
            "required": ["project_path", "task_id"],
        },
    },
    {
        "name": "unigov_recover_state",
        "description": "Recovers expired claims, interrupted VERIFYING tasks, and aborted checkpoints via the canonical state machine.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "actor": {"type": "string"},
            },
        },
    },
    {
        "name": "uniskill_route",
        "description": "Routes a task description or query to the top surgical skills, returning relevance scores, scripts, and direct directives.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "User prompt or task description"},
                "top_k": {"type": "integer", "description": "Number of top skills to return (default 3)"}
            },
            "required": ["query"]
        },
    },
    {
        "name": "uniskill_ensure",
        "description": "Dynamic 100% Convergence Gate: Audits prompt gaps against candidate skill, injects 2026 SOTA blueprints, and elevates skill to 100% precision.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Task requirement to elevate to 100%"},
                "skill_name": {"type": "string", "description": "Target skill (optional, auto-routed if omitted)"}
            },
            "required": ["prompt"]
        },
    },
    {
        "name": "uniskill_eval",
        "description": "Pre-execution suitability gate: Evaluates skill compatibility against target project's actual stack.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_name": {"type": "string", "description": "Name of the skill"},
                "project_path": {"type": "string", "description": "Target project root directory (default '.')"}
            },
            "required": ["skill_name"]
        },
    },
    {
        "name": "uniskill_run_script",
        "description": "Executes a pre-tested helper script inside a skill's scripts/ directory.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_name": {"type": "string", "description": "Name of the skill"},
                "script_name": {"type": "string", "description": "Name of the script in scripts/"},
                "args": {"type": "array", "items": {"type": "string"}, "description": "CLI arguments"}
            },
            "required": ["skill_name", "script_name"]
        },
    },
    {
        "name": "uniskill_status",
        "description": "Returns total physical files (1093), unique skills (317), 8-domain breakdown, and triple-parity status.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "uniskill_extract",
        "description": "Zero-Noise Token Economizer: Extracts high-density code blueprints and constitutional invariants, stripping token fluff.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_name": {"type": "string", "description": "Name of the skill or path to SKILL.md"},
                "blueprint_only": {"type": "boolean", "description": "Extract only code blocks and headings"},
                "invariants_only": {"type": "boolean", "description": "Extract only invariants, rules, and checklists"}
            },
            "required": ["skill_name"]
        },
    },
    {
        "name": "uniskill_compose",
        "description": "Multi-Skill Intelligent Composer: Merges multiple skills into a single deduplicated prompt payload respecting token budgets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skills": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of skill names to combine"
                },
                "max_tokens": {"type": "integer", "description": "Token budget cap (default 2500)"}
            },
            "required": ["skills"]
        },
    },
    {
        "name": "unigov_screen_render",
        "description": "Capture a screen-bound Compose UI on the host with Roborazzi, or explicitly request a synthetic wireframe; includes profile and toolchain metadata.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "screen_file": {"type": "string", "description": "Path to *Screen.kt file"},
                "out_path": {"type": "string", "description": "Output .png or .jpg path"},
                "engine": {"type": "string", "description": "auto, roborazzi (native host capture), paparazzi (verification only), or ast (synthetic wireframe); default auto"},
                "theme": {"type": "string", "description": "light or dark (default light)"},
                "device": {"type": "string", "description": "phone or tablet (default phone)"},
                "profile": {"type": "string", "description": "compact (360x800dp), standard (393x873dp), large (432x960dp), landscape (800x360dp), tablet, or breakpoint-599/600/839/840 reference viewport"},
            },
            "required": ["screen_file", "out_path"]
        },
    },
    {
        "name": "unigov_screen_diff",
        "description": "Compare a reference mockup/golden image against a rendered Compose PNG and generate a diff heatmap PNG.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "reference_img": {"type": "string", "description": "Reference mockup or golden image path"},
                "actual_img": {"type": "string", "description": "Actual rendered image path"},
                "diff_out_path": {"type": "string", "description": "Optional diff heatmap PNG output path"},
            },
            "required": ["reference_img", "actual_img"]
        },
    },
    {
        "name": "unigov_screen_verify",
        "description": "Run Roborazzi or Paparazzi visual regression verification on an Android project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "Android project root or *Screen.kt path (default '.')"},
                "engine": {"type": "string", "description": "auto, roborazzi, or paparazzi (default auto)"},
            },
        },
    },
    {
        "name": "unigov_agent_register",
        "description": "Register an external execution agent (e.g. Antigravity) with UniGov.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "agent_id": {"type": "string"},
                "agent_type": {"type": "string"},
                "agent_version": {"type": "string"},
                "protocol_version": {"type": "string"},
                "supported_capabilities": {"type": "array", "items": {"type": "string"}},
                "registration_secret": {"type": "string"},
            },
            "required": ["agent_id", "agent_type", "agent_version", "protocol_version", "supported_capabilities", "registration_secret"],
        },
    },
    {
        "name": "unigov_agent_revoke",
        "description": "Revoke an external agent registration and close its active MCP sessions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "agent_id": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["agent_id"],
        },
    },
    {
        "name": "unigov_session_open",
        "description": "Authenticate an external agent and open a bound MCP lifecycle session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "agent_id": {"type": "string"},
                "agent_secret": {"type": "string"},
                "protocol_version": {"type": "string"},
                "workspace_root": {"type": "string"},
                "requested_capabilities": {"type": "array", "items": {"type": "string"}},
                "ttl_seconds": {"type": "integer"},
            },
            "required": ["agent_id", "agent_secret", "protocol_version", "workspace_root"],
        },
    },
    {
        "name": "unigov_session_close",
        "description": "Close or mark disconnected an active MCP session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "disconnect": {"type": "boolean"},
            },
            "required": ["session_id", "agent_id"],
        },
    },
    {
        "name": "unigov_discover_tasks",
        "description": "Read-only governed task discovery for an authenticated MCP session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
            },
            "required": ["session_id", "agent_id"],
        },
    },
    {
        "name": "unigov_claim_governed_task",
        "description": "Atomically claim an eligible task under an authenticated MCP session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "lease_seconds": {"type": "integer"},
                "expected_revision": {"type": "string"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id"],
        },
    },
    {
        "name": "unigov_execution_start",
        "description": "Start governed execution for a claimed task after policy and human approval checks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "capability": {"type": "string"},
                "operation": {"type": "string"},
                "operation_scope": {"type": "object"},
                "approval_id": {"type": "string"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision", "capability"],
        },
    },
    {
        "name": "unigov_heartbeat",
        "description": "Renew lease for the owning agent with an active session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "lease_seconds": {"type": "integer"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision"],
        },
    },
    {
        "name": "unigov_report_progress",
        "description": "Report structured execution progress (cannot declare COMPLETED).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "message": {"type": "string"},
                "progress_pct": {"type": "integer"},
                "stage": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision", "message"],
        },
    },
    {
        "name": "unigov_submit_evidence",
        "description": "Submit completion candidate evidence for independent UniGov verification.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "changed_files": {"type": "array", "items": {"type": "string"}},
                "test_command": {"type": "string"},
                "workspace_root": {"type": "string"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision", "changed_files", "test_command", "workspace_root"],
        },
    },
    {
        "name": "unigov_cancel_task",
        "description": "Governed cancellation of an active claimed task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "reason": {"type": "string"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision"],
        },
    },
    {
        "name": "unigov_recover_execution",
        "description": "Deterministic recovery check on reconnection.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "expected_revision": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "expected_revision"],
        },
    },
    {
        "name": "unigov_diagnostics",
        "description": "Read-only diagnostics for an authenticated MCP session and agent.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
            },
            "required": ["session_id", "agent_id"],
        },
    },
    {
        "name": "unigov_invoke",
        "description": "Invoke a UniGov capability through the Unified Invocation Contract (UF-MA-07).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "capability_id": {"type": "string"},
                "parameters": {"type": "object"},
                "actor_id": {"type": "string"},
                "principal_type": {"type": "string"},
                "task_id": {"type": "string"},
                "context_query": {"type": "string"},
                "idempotency_key": {"type": "string"},
                "timeout_seconds": {"type": "number"},
            },
            "required": ["capability_id"],
        },
    },
]
