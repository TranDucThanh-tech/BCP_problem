from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.bcp.bcp_validator import BCPValidator


def test_validator_on_valid_coloring():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_edge(1, 2, 3)

    colors = {1: 1, 2: 4}
    res = BCPValidator.validate(g, colors)
    assert res.is_valid is True
    assert res.span == 4
    assert len(res.errors) == 0
    assert bool(res) is True
    assert BCPValidator.is_valid(g, colors) is True


def test_validator_detects_bandwidth_violation():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_edge(1, 2, 4)

    # |3 - 1| = 2 < 4 -> Violated
    colors = {1: 1, 2: 3}
    res = BCPValidator.validate(g, colors)
    assert res.is_valid is False
    assert any("vi phạm ràng buộc bandwidth" in err for err in res.errors)
    assert BCPValidator.is_valid(g, colors) is False


def test_validator_detects_missing_vertex():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))

    colors = {1: 1}  # Missing vertex 2
    res = BCPValidator.validate(g, colors)
    assert res.is_valid is False
    assert any("Thiếu màu" in err for err in res.errors)


def test_validator_detects_invalid_color_domain():
    g = Graph()
    g.add_vertex(Vertex(id=1))

    # Color 0 is invalid (colors must be >= 1)
    colors = {1: 0}
    res = BCPValidator.validate(g, colors)
    assert res.is_valid is False
    assert any("không hợp lệ" in err for err in res.errors)


def test_validator_respects_max_span():
    g = Graph()
    g.add_vertex(Vertex(id=1))

    colors = {1: 5}
    res = BCPValidator.validate(g, colors, max_span=4)
    assert res.is_valid is False
    assert any("vượt quá giới hạn max_span" in err for err in res.errors)


def test_validator_detects_expected_span_mismatch():
    g = Graph()
    g.add_vertex(Vertex(id=1))

    colors = {1: 5}
    res = BCPValidator.validate(g, colors, expected_span=3)
    assert res.is_valid is False
    assert any("không khớp với expected_span" in err for err in res.errors)
