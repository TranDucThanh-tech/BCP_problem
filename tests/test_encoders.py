import pytest
from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory
import src.encoders.bcp_problem
from tests.reference_bcp import make_triangle_graph, make_path_graph


ALL_ENCODERS = ["sequential_counter", "order", "order_2", "ladder", "ladder_2"]


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
def test_encoder_api_consistency(encoder_name):
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    prob = BCPProblem(g, span=7)
    encoder = BCPEncoderFactory.create(encoder_name, prob)

    # API methods must exist and return ints
    assert hasattr(encoder, "number_of_variables")
    assert hasattr(encoder, "num_variables")
    assert hasattr(encoder, "number_of_clauses")
    assert hasattr(encoder, "num_clauses")

    vc = encoder.encode_vertex_constraint()
    dc = encoder.encode_distance_constraint()
    sb = encoder.encode_symmetry_breaking()

    assert isinstance(vc, list)
    assert isinstance(dc, list)
    assert isinstance(sb, list)

    assert encoder.number_of_variables() > 0
    assert encoder.num_variables() == encoder.number_of_variables()

    assert encoder.number_of_clauses() > 0
    assert encoder.num_clauses() == encoder.number_of_clauses()

    stats = encoder.get_statistics()
    assert "variables" in stats
    assert "clauses" in stats
    assert stats["variables"] == encoder.num_variables()


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
def test_temporal_independence_of_constraints(encoder_name):
    """Calling distance constraints before vertex constraints must not raise KeyError."""
    g = make_path_graph(3, weight=2)
    prob = BCPProblem(g, span=6)
    encoder = BCPEncoderFactory.create(encoder_name, prob)

    # Calling distance first must succeed
    dc = encoder.encode_distance_constraint()
    assert isinstance(dc, list)

    # Calling vertex second must also succeed
    vc = encoder.encode_vertex_constraint()
    assert isinstance(vc, list)


@pytest.mark.parametrize("encoder_name", ALL_ENCODERS)
def test_symmetry_breaking_toggle(encoder_name):
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    prob = BCPProblem(g, span=7)
    encoder = BCPEncoderFactory.create(encoder_name, prob)

    with_sb = encoder.encode(include_symmetry_breaking=True)
    without_sb = encoder.encode(include_symmetry_breaking=False)

    sb_clauses = encoder.encode_symmetry_breaking()
    assert len(with_sb) == len(without_sb) + len(sb_clauses)
