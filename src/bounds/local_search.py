from __future__ import annotations

import time
from dataclasses import dataclass
from src.graph.graph import Graph
from src.bcp.bcp_validator import BCPValidator


@dataclass(frozen=True)
class LocalSearchResult:
    colors: dict[int, int]
    span: int
    initial_span: int
    iterations: int
    time_taken: float
    is_valid: bool


class BCPLocalSearchColorer:
    """Local Search optimizer for the Bandwidth Coloring Problem.

    Targeting bottleneck vertices at the maximum span K, attempting 1-opt and
    2-opt recoloring moves to reduce K while maintaining strict feasibility.
    """

    @staticmethod
    def _is_color_feasible(
        v_id: int,
        c_cand: int,
        adj: dict[int, list[tuple[int, int]]],
        current_colors: dict[int, int],
        ignore_neighbor: int | None = None,
    ) -> bool:
        """Check if assigning c_cand to v_id satisfies all bandwidth constraints."""
        for u_id, w in adj[v_id]:
            if u_id == ignore_neighbor or u_id not in current_colors:
                continue
            if abs(c_cand - current_colors[u_id]) < w:
                return False
        return True

    @classmethod
    def improve(
        cls,
        graph: Graph,
        initial_colors: dict[int, int],
        max_iterations: int = 1000,
        time_limit_seconds: float = 5.0,
    ) -> LocalSearchResult:
        """Run local search starting from an initial feasible coloring.

        Returns an improved or equal feasible coloring.
        """
        start_time = time.perf_counter()
        vertices = graph.get_vertices()

        if not vertices or not initial_colors:
            return LocalSearchResult(
                colors=dict(initial_colors),
                span=0,
                initial_span=0,
                iterations=0,
                time_taken=time.perf_counter() - start_time,
                is_valid=True,
            )

        # Adjacency list: v -> [(neighbor, weight)]
        adj: dict[int, list[tuple[int, int]]] = {v.id: [] for v in vertices}
        for e in graph.get_edges():
            adj[e.u.id].append((e.v.id, e.weight))
            adj[e.v.id].append((e.u.id, e.weight))

        # Copy initial coloring
        colors = dict(initial_colors)
        current_span = max(colors.values())
        initial_span = current_span

        if current_span <= 1:
            return LocalSearchResult(
                colors=colors,
                span=current_span,
                initial_span=initial_span,
                iterations=0,
                time_taken=time.perf_counter() - start_time,
                is_valid=True,
            )

        iteration = 0

        while iteration < max_iterations:
            if (time.perf_counter() - start_time) >= time_limit_seconds:
                break

            current_span = max(colors.values())
            if current_span <= 1:
                break

            # Vertices currently assigned the maximum color
            bottlenecks = [v for v, c in colors.items() if c == current_span]
            if not bottlenecks:
                current_span = max(colors.values())
                continue

            improved_any = False

            for v in bottlenecks:
                iteration += 1
                if (time.perf_counter() - start_time) >= time_limit_seconds:
                    break

                # 1-opt attempt: find any feasible color c_cand < current_span
                moved = False
                for c_cand in range(1, current_span):
                    if cls._is_color_feasible(v, c_cand, adj, colors):
                        colors[v] = c_cand
                        moved = True
                        improved_any = True
                        break

                if moved:
                    continue

                # 2-opt attempt: try to move a single conflicting neighbor
                for c_cand in range(1, current_span):
                    # Find conflicting neighbors for candidate color c_cand
                    conflicts = [
                        (u, w) for u, w in adj[v] if abs(c_cand - colors[u]) < w
                    ]
                    if len(conflicts) == 1:
                        u, w_vu = conflicts[0]
                        # Try to find a new feasible color for u < current_span
                        # such that |c_u_new - c_cand| >= w_vu and c_u_new != colors[u]
                        orig_u_color = colors[u]
                        for c_u_new in range(1, current_span):
                            if c_u_new == orig_u_color:
                                continue
                            if abs(c_u_new - c_cand) < w_vu:
                                continue
                            if cls._is_color_feasible(u, c_u_new, adj, colors, ignore_neighbor=v):
                                # Valid 2-opt move!
                                colors[u] = c_u_new
                                colors[v] = c_cand
                                moved = True
                                improved_any = True
                                break
                        if moved:
                            break

            # If an entire round across all bottlenecks produced no moves, we reached a local optimum
            if not improved_any:
                break

        final_span = max(colors.values()) if colors else 0
        elapsed = time.perf_counter() - start_time
        is_valid = BCPValidator.is_valid(graph, colors, max_span=final_span)

        return LocalSearchResult(
            colors=colors,
            span=final_span,
            initial_span=initial_span,
            iterations=iteration,
            time_taken=elapsed,
            is_valid=is_valid,
        )
