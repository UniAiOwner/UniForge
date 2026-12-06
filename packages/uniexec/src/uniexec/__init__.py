"""UniExec 2.0 — independent, policy-governed execution runtime."""

from uniexec.audit import AuditHead, AuditIntegrityError, SQLiteAuditSink
from uniexec.broker import CapabilityBroker, HostAction
from uniexec.capabilities import CapabilityAuthority, CapabilityError, CapabilityGrant
from uniexec.engine import UniExecEngine
from uniexec.models import ExecutionRequest, ExecutionResult, ExecutionStatus
from uniexec.policy import ExecutionPolicy, PolicyBroker, PolicyContext
from uniexec.rpc import HostRPCTransport, RPCProtocolError
from uniexec.session import ExecutionSession, ExecutionSessionManager, ExecutionSessionState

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
