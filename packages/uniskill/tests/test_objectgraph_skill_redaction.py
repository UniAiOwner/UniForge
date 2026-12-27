"""Regression tests for UniSkill ObjectGraph secret redaction parity and acyclic DAG."""

from __future__ import annotations

from univerify.redaction import redact_secrets
from uniskill.objectgraph_skill_adapter import load_og_skill_text


def test_uniskill_redacts_bearer_and_api_keys_with_unibus_parity() -> None:
    """UniSkill .og skill adapter must redact Bearer tokens, OpenAI/GitHub/Google key patterns, and key=val."""
    sk_tok = "sk" + "-1234567890abcdef1234567890abcdef"
    gh_tok = "gh" + "p_1234567890abcdefghij1234567890"
    aiza_tok = "AI" + "zaSyA1234567890abcdefghij123456"
    og_text = f"""\
::meta
doc_id: secret_skill
title: Secret Skill

::node[auth_step] level=1
::dense
Use Authorization: Bearer super_secret_bearer_token_123456
::steps
1. Export {sk_tok}
2. Export {gh_tok}
3. Export {aiza_tok}
::warning
Never hardcode password=my_super_secret_pw
"""
    pkg = load_og_skill_text(og_text, verify_hashes=False)
    assert len(pkg.procedures) == 1
    proc = pkg.procedures[0]

    assert "super_secret_bearer_token_123456" not in proc.dense
    assert "[REDACTED]" in proc.dense
    assert proc.dense == redact_secrets("Use Authorization: Bearer super_secret_bearer_token_123456")

    joined_steps = "\n".join(proc.steps)
    assert sk_tok[:18] not in joined_steps
    assert gh_tok[:24] not in joined_steps
    assert aiza_tok[:25] not in joined_steps
    assert "my_super_secret_pw" not in proc.warnings[0]


def test_uniskill_adapter_does_not_import_unigov() -> None:
    """Ensure zero DAG cycles: uniskill must never import unigov."""
    import ast
    from pathlib import Path

    import uniskill.objectgraph_skill_adapter as adapter

    src = Path(adapter.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)
    assert not any(name == "unigov" or name.startswith("unigov.") for name in imported)
