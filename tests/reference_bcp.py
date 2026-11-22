from __future__ import annotations

import itertools
from src.graph.graph import Graph
from src.graph.vertex import Vertex


def solve_bcp_bruteforce(graph: Graph, span: int) -> dict[int, int] | None:
    """Brute-force reference solver for BCP feasibility.

    Tries all possible color assignments c: V -> {1, ..., span}.
    Returns a valid assignment dict {vertex_id: color} if feasible, else None.
    """
    vertices = graph.get_vertices()
    if not vertices:
        return {}

    v_ids = [v.id for v in vertices]
    edges = [(e.u.id, e.v.id, e.weight) for e in graph.get_edges()]

    for assignment in itertools.product(range(1, span + 1), repeat=len(v_ids)):
        color_map = dict(zip(v_ids, assignment))

        valid = True
        for u, v, w in edges:
            if abs(color_map[u] - color_map[v]) < w:
                valid = False
                break

        if valid:
            return color_map

    return None


def find_optimal_span_bruteforce(graph: Graph, max_search_span: int = 20) -> int | None:
    """Find exact minimum span K by brute-force linear search from K=1 upwards."""
    vertices = graph.get_vertices()
    if not vertices:
        return 0

    for k in range(1, max_search_span + 1):
        sol = solve_bcp_bruteforce(graph, k)
        if sol is not None:
            return k
    return None


def make_triangle_graph(w1: int = 1, w2: int = 2, w3: int = 3) -> Graph:
    """Create a triangle graph with 3 vertices and custom edge weights."""
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_vertex(Vertex(id=3))
    g.add_edge(1, 2, w1)
    g.add_edge(2, 3, w2)
    g.add_edge(1, 3, w3)
    return g


def make_path_graph(n: int, weight: int = 2) -> Graph:
    """Create a path graph with n vertices: 1-2-3-...-n."""
    g = Graph()
    for i in range(1, n + 1):
        g.add_vertex(Vertex(id=i))
    for i in range(1, n):
        g.add_edge(i, i + 1, weight)
    return g
