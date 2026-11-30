from __future__ import annotations

import time
from dataclasses import dataclass, field
from src.graph.graph import Graph


@dataclass(frozen=True)
class CliqueResult:
    clique: list[int]
    size: int
    computation_time: float
    is_valid: bool
    lower_bound: int


class CliqueFinder:
    """Heuristic clique finder for computing structural lower bounds in BCP graphs.

    In BCP, all edge weights are positive (w(u, v) >= 1). Therefore, every pair of
    vertices in a clique must receive distinct colors, yielding LB >= |C|.
    """

    @staticmethod
    def validate_clique(graph: Graph, vertices: list[int] | set[int]) -> bool:
        """Validate that the given vertices actually form a clique in graph."""
        v_list = list(vertices)
        if len(v_list) <= 1:
            return True

        # Build fast adjacency lookup
        adj_set: dict[int, set[int]] = {v.id: set() for v in graph.get_vertices()}
        for edge in graph.get_edges():
            adj_set[edge.u.id].add(edge.v.id)
            adj_set[edge.v.id].add(edge.u.id)

        for i in range(len(v_list)):
            u = v_list[i]
            if u not in adj_set:
                return False
            for j in range(i + 1, len(v_list)):
                v = v_list[j]
                if v not in adj_set[u]:
                    return False
        return True

    @classmethod
    def find_clique(
        cls,
        graph: Graph,
        max_seeds: int = 20,
        time_limit_seconds: float = 10.0,
    ) -> CliqueResult:
        """Find a large clique using greedy candidate intersection from promising seeds."""
        start_time = time.perf_counter()
        vertices = graph.get_vertices()

        if not vertices:
            return CliqueResult(
                clique=[],
                size=0,
                computation_time=time.perf_counter() - start_time,
                is_valid=True,
                lower_bound=0,
            )

        if not graph.get_edges():
            first_v = vertices[0].id
            return CliqueResult(
                clique=[first_v],
                size=1,
                computation_time=time.perf_counter() - start_time,
                is_valid=True,
                lower_bound=1,
            )

        # Build adjacency set and vertex degrees
        adj: dict[int, set[int]] = {v.id: set() for v in vertices}
        for edge in graph.get_edges():
            adj[edge.u.id].add(edge.v.id)
            adj[edge.v.id].add(edge.u.id)

        degree = {vid: len(neighbors) for vid, neighbors in adj.items()}
        sorted_vertices = sorted(degree.keys(), key=lambda v: degree[v], reverse=True)

        best_clique: list[int] = []

        # Seed greedy search from highest-degree vertices
        seeds = sorted_vertices[:max_seeds]
        for seed in seeds:
            if time.perf_counter() - start_time > time_limit_seconds:
                break

            current_clique = [seed]
            candidates = set(adj[seed])

            while candidates:
                # Pick vertex in candidates with maximum degree in candidate set
                cand_degrees = {c: len(adj[c] & candidates) for c in candidates}
                next_v = max(candidates, key=lambda c: (cand_degrees[c], degree[c]))

                current_clique.append(next_v)
                candidates &= adj[next_v]

            if len(current_clique) > len(best_clique):
                best_clique = current_clique

        elapsed = time.perf_counter() - start_time
        is_valid = cls.validate_clique(graph, best_clique)
        if not is_valid:
            # Fallback to single vertex
            best_clique = [vertices[0].id]
            is_valid = True

        return CliqueResult(
            clique=best_clique,
            size=len(best_clique),
            computation_time=elapsed,
            is_valid=is_valid,
            lower_bound=len(best_clique),
        )


def compute_combined_lower_bound(graph: Graph, clique_time_limit: float = 10.0) -> tuple[int, dict]:
    """Compute combined LB = max(LB_edge, LB_clique)."""
    edges = graph.get_edges()
    edge_lb = max((e.weight for e in edges), default=0) + 1 if edges else (1 if graph.get_vertices() else 0)

    clique_res = CliqueFinder.find_clique(graph, time_limit_seconds=clique_time_limit)
    clique_lb = clique_res.lower_bound

    combined_lb = max(edge_lb, clique_lb)
    stats = {
        "edge_lb": edge_lb,
        "clique_lb": clique_lb,
        "clique_size": clique_res.size,
        "clique_time": clique_res.computation_time,
        "clique_valid": clique_res.is_valid,
        "combined_lb": combined_lb,
    }
    return combined_lb, stats
