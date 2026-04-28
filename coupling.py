from __future__ import annotations

from collections import deque
from typing import List, Set, Tuple


class CouplingGraph:
    def __init__(self, num_physical_qubits: int, edges: List[Tuple[int, int]]) -> None:
        self.num_physical_qubits = num_physical_qubits
        self.edges = set()
        self.adj: List[Set[int]] = [set() for _ in range(num_physical_qubits)]

        for u, v in edges:
            if u == v:
                raise ValueError(f"Self-loop is not allowed: ({u}, {v})")
            if not (0 <= u < num_physical_qubits and 0 <= v < num_physical_qubits):
                raise ValueError(f"Edge ({u}, {v}) out of range.")
            a, b = sorted((u, v))
            if (a, b) in self.edges:
                continue
            self.edges.add((a, b))
            self.adj[a].add(b)
            self.adj[b].add(a)

        self.dist = self._all_pairs_shortest_paths()

    def is_adjacent(self, u: int, v: int) -> bool:
        return v in self.adj[u]

    def neighbors(self, u: int) -> Set[int]:
        return self.adj[u]

    def _all_pairs_shortest_paths(self) -> List[List[int]]:
        """
        Sparse-graph BFS APSP.
        Paper mentions Floyd-Warshall preprocessing for D[][].
        For sparse NISQ coupling graphs, BFS from each source is simpler and practical.
        """
        n = self.num_physical_qubits
        inf = 10**9
        dist = [[inf] * n for _ in range(n)]
        for s in range(n):
            dist[s][s] = 0
            q = deque([s])
            while q:
                u = q.popleft()
                for v in self.adj[u]:
                    if dist[s][v] == inf:
                        dist[s][v] = dist[s][u] + 1
                        q.append(v)
        return dist
