import pytest
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.reduction.domain import DomainManager
from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_sequential_counter_encoder import BCPSequentialCounterEncoder
from src.encoders.bcp_problem.bcp_order_2_encoder import BCPOrder2Encoder
from src.encoders.bcp_problem.bcp_order_encoder import BCPOrderEncoder


def test_domain_manager_k5_w3():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_edge(1, 2, weight=3)

    dm = DomainManager(g, k=5)
    assert dm.is_feasible is True
    assert dm.is_in_domain(1, 3) is False
    assert dm.is_in_domain(1, 1) is True
    assert dm.is_in_domain(1, 2) is True
    assert dm.is_in_domain(1, 4) is True
    assert dm.is_in_domain(1, 5) is True
    assert dm.total_domain_size() == 8  # 4 + 4 out of 10
    assert dm.reduction_ratio == pytest.approx(0.2)


def test_domain_manager_unit_clauses_sequential_counter():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_edge(1, 2, weight=3)

    dm = DomainManager(g, k=5)
    encoder = BCPSequentialCounterEncoder(BCPProblem(g, 5))
    assert encoder.supports_domain_reduction is True

    unit_clauses = dm.get_unit_reduction_clauses(encoder)
    # Both vertex 1 and vertex 2 have color 3 forbidden
    assert len(unit_clauses) == 2
    # Each clause is a unit clause [-var]
    assert all(len(c) == 1 and c[0] < 0 for c in unit_clauses)


def test_domain_manager_unsupported_encoder():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    dm = DomainManager(g, k=5)
    order_enc = BCPOrderEncoder(BCPProblem(g, 5))
    assert order_enc.supports_domain_reduction is False
    # Should safely return empty unit clauses without error
    clauses = dm.get_unit_reduction_clauses(order_enc)
    assert clauses == []
