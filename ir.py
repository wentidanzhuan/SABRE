from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

if TYPE_CHECKING:
    from mapping import MappingState


@dataclass(frozen=True)
class TwoQGate:
    """A minimal two-qubit gate IR for SABRE-style routing."""
    name: str
    q1: int
    q2: int

    def logical_pair(self) -> Tuple[int, int]:
        return (self.q1, self.q2)


@dataclass(frozen=True)
class PhysicalOp:
    """
    Output operation on physical qubits.
    - name: e.g. 'cx', 'swap'
    - p0, p1: physical qubit ids
    """
    name: str
    p0: int
    p1: int


@dataclass
class SabreConfig:
    """
    Default values follow the paper's evaluation setup:
    - extended_set_size = 20
    - lookahead_weight = 0.5
    - decay_delta = 0.001
    - decay_reset_interval = 5

    """
    extended_set_size: int = 20
    lookahead_weight: float = 0.5
    decay_delta: float = 0.001
    decay_reset_interval: int = 5
    seed: Optional[int] = None


@dataclass
class SabrePassResult:
    final_mapping: "MappingState"
    physical_ops: List[PhysicalOp]
    inserted_swaps: int
    executed_twoq_gates: int


@dataclass
class SabreResult:
    best_initial_mapping: Dict[int, int]
    best_final_mapping: Dict[int, int]
    physical_ops: List[PhysicalOp]
    inserted_swaps: int
    executed_twoq_gates: int
    restart_id: int
