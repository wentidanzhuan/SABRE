from __future__ import annotations

from coupling import CouplingGraph
from ir import SabreConfig, TwoQGate
from router import SabreRouter
from utils import pretty_print_result


if __name__ == "__main__":
    # Example: 6 physical qubits in a ring
    coupling = CouplingGraph(
        num_physical_qubits=6,
        edges=[
            (0, 1), (1, 2), (2, 3),
            (3, 4), (4, 5), (5, 0),
        ],
    )

    # Example logical circuit (only two-qubit gates for this reproduction scaffold)
    gates = [
        TwoQGate("cx", 0, 3),
        TwoQGate("cx", 1, 4),
        TwoQGate("cx", 0, 2),
        TwoQGate("cx", 3, 5),
        TwoQGate("cx", 2, 4),
        TwoQGate("cx", 1, 5),
    ]

    router = SabreRouter(
        coupling=coupling,
        config=SabreConfig(
            extended_set_size=20,
            lookahead_weight=0.5,
            decay_delta=0.001,
            decay_reset_interval=5,
            seed=1234,
        ),
    )

    result = router.route_with_restarts(
        gates=gates,
        num_logical_qubits=6,
        num_restarts=5,
    )

    pretty_print_result(result)
