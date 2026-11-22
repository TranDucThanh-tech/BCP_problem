import pytest
from src.bcp.bcp_validator import BCPValidator
from src.solvers.cnf.plain_bcp_solver import PlainBCPSolver
from src.solvers.cnf.incremental_bcp_solver import IncrementalBCPSolver
from src.solvers.cp.cpsat_bcp_solver import CpSatBCPSolver
from tests.reference_bcp import make_triangle_graph, make_path_graph


ALL_ENCODERS = ["sequential_counter", "order", "order_2", "ladder", "ladder_2"]


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
@pytest.mark.parametrize("use_sb", [True, False])
def test_plain_solver_optimality(encoder_name, use_sb):
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    # Triangle w=(1,2,3) has optimal span 4
    solver = PlainBCPSolver(g, ub=6, lb=1, encoder_name=encoder_name, use_symmetry_breaking=use_sb)
    res = solver.run()

    assert res.span == 4
    assert res.proven_optimal is True
    assert res.ends is not None
    assert BCPValidator.is_valid(g, res.ends, max_span=4) is True


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
@pytest.mark.parametrize("use_sb", [True, False])
def test_incremental_solver_optimality(encoder_name, use_sb):
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    solver = IncrementalBCPSolver(g, ub=6, lb=1, encoder_name=encoder_name, use_symmetry_breaking=use_sb)
    res = solver.run()

    assert res.span == 4
    assert res.proven_optimal is True
    assert res.ends is not None
    assert BCPValidator.is_valid(g, res.ends, max_span=4) is True


def test_cpsat_solver_optimality():
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    solver = CpSatBCPSolver(g, ub=6, lb=1)
    res = solver.run()

    assert res.span == 4
    assert res.proven_optimal is True
    assert res.ends is not None
    assert BCPValidator.is_valid(g, res.ends, max_span=4) is True


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
def test_incremental_solver_reuse_across_calls(encoder_name):
    g = make_path_graph(4, weight=2)
    solver = IncrementalBCPSolver(g, ub=8, lb=1, encoder_name=encoder_name)
    solver.prepare()
    try:
        # Path with 4 vertices and edge weight 2:
        # Feasible spans: >= 3
        # Infeasible spans: <= 2
        assert solver.solve_with_span_at_most(2) is None
        sol3 = solver.solve_with_span_at_most(3)
        assert sol3 is not None
        assert BCPValidator.is_valid(g, sol3, max_span=3) is True

        sol4 = solver.solve_with_span_at_most(4)
        assert sol4 is not None
        assert BCPValidator.is_valid(g, sol4, max_span=4) is True

        # Re-check infeasibility
        assert solver.solve_with_span_at_most(1) is None
    finally:
        solver.close()


def test_infeasible_bound_handling():
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    # Optimum is 4. If UB is 2, it is strictly infeasible.
    solver = IncrementalBCPSolver(g, ub=2, lb=1, encoder_name="ladder")
    res = solver.run()
    assert res.span is None
    assert res.proven_optimal is False
