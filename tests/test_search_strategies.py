import pytest
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.bcp.bcp_validator import BCPValidator
from src.search.feasibility import FeasibilityChecker
from src.search.bottom_up import BottomUpSearchStrategy
from src.search.galloping import GallopingSearchStrategy


def make_p4():
    g = Graph()
    for i in range(1, 5):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 2)
    g.add_edge(2, 3, 3)
    g.add_edge(3, 4, 1)
    return g


def test_bottom_up_p4():
    g = make_p4()
    checker = FeasibilityChecker(g, encoder_name="sequential_counter")
    strategy = BottomUpSearchStrategy()

    # LB=4 (edge 2-3 has w=3 -> min span 4)
    result = strategy.search(checker=checker, lb=4, ub=10)
    assert result.proven_optimal is True
    assert result.best_span is not None
    assert result.best_colors is not None
    assert BCPValidator.is_valid(g, result.best_colors, max_span=result.best_span)
    # First SAT found should be optimal
    assert result.check_history[-1][1] == "SAT"


def test_galloping_search_p4():
    g = make_p4()
    checker = FeasibilityChecker(g, encoder_name="sequential_counter")
    strategy = GallopingSearchStrategy()

    result = strategy.search(checker=checker, lb=1, ub=10)
    assert result.proven_optimal is True
    assert result.best_span is not None
    assert result.best_colors is not None
    assert BCPValidator.is_valid(g, result.best_colors, max_span=result.best_span)


def test_all_strategies_agree_on_optimal():
    g = make_p4()
    checker = FeasibilityChecker(g, encoder_name="sequential_counter")

    r_bu = BottomUpSearchStrategy().search(checker, lb=1, ub=10)
    r_gal = GallopingSearchStrategy().search(checker, lb=1, ub=10)

    assert r_bu.best_span == r_gal.best_span
    assert r_bu.proven_optimal is True
    assert r_gal.proven_optimal is True
