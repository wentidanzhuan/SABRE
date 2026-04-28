from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Set

from ir import TwoQGate


@dataclass
class DAGData:
    gates: List[TwoQGate]
    preds: List[Set[int]]
    succs: List[Set[int]]
    initial_front_layer: Set[int]


def build_twoq_dag(gates: List[TwoQGate]) -> DAGData:
    """
    Build a DAG over two-qubit gates only, as in the paper's preprocessing.
    If two gates touch the same logical qubit and one appears earlier, add dependency.
    """
    preds: List[Set[int]] = [set() for _ in gates]
    succs: List[Set[int]] = [set() for _ in gates]
    last_touch: Dict[int, int] = {}

    for gid, gate in enumerate(gates):
        for q in gate.logical_pair():
            if q in last_touch:
                p = last_touch[q]
                preds[gid].add(p)
                succs[p].add(gid)
            last_touch[q] = gid

    front = {gid for gid, p in enumerate(preds) if len(p) == 0}
    return DAGData(gates=gates, preds=preds, succs=succs, initial_front_layer=front)
