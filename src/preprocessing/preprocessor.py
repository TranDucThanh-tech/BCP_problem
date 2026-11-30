from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from src.graph.graph import Graph
from src.graph.vertex import Vertex


@dataclass(frozen=True)
class StaticPreprocessResult:
    isolated_vertices: list[int]
    components: list[Graph]
    original_vertex_count: int
    original_edge_count: int
    processed_vertex_count: int
    processed_edge_count: int
    component_count: int
    time_taken: float


@dataclass(frozen=True)
class KPreprocessResult:
    is_feasible: bool
    reason: str
    domains: dict[int, set[int]]
    forbidden_windows: dict[int, tuple[int, int]]
    empty_domain_vertices: list[int]
    reduction_ratio: float
    time_taken: float


class StaticPreprocessor:
    """Static graph preprocessing for BCP:

    - Isolated vertex extraction: degree-0 vertices can be removed and colored with 1 upon reconstruction.
    - Connected component decomposition: each connected component can be solved independently.
    """

    @classmethod
    def preprocess(cls, graph: Graph) -> StaticPreprocessResult:
        start_time = time.perf_counter()
        vertices = graph.get_vertices()
        edges = graph.get_edges()

        if not vertices:
            return StaticPreprocessResult(
                isolated_vertices=[],
                components=[],
                original_vertex_count=0,
                original_edge_count=0,
                processed_vertex_count=0,
                processed_edge_count=0,
                component_count=0,
                time_taken=time.perf_counter() - start_time,
            )

        # Adjacency map
        adj: dict[int, list[tuple[int, int]]] = {v.id: [] for v in vertices}
        for e in edges:
            adj[e.u.id].append((e.v.id, e.weight))
            adj[e.v.id].append((e.u.id, e.weight))

        # 1. Identify isolated vertices (degree 0)
        isolated_vertices = [v_id for v_id, nbrs in adj.items() if not nbrs]
        isolated_set = set(isolated_vertices)

        # 2. Find connected components on remaining vertices
        remaining_vertices = [v_id for v_id in adj if v_id not in isolated_set]
        visited = set()
        components: list[Graph] = []

        for v_id in remaining_vertices:
            if v_id in visited:
                continue
            # BFS to find component vertices
            comp_vertices = []
            queue = deque([v_id])
            visited.add(v_id)

            while queue:
                curr = queue.popleft()
                comp_vertices.append(curr)
                for nxt, _ in adj[curr]:
                    if nxt not in visited and nxt not in isolated_set:
                        visited.add(nxt)
                        queue.append(nxt)

            # Build component subgraph
            comp_set = set(comp_vertices)
            comp_graph = Graph()
            for vid in comp_vertices:
                comp_graph.add_vertex(Vertex(id=vid))

            for e in edges:
                if e.u.id in comp_set and e.v.id in comp_set:
                    comp_graph.add_edge(e.u.id, e.v.id, e.weight)

            components.append(comp_graph)

        elapsed = time.perf_counter() - start_time
        processed_v = sum(c.get_vertex_count() for c in components)
        processed_e = sum(c.get_edge_count() for c in components)

        return StaticPreprocessResult(
            isolated_vertices=isolated_vertices,
            components=components,
            original_vertex_count=len(vertices),
            original_edge_count=len(edges),
            processed_vertex_count=processed_v,
            processed_edge_count=processed_e,
            component_count=len(components),
            time_taken=elapsed,
        )

    @classmethod
    def reconstruct_solution(
        cls,
        isolated_vertices: list[int],
        component_solutions: list[dict[int, int]],
        original_graph: Graph,
    ) -> dict[int, int]:
        """Combine component colorings and assign color 1 to isolated vertices."""
        full_coloring: dict[int, int] = {}

        # Isolated vertices take the smallest valid color (1)
        for vid in isolated_vertices:
            full_coloring[vid] = 1

        for comp_sol in component_solutions:
            full_coloring.update(comp_sol)

        # Ensure all vertices in original graph are covered
        for v in original_graph.get_vertices():
            if v.id not in full_coloring:
                # Fallback for any unexpected uncovered vertex
                full_coloring[v.id] = 1

        return full_coloring


class KDependentPreprocessor:
    """Target-span (K) dependent preprocessing for BCP:

    - Weight overflow check: if any edge has w > K - 1, K is provably infeasible.
    - Domain reduction: for each edge (u, v) with weight w, any color c in [K - w + 1, w]
      is impossible for both endpoints because the neighbor would have an empty domain.
    - Empty domain check: if any vertex domain is empty, K is immediately UNSAT.
    """

    @classmethod
    def preprocess_k(cls, graph: Graph, k: int) -> KPreprocessResult:
        start_time = time.perf_counter()
        vertices = graph.get_vertices()
        edges = graph.get_edges()

        if not vertices:
            return KPreprocessResult(
                is_feasible=True,
                reason="empty_graph",
                domains={},
                forbidden_windows={},
                empty_domain_vertices=[],
                reduction_ratio=0.0,
                time_taken=time.perf_counter() - start_time,
            )

        if k < 1:
            return KPreprocessResult(
                is_feasible=False,
                reason=f"span_too_small (K={k} < 1)",
                domains={v.id: set() for v in vertices},
                forbidden_windows={},
                empty_domain_vertices=[v.id for v in vertices],
                reduction_ratio=1.0,
                time_taken=time.perf_counter() - start_time,
            )

        # 1. Edge weight overflow check: |c(u) - c(v)| <= K - 1
        for e in edges:
            if e.weight > k - 1:
                return KPreprocessResult(
                    is_feasible=False,
                    reason=f"edge_weight_exceeds_span ({e.u.id}-{e.v.id} weight {e.weight} > K-1={k-1})",
                    domains={v.id: set() for v in vertices},
                    forbidden_windows={},
                    empty_domain_vertices=[],
                    reduction_ratio=1.0,
                    time_taken=time.perf_counter() - start_time,
                )

        # Max incident weight per vertex
        max_weight: dict[int, int] = {v.id: 0 for v in vertices}
        for e in edges:
            if e.weight > 0:
                max_weight[e.u.id] = max(max_weight[e.u.id], e.weight)
                max_weight[e.v.id] = max(max_weight[e.v.id], e.weight)

        forbidden_windows: dict[int, tuple[int, int]] = {}
        domains: dict[int, set[int]] = {}
        empty_domain_vertices = []

        total_original_domain = len(vertices) * k
        total_reduced_domain = 0

        for v in vertices:
            vid = v.id
            w = max_weight[vid]
            # Forbidden interval: [max(k - w + 1, 1), min(w, k)]
            lo, hi = max(k - w + 1, 1), min(w, k)
            if lo <= hi and w > 0:
                forbidden_windows[vid] = (lo, hi)
                forbidden_set = set(range(lo, hi + 1))
                v_domain = set(range(1, k + 1)) - forbidden_set
            else:
                v_domain = set(range(1, k + 1))

            domains[vid] = v_domain
            total_reduced_domain += len(v_domain)

            if not v_domain:
                empty_domain_vertices.append(vid)

        if empty_domain_vertices:
            return KPreprocessResult(
                is_feasible=False,
                reason=f"empty_domain_detected for vertices {empty_domain_vertices}",
                domains=domains,
                forbidden_windows=forbidden_windows,
                empty_domain_vertices=empty_domain_vertices,
                reduction_ratio=1.0 - (total_reduced_domain / total_original_domain),
                time_taken=time.perf_counter() - start_time,
            )

        reduction_ratio = 1.0 - (total_reduced_domain / total_original_domain) if total_original_domain > 0 else 0.0

        return KPreprocessResult(
            is_feasible=True,
            reason="feasible_under_preprocessing",
            domains=domains,
            forbidden_windows=forbidden_windows,
            empty_domain_vertices=[],
            reduction_ratio=reduction_ratio,
            time_taken=time.perf_counter() - start_time,
        )
