import pytest
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.bcp.bcp_validator import BCPValidator
from src.bounds.greedy import BCPGreedyColorer, run_multiple_greedy


def make_test_graph_p4():
    """Path graph 1-2-3-4 with weights [2, 3, 1]."""
    g = Graph()
    for i in range(1, 5):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 2)
    g.add_edge(2, 3, 3)
    g.add_edge(3, 4, 1)
    return g


def make_test_triangle():
    """Triangle with weights 2, 2, 2."""
    g = Graph()
    for i in range(1, 4):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 2)
    g.add_edge(2, 3, 2)
    g.add_edge(1, 3, 2)
    return g


def test_greedy_empty_graph():
    g = Graph()
    res = BCPGreedyColorer.color(g, strategy="degree_desc")
    assert res.span == 0
    assert res.colors == {}
    assert res.is_valid is True


def test_greedy_single_vertex():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    for strat in ["degree_desc", "max_incident_weight_desc", "weighted_degree_desc", "bcp_domain_size"]:
        res = BCPGreedyColorer.color(g, strategy=strat)
        assert res.span == 1
        assert res.colors == {1: 1}
        assert res.is_valid is True


def test_greedy_p4_all_strategies():
    g = make_test_graph_p4()
    strategies = ["degree_desc", "max_incident_weight_desc", "weighted_degree_desc", "bcp_domain_size"]
    for strat in strategies:
        res = BCPGreedyColorer.color(g, strategy=strat)
        assert res.is_valid is True
        assert BCPValidator.is_valid(g, res.colors, max_span=res.span)
        # Check all bandwidth constraints explicitly
        for e in g.get_edges():
            assert abs(res.colors[e.u.id] - res.colors[e.v.id]) >= e.weight


def test_greedy_triangle():
    g = make_test_triangle()
    res = BCPGreedyColorer.color(g, strategy="bcp_domain_size")
    assert res.is_valid is True
    # For a triangle with weights 2, span must be >= 5 (colors 1, 3, 5)
    assert res.span >= 5
    for e in g.get_edges():
        assert abs(res.colors[e.u.id] - res.colors[e.v.id]) >= e.weight


def test_run_multiple_greedy():
    g = make_test_graph_p4()
    strategies = ["degree_desc", "weighted_degree_desc", "bcp_domain_size"]
    results = run_multiple_greedy(g, strategies)
    assert len(results) == 3
    for r in results:
        assert r.is_valid is True
        assert r.span >= 1


def test_greedy_unknown_strategy_raises():
    g = make_test_graph_p4()
    with pytest.raises(ValueError, match="Unknown greedy strategy"):
        BCPGreedyColorer.color(g, strategy="nonexistent_strategy")
