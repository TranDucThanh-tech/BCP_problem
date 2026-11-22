import pytest
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.bounds.initial_solution import InitialSolutionManager
from src.bcp.bcp_validator import BCPValidator


def test_initial_solution_empty_graph():
    g = Graph()
    res = InitialSolutionManager.compute(g)
    assert res.best_span == 0
    assert res.best_colors == {}
    assert res.is_valid is True


def test_initial_solution_single_vertex():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    res = InitialSolutionManager.compute(g)
    assert res.best_span == 1
    assert res.best_colors == {1: 1}
    assert res.is_valid is True


def test_initial_solution_p4():
    g = Graph()
    for i in range(1, 5):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 2)
    g.add_edge(2, 3, 3)
    g.add_edge(3, 4, 1)

    res = InitialSolutionManager.compute(
        g,
        strategies=["degree_desc", "max_incident_weight_desc", "weighted_degree_desc", "bcp_domain_size"],
        use_local_search=True,
    )
    assert res.is_valid is True
    assert res.best_span >= 1
    assert len(res.greedy_results) == 4
    assert BCPValidator.is_valid(g, res.best_colors, max_span=res.best_span)


def test_initial_solution_without_local_search():
    g = Graph()
    for i in range(1, 5):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 1)
    g.add_edge(2, 3, 1)
    g.add_edge(3, 4, 1)

    res = InitialSolutionManager.compute(g, use_local_search=False)
    assert res.is_valid is True
    assert res.local_search_result is None
