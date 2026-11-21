import pytest
from pysat.solvers import Solver

from src.bcp.bcp_problem import BCPProblem
from src.bcp.bcp_validator import BCPValidator
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory
import src.encoders.bcp_problem
from tests.reference_bcp import (
    solve_bcp_bruteforce,
    make_triangle_graph,
    make_path_graph,
)


ALL_ENCODERS = ["sequential_counter", "order", "order_2", "ladder", "ladder_2"]


def _run_sat_check(encoder_name: str, graph: Graph, span: int, use_sb: bool = False):
    prob = BCPProblem(graph, span)
    encoder = BCPEncoderFactory.create(encoder_name, prob)
    clauses = encoder.encode(include_symmetry_breaking=use_sb)

    with Solver(name="cadical153", bootstrap_with=clauses) as solver:
        is_sat = solver.solve()
        if not is_sat:
            return False, None
        model = {l for l in solver.get_model() if l > 0}
        colors = encoder.decode_ends(model)
        return True, colors


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
def test_single_vertex_graph(encoder_name):
    g = Graph()
    g.add_vertex(Vertex(id=1))

    # K=1 should be SAT
    is_sat, colors = _run_sat_check(encoder_name, g, span=1)
    assert is_sat is True
    assert BCPValidator.is_valid(g, colors, max_span=1) is True


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
def test_single_edge_feasibility_and_infeasibility(encoder_name):
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_edge(1, 2, weight=3)

    # For edge weight 3, min span is 4.
    # Spans 1, 2, 3 must be UNSAT
    for k in (1, 2, 3):
        ref = solve_bcp_bruteforce(g, k)
        assert ref is None, f"Ref should be UNSAT for k={k}"
        is_sat, _ = _run_sat_check(encoder_name, g, span=k, use_sb=True)
        assert is_sat is False, f"{encoder_name} should be UNSAT for k={k}"

    # Span 4 must be SAT and valid
    ref = solve_bcp_bruteforce(g, 4)
    assert ref is not None
    is_sat, colors = _run_sat_check(encoder_name, g, span=4, use_sb=True)
    assert is_sat is True, f"{encoder_name} should be SAT for k=4"
    assert BCPValidator.is_valid(g, colors, max_span=4) is True


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
def test_triangle_graph_bruteforce_equivalence(encoder_name):
    g = make_triangle_graph(w1=1, w2=2, w3=3)

    # Brute-force shows K=3 is UNSAT, K=4 is SAT
    assert solve_bcp_bruteforce(g, 3) is None
    assert solve_bcp_bruteforce(g, 4) is not None

    # Test K=3: UNSAT
    is_sat_3, _ = _run_sat_check(encoder_name, g, span=3, use_sb=True)
    assert is_sat_3 is False, f"Expected UNSAT for k=3 with {encoder_name}"

    # Test K=4: SAT both with and without symmetry breaking
    for sb in (False, True):
        is_sat_4, colors_4 = _run_sat_check(encoder_name, g, span=4, use_sb=sb)
        assert is_sat_4 is True, f"Expected SAT for k=4 (sb={sb}) with {encoder_name}"
        assert BCPValidator.is_valid(g, colors_4, max_span=4) is True


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
def test_path_graph_bruteforce_equivalence(encoder_name):
    g = make_path_graph(4, weight=2)

    # Find optimal span with reference
    opt_k = 4  # 1-(w=2)-3-(w=2)-5 -> with 4 vertices alternating: 1, 3, 1, 3 gives span 3!
    # Let's check: 1->3 (|3-1|=2>=2), 3->1 (|1-3|=2>=2), 1->3 (|3-1|=2>=2). Colors: {1:1, 2:3, 3:1, 4:3}. Span = 3!
    assert solve_bcp_bruteforce(g, 2) is None
    assert solve_bcp_bruteforce(g, 3) is not None

    # Test k=2: UNSAT
    is_sat_2, _ = _run_sat_check(encoder_name, g, span=2, use_sb=True)
    assert is_sat_2 is False

    # Test k=3: SAT
    is_sat_3, colors_3 = _run_sat_check(encoder_name, g, span=3, use_sb=True)
    assert is_sat_3 is True
    assert BCPValidator.is_valid(g, colors_3, max_span=3) is True
