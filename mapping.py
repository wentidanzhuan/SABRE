from __future__ import annotations

import random
from typing import Dict, List, Tuple


class MappingState:
    """
    logical_to_physical: only for real logical qubits [0, num_logical_qubits)
    physical_to_occupant: occupant ids for all physical sites.
      - real logical ids: [0, num_logical_qubits)
      - dummy ids:       [num_logical_qubits, num_physical_qubits)
    Dummy occupants let us use free physical locations as routing space.
    """

    def __init__(
        self,
        logical_to_physical: Dict[int, int],
        physical_to_occupant: List[int],
        num_logical_qubits: int,
    ) -> None:
        self.logical_to_physical = dict(logical_to_physical)
        self.physical_to_occupant = list(physical_to_occupant)
        self.num_logical_qubits = num_logical_qubits

    @classmethod
    def random(
        cls,
        num_logical_qubits: int,
        num_physical_qubits: int,
        rng: random.Random,
    ) -> "MappingState":
        if num_logical_qubits > num_physical_qubits:
            raise ValueError("num_logical_qubits cannot exceed num_physical_qubits.")

        chosen_phys = list(range(num_physical_qubits))
        rng.shuffle(chosen_phys)

        logical_to_physical: Dict[int, int] = {}
        physical_to_occupant = [-1] * num_physical_qubits

        # assign real logical qubits
        for q in range(num_logical_qubits):
            p = chosen_phys[q]
            logical_to_physical[q] = p
            physical_to_occupant[p] = q

        # fill remaining physical sites with dummy occupants
        dummy_id = num_logical_qubits
        for p in range(num_physical_qubits):
            if physical_to_occupant[p] == -1:
                physical_to_occupant[p] = dummy_id
                dummy_id += 1

        return cls(
            logical_to_physical=logical_to_physical,
            physical_to_occupant=physical_to_occupant,
            num_logical_qubits=num_logical_qubits,
        )

    def copy(self) -> "MappingState":
        return MappingState(
            logical_to_physical=self.logical_to_physical,
            physical_to_occupant=self.physical_to_occupant,
            num_logical_qubits=self.num_logical_qubits,
        )

    def swap_physical(self, p0: int, p1: int) -> None:
        occ0 = self.physical_to_occupant[p0]
        occ1 = self.physical_to_occupant[p1]

        self.physical_to_occupant[p0], self.physical_to_occupant[p1] = occ1, occ0

        if occ0 < self.num_logical_qubits:
            self.logical_to_physical[occ0] = p1
        if occ1 < self.num_logical_qubits:
            self.logical_to_physical[occ1] = p0

    def logical_pair_to_physical(self, q0: int, q1: int) -> Tuple[int, int]:
        return self.logical_to_physical[q0], self.logical_to_physical[q1]

    def export_real_mapping(self) -> Dict[int, int]:
        return dict(self.logical_to_physical)
