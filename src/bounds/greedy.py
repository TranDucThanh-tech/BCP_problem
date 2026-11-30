from __future__ import annotations

import time
from dataclasses import dataclass
from src.graph.graph import Graph
from src.bcp.bcp_validator import BCPValidator


@dataclass(frozen=True)
class GreedyResult:
    colors: dict[int, int]
    span: int
    strategy_name: str
    time_taken: float
    is_valid: bool


class BCPGreedyColorer:
    """Reusable greedy coloring framework for the Bandwidth Coloring Problem."""

    @staticmethod
    def _find_first_feasible_color(
        v_id: int,
        adj: dict[int, list[tuple[int, int]]],
        color_map: dict[int, int],
    ) -> int:
        """Find the smallest positive integer c >= 1 such that |c - color[u]| >= w for all colored neighbors u."""
        forbidden_intervals: list[tuple[int, int]] = []
        for u_id, w in adj[v_id]:
            if u_id in color_map:
                c_u = color_map[u_id]
                forbidden_intervals.append((c_u - w + 1, c_u + w - 1))

        c = 1
        while True:
            # Check if c falls in any forbidden interval
            in_forbidden = False
            for low, high in forbidden_intervals:
                if low <= c <= high:
                    in_forbidden = True
                    c = high + 1  # jump past the forbidden window
                    break
            if not in_forbidden:
                return c

    @classmethod
    def color_with_order(
        cls,
        graph: Graph,
        vertex_order: list[int],
        strategy_name: str = "custom",
    ) -> GreedyResult:
        """Color graph using a static vertex ordering."""
        start_time = time.perf_counter()
        vertices = graph.get_vertices()

        if not vertices:
            return GreedyResult(
                colors={},
                span=0,
                strategy_name=strategy_name,
                time_taken=time.perf_counter() - start_time,
                is_valid=True,
            )

        # Adjacency list: v -> [(neighbor, weight)]
        adj: dict[int, list[tuple[int, int]]] = {v.id: [] for v in vertices}
        for e in graph.get_edges():
            adj[e.u.id].append((e.v.id, e.weight))
            adj[e.v.id].append((e.u.id, e.weight))

        color_map: dict[int, int] = {}
        for v_id in vertex_order:
            color_map[v_id] = cls._find_first_feasible_color(v_id, adj, color_map)

        span = max(color_map.values()) if color_map else 0
        elapsed = time.perf_counter() - start_time
        is_valid = BCPValidator.is_valid(graph, color_map, max_span=span)

        return GreedyResult(
            colors=color_map,
            span=span,
            strategy_name=strategy_name,
            time_taken=elapsed,
            is_valid=is_valid,
        )

    @classmethod
    def _color_dynamic_dsatur(cls, graph: Graph, strategy_name: str = "bcp_domain_size") -> GreedyResult:
        """Dynamic BCP DSATUR heuristic: iteratively select the uncolored vertex with

        the highest conflict pressure (sum of bandwidths to already colored neighbors).
        """
        start_time = time.perf_counter()
        vertices = graph.get_vertices()

        if not vertices:
            return GreedyResult({}, 0, strategy_name, time.perf_counter() - start_time, True)

        adj: dict[int, list[tuple[int, int]]] = {v.id: [] for v in vertices}
        for e in graph.get_edges():
            adj[e.u.id].append((e.v.id, e.weight))
            adj[e.v.id].append((e.u.id, e.weight))

        uncolored = set(adj.keys())
        # Saturation score: sum of edge weights to colored neighbors
        saturation: dict[int, int] = {v_id: 0 for v_id in uncolored}
        # Degree tie-breaker
        degree: dict[int, int] = {v_id: len(adj[v_id]) for v_id in uncolored}

        color_map: dict[int, int] = {}

        while uncolored:
            # Pick vertex with maximum saturation, tie-break by degree
            best_v = max(uncolored, key=lambda v: (saturation[v], degree[v], -v))
            uncolored.remove(best_v)

            chosen_color = cls._find_first_feasible_color(best_v, adj, color_map)
            color_map[best_v] = chosen_color

            # Update saturation for neighbors of best_v
            for neighbor_id, w in adj[best_v]:
                if neighbor_id in uncolored:
                    saturation[neighbor_id] += w

        span = max(color_map.values()) if color_map else 0
        elapsed = time.perf_counter() - start_time
        is_valid = BCPValidator.is_valid(graph, color_map, max_span=span)

        return GreedyResult(
            colors=color_map,
            span=span,
            strategy_name=strategy_name,
            time_taken=elapsed,
            is_valid=is_valid,
        )

    @classmethod
    def color(cls, graph: Graph, strategy: str = "degree_desc") -> GreedyResult:
        """Color graph using the specified static or dynamic greedy strategy."""
        vertices = graph.get_vertices()
        if not vertices:
            return GreedyResult({}, 0, strategy, 0.0, True)

        adj: dict[int, list[tuple[int, int]]] = {v.id: [] for v in vertices}
        for e in graph.get_edges():
            adj[e.u.id].append((e.v.id, e.weight))
            adj[e.v.id].append((e.u.id, e.weight))

        norm_strategy = strategy.lower().replace("-", "_")

        if norm_strategy in ("bcp_domain_size", "domain_size", "dsatur"):
            return cls._color_dynamic_dsatur(graph, strategy_name=strategy)

        if norm_strategy in ("degree_desc", "degree"):
            # Sort by degree descending
            order = sorted(adj.keys(), key=lambda v: (len(adj[v]), -v), reverse=True)
            return cls.color_with_order(graph, order, strategy_name=strategy)

        if norm_strategy in ("max_incident_weight_desc", "max_incident_weight", "bcp_max_incident_weight"):
            # Sort by maximum incident edge weight descending
            max_w = {v: max((w for _, w in adj[v]), default=0) for v in adj}
            order = sorted(adj.keys(), key=lambda v: (max_w[v], len(adj[v]), -v), reverse=True)
            return cls.color_with_order(graph, order, strategy_name=strategy)

        if norm_strategy in ("weighted_degree_desc", "weighted_degree", "bcp_weighted_degree"):
            # Sort by sum of incident edge weights descending
            sum_w = {v: sum((w for _, w in adj[v])) for v in adj}
            order = sorted(adj.keys(), key=lambda v: (sum_w[v], len(adj[v]), -v), reverse=True)
            return cls.color_with_order(graph, order, strategy_name=strategy)

        raise ValueError(
            f"Unknown greedy strategy: '{strategy}'. "
            f"Supported: 'degree_desc', 'max_incident_weight_desc', 'weighted_degree_desc', 'bcp_domain_size'"
        )


def run_multiple_greedy(graph: Graph, strategies: list[str]) -> list[GreedyResult]:
    """Execute multiple greedy heuristics and return all results."""
    results = []
    for strat in strategies:
        results.append(BCPGreedyColorer.color(graph, strategy=strat))
    return results
