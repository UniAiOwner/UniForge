"""Pure IPC, event, and lease contracts owned by UniBus.

Contains zero sqlite3/os/Path I/O and zero module-level mutable hook globals.
Context schemas live in `unimemory.context_contracts`, secret redaction lives
in `univerify.redaction`, workspace path resolution lives in `unigov.workspace`,
and governance decision verification uses `uniskill.governance_port.GovernanceVerifier`.
"""

from __future__ import annotations

BUS_CONTRACT_VERSION = "1.0"

__all__ = ["BUS_CONTRACT_VERSION"]
