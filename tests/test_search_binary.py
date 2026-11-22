import pytest
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.bcp.bcp_validator import BCPValidator
from src.search.feasibility import FeasibilityChecker
from src.search.binary_search import BinarySearchStrategy


def make_triangle_w2():
    g = Graph()
    for i in range(1, 4):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 2)
    g.add_edge(2, 3, 2)
    g.add_edge(1, 3, 2)
    return g


def test_feasibility_checker_triangle():
    g = make_triangle_w2()
    checker = FeasibilityChecker(g, encoder_name="sequential_counter")

    # Triangle with weights 2: colors {1, 3, 5} -> span 5 is feasible
    res5 = checker.check(5)
    assert res5.is_sat is True
    assert res5.colors is not None
    assert BCPValidator.is_valid(g, res5.colors, max_span=5)

    # Span 4 is infeasible (requires 3 distinct colors with pairwise diff >= 2 -> {1, 3, 5} min span 5)
    res4 = checker.check(4)
    assert res4.is_unsat is True


def test_binary_search_triangle():
    g = make_triangle_w2()
    checker = FeasibilityChecker(g, encoder_name="sequential_counter")
    strategy = BinarySearchStrategy()

    # Search with LB=1, UB=8
    result = strategy.search(checker=checker, lb=1, ub=8)
    assert result.best_span == 5
    assert result.proven_optimal is True
    assert result.best_colors is not None
    assert BCPValidator.is_valid(g, result.best_colors, max_span=5)
    assert result.iterations > 0
    assert len(result.check_history) > 0


def test_binary_search_with_initial_solution():
    g = make_triangle_w2()
    checker = FeasibilityChecker(g, encoder_name="sequential_counter")
    strategy = BinarySearchStrategy()

    # Suboptimal initial solution with span 6
    initial_sol = {1: 1, 2: 3, 3: 5}
    result = strategy.search(checker=checker, lb=1, ub=5, initial_solution=initial_sol)
    assert result.best_span == 5
    assert result.proven_optimal is True
