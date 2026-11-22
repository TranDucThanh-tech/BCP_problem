import pytest
from src.graph.vertex import Vertex
from src.graph.edge import Edge
from src.graph.graph import Graph


def test_vertex_dataclass():
    v1 = Vertex(id=1)
    v2 = Vertex(id=1)
    v3 = Vertex(id=2)
    assert v1 == v2
    assert v1 != v3
    assert v1.id == 1


def test_edge_dataclass():
    v1 = Vertex(id=1)
    v2 = Vertex(id=2)
    e = Edge(u=v1, v=v2, weight=5)
    assert e.u == v1
    assert e.v == v2
    assert e.weight == 5


def test_graph_add_vertices_and_edges():
    g = Graph()
    v1 = Vertex(id=1)
    v2 = Vertex(id=2)
    g.add_vertex(v1)
    g.add_vertex(v2)

    assert g.get_vertex_count() == 2
    assert g.get_vertex(1) == v1
    assert g.get_vertex(2) == v2

    g.add_edge(1, 2, 4)
    assert g.get_edge_count() == 1
    assert g.get_max_edge_weight() == 4
    assert len(g.get_adjacent_edges(1)) == 1
    assert len(g.get_neighbors(1)) == 1
    assert g.get_neighbors(1)[0] == v2


def test_graph_rejects_duplicate_vertex():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    with pytest.raises(ValueError, match="already exists"):
        g.add_vertex(Vertex(id=1))


def test_graph_rejects_self_loop():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    with pytest.raises(ValueError, match="Self-loops"):
        g.add_edge(1, 1, 3)


def test_graph_rejects_negative_weight():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    with pytest.raises(ValueError, match="non-negative"):
        g.add_edge(1, 2, -1)


def test_graph_rejects_nonexistent_vertex_in_edge():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    with pytest.raises(ValueError, match="does not exist"):
        g.add_edge(1, 99, 1)
