"""
Typed Proof Obligation & Expression AST Models for UniVerify Formal Proof Engine.

Expressions are represented as validated, structured AST nodes—never arbitrary
executable Python strings.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Union
from pydantic import BaseModel, Field, model_validator


VarSort = Literal["int", "real", "bool"]
CompareOp = Literal["==", "!=", "<", "<=", ">", ">="]
ArithOp = Literal["+", "-", "*"]
BoolCombOp = Literal["and", "or"]


class VarRef(BaseModel):
    kind: Literal["var"] = "var"
    name: str


class IntConst(BaseModel):
    kind: Literal["int"] = "int"
    value: int

    @model_validator(mode="before")
    @classmethod
    def _reject_bool(cls, data: Any) -> Any:
        if isinstance(data, dict) and isinstance(data.get("value"), bool):
            raise ValueError("Boolean value is not valid for IntConst")
        return data


class RealConst(BaseModel):
    kind: Literal["real"] = "real"
    value: float


class BoolConst(BaseModel):
    kind: Literal["bool"] = "bool"
    value: bool


class UnaryOp(BaseModel):
    kind: Literal["unary"] = "unary"
    op: Literal["not", "neg"]
    operand: ExprNode


class BinOp(BaseModel):
    kind: Literal["binop"] = "binop"
    op: ArithOp
    left: ExprNode
    right: ExprNode


class CmpOp(BaseModel):
    kind: Literal["cmp"] = "cmp"
    op: CompareOp
    left: ExprNode
    right: ExprNode


class BoolOp(BaseModel):
    kind: Literal["boolop"] = "boolop"
    op: BoolCombOp
    args: List[ExprNode] = Field(min_length=1)


ExprNode = Union[VarRef, IntConst, RealConst, BoolConst, UnaryOp, BinOp, CmpOp, BoolOp]
UnaryOp.model_rebuild()
BinOp.model_rebuild()
CmpOp.model_rebuild()
BoolOp.model_rebuild()


class SolverConfiguration(BaseModel):
    solver_name: str = "z3"
    solver_version: str = ""
    timeout_ms: int = Field(default=2000, ge=1, le=60000)


def canonical_sha256(payload: Dict[str, Any]) -> str:
    """Compute deterministic SHA-256 over canonical UTF-8 JSON."""
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ProofObligation(BaseModel):
    """Formal verification obligation with explicit assumptions and provenance."""

    obligation_id: str
    obligation_type: str
    description: str
    variables: Dict[str, VarSort] = Field(default_factory=dict)
    assumptions: List[ExprNode] = Field(default_factory=list)
    property_expr: ExprNode
    initial_state: Optional[ExprNode] = None
    transition_relation: Optional[ExprNode] = None
    invariants: List[ExprNode] = Field(default_factory=list)
    source_artifact_digest: Optional[str] = None
    model_digest: str = ""
    timeout_ms: int = Field(default=2000, ge=1, le=60000)
    solver_configuration: SolverConfiguration = Field(default_factory=SolverConfiguration)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    @model_validator(mode="after")
    def _populate_digest(self) -> "ProofObligation":
        if not self.model_digest:
            digest_payload = {
                "obligation_id": self.obligation_id,
                "obligation_type": self.obligation_type,
                "variables": self.variables,
                "assumptions": [a.model_dump() for a in self.assumptions],
                "property_expr": self.property_expr.model_dump(),
                "initial_state": self.initial_state.model_dump() if self.initial_state else None,
                "transition_relation": (
                    self.transition_relation.model_dump() if self.transition_relation else None
                ),
                "invariants": [i.model_dump() for i in self.invariants],
                "source_artifact_digest": self.source_artifact_digest,
            }
            self.model_digest = canonical_sha256(digest_payload)
        return self
