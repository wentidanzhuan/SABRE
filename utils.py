from __future__ import annotations

from ir import SabreResult


def swap_count_to_cnot_equivalent(inserted_swaps: int) -> int:
    """
    In the paper, 1 SWAP = 3 CNOTs.
    """
    return inserted_swaps * 3


def pretty_print_result(result: SabreResult) -> None:
    print("=" * 60)
    print(f"Best restart           : {result.restart_id}")
    print(f"Inserted SWAPs         : {result.inserted_swaps}")
    print(f"Added CNOT-equivalent  : {swap_count_to_cnot_equivalent(result.inserted_swaps)}")
    print(f"Executed 2Q gates      : {result.executed_twoq_gates}")
    print(f"Initial mapping        : {result.best_initial_mapping}")
    print(f"Final mapping          : {result.best_final_mapping}")
    print(f"Total physical ops     : {len(result.physical_ops)}")
    print("First 20 physical ops  :")
    for op in result.physical_ops[:20]:
        print(f"  {op.name:<5} ({op.p0}, {op.p1})")
    print("=" * 60)
