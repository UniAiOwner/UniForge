"""
UniMemory: Sovereign Cognitive Memory Substrate
===============================================
Authority: UniCortex Cognitive Architecture
"""

from unimemory.engine import UniMemoryEngine, get_engine
from unimemory.exceptions import (
    BeaconSecurityError,
    DatabaseCorruptionError,
    DatabaseLockError,
    DatabaseMigrationError,
    DatabasePermissionError,
    DatabaseSchemaError,
    ProceduralAuthorizationError,
    RetrievalError,
    UniMemoryDatabaseError,
    UniMemoryError,
    WorkingMemoryCapacityError,
)
from unimemory.models import (
    EpisodicEntry,
    MemoryRecallResult,
    SemanticFact,
    SymbolItem,
    WorkingMemoryItem,
)

__version__ = "2026.1.0"
__all__ = [
    "BeaconSecurityError",
    "DatabaseCorruptionError",
    "DatabaseLockError",
    "DatabaseMigrationError",
    "DatabasePermissionError",
    "DatabaseSchemaError",
    "EpisodicEntry",
    "MemoryRecallResult",
    "ProceduralAuthorizationError",
    "RetrievalError",
    "SemanticFact",
    "SymbolItem",
    "UniMemoryDatabaseError",
    "UniMemoryEngine",
    "UniMemoryError",
    "WorkingMemoryCapacityError",
    "WorkingMemoryItem",
    "get_engine",
]
