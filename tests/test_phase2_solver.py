import pytest
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.bcp.bcp_validator import BCPValidator
from src.solvers.cnf.phase2_bcp_solver import Phase2BCPSolver
from src.config.config import load_config


def test_phase2_solver_empty_graph():
    g = Graph()
    solver = Phase2BCPSolver(g, ub=10, lb=1)
    res = solver.run()
    assert res.span == 0
    assert res.ends == {}
    assert res.proven_optimal is True


def test_phase2_solver_isolated_vertices():
    g = Graph()
    for i in range(1, 4):
        g.add_vertex(Vertex(id=i))
    solver = Phase2BCPSolver(g, ub=5, lb=1)
    res = solver.run()
    assert res.span == 1
    assert set(res.ends.values()) == {1}
    assert res.proven_optimal is True
    assert BCPValidator.is_valid(g, res.ends, max_span=1)


def test_phase2_solver_triangle_w2():
    # Triangle with weights 2: optimal span is 5 (colors 1, 3, 5)
    g = Graph()
    for i in range(1, 4):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 2)
    g.add_edge(2, 3, 2)
    g.add_edge(1, 3, 2)

    solver = Phase2BCPSolver(g, ub=8, lb=1)
    res = solver.run()
    assert res.span == 5
    assert res.proven_optimal is True
    assert BCPValidator.is_valid(g, res.ends, max_span=5)


def test_phase2_solver_with_different_search_strategies():
    g = Graph()
    for i in range(1, 4):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 2)
    g.add_edge(2, 3, 2)
    g.add_edge(1, 3, 2)

    for strat in ["binary", "bottom_up", "galloping"]:
        cfg = load_config(overrides={"search": {"strategy": strat}})
        solver = Phase2BCPSolver(g, ub=8, lb=1, config=cfg)
        res = solver.run()
        assert res.span == 5
        assert res.proven_optimal is True
        assert BCPValidator.is_valid(g, res.ends, max_span=5)


def test_phase2_solver_disconnected_components():
    # Component 1: 1-2 (w=2) -> span 3
    # Component 2: 3-4 (w=3) -> span 4
    # Max span across components should be 4
    g = Graph()
    for i in range(1, 5):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 2)
    g.add_edge(3, 4, 3)

    solver = Phase2BCPSolver(g, ub=10, lb=1)
    res = solver.run()
    assert res.span == 4
    assert res.proven_optimal is True
    assert BCPValidator.is_valid(g, res.ends, max_span=4)
