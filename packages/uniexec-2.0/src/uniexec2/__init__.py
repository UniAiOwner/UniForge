"""UniExec 2.0 — independent, policy-governed execution runtime."""

from uniexec2.audit import AuditHead, AuditIntegrityError, SQLiteAuditSink
from uniexec2.broker import CapabilityBroker, HostAction
from uniexec2.capabilities import CapabilityAuthority, CapabilityError, CapabilityGrant
from uniexec2.engine import UniExecEngine
from uniexec2.models import ExecutionRequest, ExecutionResult, ExecutionStatus
from uniexec2.policy import ExecutionPolicy, PolicyBroker, PolicyContext
from uniexec2.rpc import HostRPCTransport, RPCProtocolError
from uniexec2.session import ExecutionSession, ExecutionSessionManager, ExecutionSessionState

__version__ = "2.0.0a0"

__all__ = [
    "AuditHead",
    "AuditIntegrityError",
    "CapabilityAuthority",
    "CapabilityBroker",
    "CapabilityError",
    "CapabilityGrant",
    "ExecutionPolicy",
    "ExecutionRequest",
    "ExecutionResult",
    "ExecutionSession",
    "ExecutionSessionManager",
    "ExecutionSessionState",
    "ExecutionStatus",
    "HostAction",
    "HostRPCTransport",
    "PolicyBroker",
    "PolicyContext",
    "RPCProtocolError",
    "SQLiteAuditSink",
    "UniExecEngine",
]
