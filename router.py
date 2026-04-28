from __future__ import annotations

import math
import random
from collections import deque
from typing import List, Optional, Set, Tuple

from coupling import CouplingGraph
from dag import DAGData, build_twoq_dag
from ir import PhysicalOp, SabreConfig, SabrePassResult, SabreResult, TwoQGate
from mapping import MappingState


class SabreRouter:
    def __init__(self, coupling: CouplingGraph, config: SabreConfig | None = None) -> None:
        self.coupling = coupling
        self.config = config or SabreConfig()
        self.rng = random.Random(self.config.seed)

    def route_with_restarts(
        self,
        gates: List[TwoQGate],
        num_logical_qubits: int,
        num_restarts: int = 5,
    ) -> SabreResult:
        """
        Forward -> Backward -> Forward.
        This mirrors the reverse-traversal idea in the paper:
        use a backward pass to improve the initial mapping for the final forward pass.
        """
        if not gates:
            empty_mapping = MappingState.random(
                num_logical_qubits=num_logical_qubits,
                num_physical_qubits=self.coupling.num_physical_qubits,
                rng=self.rng,
            ).export_real_mapping()
            return SabreResult(
                best_initial_mapping=empty_mapping,
                best_final_mapping=empty_mapping,
                physical_ops=[],
                inserted_swaps=0,
                executed_twoq_gates=0,
                restart_id=0,
            )

        best_result: Optional[SabreResult] = None
        reversed_gates = list(reversed(gates))

        for restart_id in range(num_restarts):
            seed_mapping = MappingState.random(
                num_logical_qubits=num_logical_qubits,
                num_physical_qubits=self.coupling.num_physical_qubits,
                rng=self.rng,
            )

            # pass 1: forward
            pass1 = self._run_pass(
                gates=gates,
                num_logical_qubits=num_logical_qubits,
                init_mapping=seed_mapping,
                keep_output=False,
            )

            # pass 2: backward on reversed circuit
            pass2 = self._run_pass(
                gates=reversed_gates,
                num_logical_qubits=num_logical_qubits,
                init_mapping=pass1.final_mapping,
                keep_output=False,
            )

            improved_initial_mapping = pass2.final_mapping.copy()

            # pass 3: final forward pass with improved initial mapping
            pass3 = self._run_pass(
                gates=gates,
                num_logical_qubits=num_logical_qubits,
                init_mapping=improved_initial_mapping,
                keep_output=True,
            )

            candidate = SabreResult(
                best_initial_mapping=improved_initial_mapping.export_real_mapping(),
                best_final_mapping=pass3.final_mapping.export_real_mapping(),
                physical_ops=pass3.physical_ops,
                inserted_swaps=pass3.inserted_swaps,
                executed_twoq_gates=pass3.executed_twoq_gates,
                restart_id=restart_id,
            )

            if best_result is None:
                best_result = candidate
            else:
                # Primary objective: fewer inserted SWAPs / gates.
                # Secondary objective: shorter output op list.
                if (
                    candidate.inserted_swaps < best_result.inserted_swaps
                    or (
                        candidate.inserted_swaps == best_result.inserted_swaps
                        and len(candidate.physical_ops) < len(best_result.physical_ops)
                    )
                ):
                    best_result = candidate

        assert best_result is not None
        return best_result

    def _run_pass(
        self,
        gates: List[TwoQGate],
        num_logical_qubits: int,
        init_mapping: MappingState,
        keep_output: bool,
    ) -> SabrePassResult:
        dag = build_twoq_dag(gates)
        mapping = init_mapping.copy()

        remaining_preds = [len(p) for p in dag.preds]
        front_layer = set(dag.initial_front_layer)

        num_physical = self.coupling.num_physical_qubits
        decay = [1.0] * num_physical   # indexed by occupant id; here occupant ids range to num_physical-1
        swap_steps_since_reset = 0

        output_ops: List[PhysicalOp] = []
        inserted_swaps = 0
        executed_twoq_gates = 0

        while front_layer:
            executable = self._find_executable_front_layer(front_layer, dag, mapping)

            if executable:
                for gid in sorted(executable):
                    if gid not in front_layer:
                        continue
                    gate = dag.gates[gid]
                    p0, p1 = mapping.logical_pair_to_physical(gate.q1, gate.q2)

                    if keep_output:
                        output_ops.append(PhysicalOp(name=gate.name, p0=p0, p1=p1))

                    front_layer.remove(gid)
                    executed_twoq_gates += 1

                    for succ in dag.succs[gid]:
                        remaining_preds[succ] -= 1
                        if remaining_preds[succ] == 0:
                            front_layer.add(succ)

                # Paper resets decay after executing gates; eval also resets every few swap steps.
                decay = [1.0] * num_physical
                swap_steps_since_reset = 0
                continue

            ext_set = self._build_extended_set(front_layer, dag)
            candidate_edges = self._obtain_swap_candidates(front_layer, dag, mapping)

            if not candidate_edges:
                raise RuntimeError("No SWAP candidates found. Check coupling graph connectivity.")

            best_edge: Optional[Tuple[int, int]] = None
            best_score = math.inf

            for edge in sorted(candidate_edges):
                temp = mapping.copy()
                temp.swap_physical(edge[0], edge[1])

                score = self._heuristic_cost(
                    front_layer=front_layer,
                    ext_set=ext_set,
                    dag=dag,
                    mapping_after_swap=temp,
                    candidate_edge=edge,
                    mapping_before_swap=mapping,
                    decay=decay,
                )

                if score < best_score:
                    best_score = score
                    best_edge = edge

            assert best_edge is not None

            # apply best swap
            p0, p1 = best_edge
            occ0 = mapping.physical_to_occupant[p0]
            occ1 = mapping.physical_to_occupant[p1]

            mapping.swap_physical(p0, p1)
            inserted_swaps += 1
            swap_steps_since_reset += 1

            if keep_output:
                output_ops.append(PhysicalOp(name="swap", p0=p0, p1=p1))

            decay[occ0] += self.config.decay_delta
            decay[occ1] += self.config.decay_delta

            if swap_steps_since_reset >= self.config.decay_reset_interval:
                decay = [1.0] * num_physical
                swap_steps_since_reset = 0

        return SabrePassResult(
            final_mapping=mapping,
            physical_ops=output_ops,
            inserted_swaps=inserted_swaps,
            executed_twoq_gates=executed_twoq_gates,
        )

    def _find_executable_front_layer(
        self,
        front_layer: Set[int],
        dag: DAGData,
        mapping: MappingState,
    ) -> List[int]:
        executable = []
        for gid in front_layer:
            gate = dag.gates[gid]
            p0, p1 = mapping.logical_pair_to_physical(gate.q1, gate.q2)
            if self.coupling.is_adjacent(p0, p1):
                executable.append(gid)
        return executable

    def _build_extended_set(
        self,
        front_layer: Set[int],
        dag: DAGData,
    ) -> List[int]:
        """
        Paper uses an Extended Set E for look-ahead.
        Here we BFS outward from the front layer and collect closest successors.
        """
        if self.config.extended_set_size <= 0:
            return []

        ext: List[int] = []
        visited = set(front_layer)
        q = deque(sorted(front_layer))

        while q and len(ext) < self.config.extended_set_size:
            gid = q.popleft()
            for succ in sorted(dag.succs[gid]):
                if succ in visited:
                    continue
                visited.add(succ)
                ext.append(succ)
                q.append(succ)
                if len(ext) >= self.config.extended_set_size:
                    break

        return ext

    def _obtain_swap_candidates(
        self,
        front_layer: Set[int],
        dag: DAGData,
        mapping: MappingState,
    ) -> Set[Tuple[int, int]]:
        """
        Only consider SWAPs touching qubits in the front layer,
        which is the key search-space reduction in SABRE.
        """
        candidate_edges: Set[Tuple[int, int]] = set()

        active_phys: Set[int] = set()
        for gid in front_layer:
            gate = dag.gates[gid]
            p0, p1 = mapping.logical_pair_to_physical(gate.q1, gate.q2)
            active_phys.add(p0)
            active_phys.add(p1)

        for p in active_phys:
            for nbr in self.coupling.neighbors(p):
                edge = tuple(sorted((p, nbr)))
                candidate_edges.add(edge)

        return candidate_edges

    def _heuristic_cost(
        self,
        front_layer: Set[int],
        ext_set: List[int],
        dag: DAGData,
        mapping_after_swap: MappingState,
        candidate_edge: Tuple[int, int],
        mapping_before_swap: MappingState,
        decay: List[float],
    ) -> float:
        """
        H = decay_factor * (avg_front_distance + W * avg_ext_distance)
        This follows the paper's look-ahead + decay heuristic design.
        """
        front_cost = self._average_distance(front_layer, dag, mapping_after_swap)
        ext_cost = self._average_distance(ext_set, dag, mapping_after_swap) if ext_set else 0.0

        p0, p1 = candidate_edge
        occ0 = mapping_before_swap.physical_to_occupant[p0]
        occ1 = mapping_before_swap.physical_to_occupant[p1]
        decay_factor = max(decay[occ0], decay[occ1])

        return decay_factor * (front_cost + self.config.lookahead_weight * ext_cost)

    def _average_distance(
        self,
        gate_ids,
        dag: DAGData,
        mapping: MappingState,
    ) -> float:
        gate_ids = list(gate_ids)
        if not gate_ids:
            return 0.0

        total = 0.0
        for gid in gate_ids:
            gate = dag.gates[gid]
            p0, p1 = mapping.logical_pair_to_physical(gate.q1, gate.q2)
            total += self.coupling.dist[p0][p1]
        return total / len(gate_ids)
