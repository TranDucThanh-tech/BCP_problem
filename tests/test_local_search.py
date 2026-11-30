import pytest
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.bounds.greedy import BCPGreedyColorer
from src.bounds.local_search import BCPLocalSearchColorer
from src.bcp.bcp_validator import BCPValidator


def test_local_search_empty_graph():
    g = Graph()
    res = BCPLocalSearchColorer.improve(g, {})
    assert res.span == 0
    assert res.is_valid is True


def test_local_search_single_vertex():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    res = BCPLocalSearchColorer.improve(g, {1: 1})
    assert res.span == 1
    assert res.colors == {1: 1}
    assert res.is_valid is True


def test_local_search_improves_or_maintains():
    # Construct a graph where a suboptimal greedy order gives larger span
    # 4 vertices: 1-2 (w=1), 2-3 (w=1), 3-4 (w=1), 1-4 (w=1) (C4)
    # C4 with weight 1 is bipartite, chromatic number 2.
    # Suppose initial coloring was {1: 1, 2: 2, 3: 3, 4: 4} (span 4).
    g = Graph()
    for i in range(1, 5):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 1)
    g.add_edge(2, 3, 1)
    g.add_edge(3, 4, 1)
    g.add_edge(4, 1, 1)

    bad_initial = {1: 1, 2: 2, 3: 3, 4: 4}
    assert BCPValidator.is_valid(g, bad_initial, max_span=4)

    res = BCPLocalSearchColorer.improve(g, bad_initial, max_iterations=100)
    assert res.is_valid is True
    # Local search should reduce the span from 4 down to at least 2 or 3
    assert res.span <= 4
    assert res.span >= 2
    assert BCPValidator.is_valid(g, res.colors, max_span=res.span)


def test_local_search_respects_time_limit():
    g = Graph()
    for i in range(1, 10):
        g.add_vertex(Vertex(id=i))
    for i in range(1, 9):
        g.add_edge(i, i + 1, 2)

    greedy_res = BCPGreedyColorer.color(g, strategy="degree_desc")
    res = BCPLocalSearchColorer.improve(g, greedy_res.colors, time_limit_seconds=0.01)
    assert res.is_valid is True
    assert res.time_taken <= 1.0  # Finished promptly within time limit
