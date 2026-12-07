"""
UniMemory Exception Taxonomy
============================
Structured, observable exceptions eliminating silent fallbacks and swallowed errors.
"""


class UniMemoryError(Exception):
    """Base exception for all UniMemory subsystem errors."""


class UniMemoryDatabaseError(UniMemoryError):
    """Base exception for SQLite storage, connection, and transaction errors."""


class DatabasePermissionError(UniMemoryDatabaseError):
    """Raised when the database path or file cannot be opened/written due to permissions or missing RO target."""


class DatabaseLockError(UniMemoryDatabaseError):
    """Raised when SQLite lock/busy contention prevents completing an operation."""


class DatabaseCorruptionError(UniMemoryDatabaseError):
    """Raised when SQLite reports database or index corruption."""


class DatabaseSchemaError(UniMemoryDatabaseError):
    """Raised when schema validation or PRAGMA enforcement fails."""


class DatabaseMigrationError(UniMemoryDatabaseError):
    """Raised when a versioned schema or legacy data migration fails."""


class BeaconSecurityError(UniMemoryError):
    """Raised when a strict Beacon security boundary is violated."""


class RetrievalError(UniMemoryError):
    """Raised when FTS5 or graph retrieval fails and must remain observable."""


class ProceduralAuthorizationError(UniMemoryError):
    """Raised when an unauthorized caller attempts to approve or bypass a procedural invariant."""


class WorkingMemoryCapacityError(UniMemoryError):
    """Raised when working memory scope capacity is exhausted by PINNED items."""
