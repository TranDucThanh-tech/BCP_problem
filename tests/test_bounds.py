from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.experiments.benchmark import lower_bound, greedy_ub
from src.bcp.bcp_validator import BCPValidator


def test_lower_bound():
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_edge(1, 2, 5)

    # Edge weight 5 requires span >= 5 + 1 = 6
    assert lower_bound(g) == 6


def test_greedy_ub_produces_valid_coloring():
    g = Graph()
    for i in range(1, 5):
        g.add_vertex(Vertex(id=i))
    g.add_edge(1, 2, 2)
    g.add_edge(2, 3, 3)
    g.add_edge(3, 4, 1)
    g.add_edge(1, 4, 4)

    ub = greedy_ub(g)
    lb = lower_bound(g)
    assert ub >= lb

    # Greedy coloring must always be a valid coloring
    adj = {v.id: [] for v in g.get_vertices()}
    for e in g.get_edges():
        adj[e.u.id].append((e.v.id, e.weight))
        adj[e.v.id].append((e.u.id, e.weight))

    color = {}
    for v in sorted(g.get_vertices(), key=lambda x: -len(adj[x.id])):
        c = 1
        while not all(abs(c - color[u]) >= w for u, w in adj[v.id] if u in color):
            c += 1
        color[v.id] = c

    assert BCPValidator.is_valid(g, color) is True
    assert max(color.values()) == ub
