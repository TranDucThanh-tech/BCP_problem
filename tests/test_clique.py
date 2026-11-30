import pytest
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.bounds.clique import CliqueFinder, compute_combined_lower_bound


def test_clique_empty_graph():
    g = Graph()
    res = CliqueFinder.find_clique(g)
    assert res.size == 0
    assert res.lower_bound == 0
    assert res.is_valid is True


def test_clique_single_vertex():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    res = CliqueFinder.find_clique(g)
    assert res.size == 1
    assert res.lower_bound == 1
    assert res.is_valid is True


def test_clique_k5_complete_graph():
    g = Graph()
    for i in range(1, 6):
        g.add_vertex(Vertex(id=i))
    for i in range(1, 6):
        for j in range(i + 1, 6):
            g.add_edge(i, j, weight=1)

    res = CliqueFinder.find_clique(g)
    assert res.size == 5
    assert res.is_valid is True
    assert set(res.clique) == {1, 2, 3, 4, 5}

    combined_lb, stats = compute_combined_lower_bound(g)
    # Edge weight 1 -> edge_lb = 2; clique_lb = 5 -> combined_lb = 5
    assert combined_lb == 5
    assert stats["clique_lb"] == 5
    assert stats["edge_lb"] == 2


def test_clique_path_graph():
    g = Graph()
    for i in range(1, 6):
        g.add_vertex(Vertex(id=i))
    for i in range(1, 5):
        g.add_edge(i, i + 1, weight=3)

    res = CliqueFinder.find_clique(g)
    assert res.size == 2
    assert res.is_valid is True

    combined_lb, stats = compute_combined_lower_bound(g)
    # Edge weight 3 -> edge_lb = 4; clique_lb = 2 -> combined_lb = 4
    assert combined_lb == 4


def test_validate_clique_detects_non_clique():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_vertex(Vertex(id=3))
    g.add_edge(1, 2, 1)
    # Edge 1-3 and 2-3 are missing
    assert CliqueFinder.validate_clique(g, [1, 2, 3]) is False
    assert CliqueFinder.validate_clique(g, [1, 2]) is True
