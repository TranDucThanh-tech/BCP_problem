import pytest
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.bcp.bcp_validator import BCPValidator
from src.preprocessing.preprocessor import (
    StaticPreprocessor,
    KDependentPreprocessor,
)


def test_static_empty_graph():
    g = Graph()
    res = StaticPreprocessor.preprocess(g)
    assert res.original_vertex_count == 0
    assert res.component_count == 0
    assert res.isolated_vertices == []


def test_static_isolated_vertices():
    # Graph with 3 isolated vertices and one edge (4, 5)
    g = Graph()
    for i in range(1, 6):
        g.add_vertex(Vertex(id=i))
    g.add_edge(4, 5, weight=2)

    res = StaticPreprocessor.preprocess(g)
    assert set(res.isolated_vertices) == {1, 2, 3}
    assert res.component_count == 1
    assert res.components[0].get_vertex_count() == 2

    # Test reconstruction
    comp_sols = [{4: 1, 5: 3}]
    full_sol = StaticPreprocessor.reconstruct_solution(res.isolated_vertices, comp_sols, g)
    assert full_sol[1] == 1
    assert full_sol[2] == 1
    assert full_sol[3] == 1
    assert full_sol[4] == 1
    assert full_sol[5] == 3
    assert BCPValidator.is_valid(g, full_sol, max_span=3)


def test_static_multiple_components():
    # Component 1: 1-2 (w=2); Component 2: 3-4 (w=3)
    g = Graph()
    for i in range(1, 5):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, weight=2)
    g.add_edge(3, 4, weight=3)

    res = StaticPreprocessor.preprocess(g)
    assert len(res.isolated_vertices) == 0
    assert res.component_count == 2
    assert {c.get_vertex_count() for c in res.components} == {2}


def test_k_dependent_edge_weight_overflow():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_edge(1, 2, weight=5)

    # Edge weight 5 requires |c(1) - c(2)| >= 5 -> span must be at least 6
    # For K = 5, K - 1 = 4 < 5 -> immediately infeasible
    res = KDependentPreprocessor.preprocess_k(g, k=5)
    assert res.is_feasible is False
    assert "edge_weight_exceeds_span" in res.reason

    # For K = 6, edge weight 5 is possible (|6 - 1| = 5 >= 5)
    res6 = KDependentPreprocessor.preprocess_k(g, k=6)
    assert res6.is_feasible is True


def test_k_dependent_domain_reduction():
    # For K = 5, edge weight 3:
    # Forbidden window for vertices 1 and 2 is [5 - 3 + 1, 3] = [3, 3] = {3}.
    # Domains should be {1, 2, 4, 5}.
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_edge(1, 2, weight=3)

    res = KDependentPreprocessor.preprocess_k(g, k=5)
    assert res.is_feasible is True
    assert 3 not in res.domains[1]
    assert 3 not in res.domains[2]
    assert res.domains[1] == {1, 2, 4, 5}
    assert res.domains[2] == {1, 2, 4, 5}
    assert res.reduction_ratio > 0.0


def test_k_dependent_empty_domain():
    # If K is too small (e.g. K = 0)
    g = Graph()
    g.add_vertex(Vertex(id=1))
    res = KDependentPreprocessor.preprocess_k(g, k=0)
    assert res.is_feasible is False
