from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder import BCPEncoder
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory
from src.encoders.cardinality.order_encoder import OrderEncoder


@BCPEncoderFactory.register("ladder_2")
class BCPLadder2Encoder(BCPEncoder):
    """Giống 'ladder', chỉ khác: đỉnh dùng OrderEncoder.encode_exactly_one trên X_{v,c}.

    X_{v,c} = [nhãn = c], c = 1..span.
    G_{v,c} = [nhãn >= c], do OrderEncoder sinh ra (G_span = X_span).
    """

    def __init__(self, bcp_problem: BCPProblem):
        super().__init__(bcp_problem)
        self.graph = bcp_problem.get_graph()
        self.span = bcp_problem.get_span()
        self._edges_cache: list[tuple[int, int, int]] | None = None

        self.order = OrderEncoder(self.vm)  # chỉnh theo constructor thật
        self._keys = {
            v.id: [("X", v.id, c) for c in range(1, self.span + 1)]
            for v in self.graph.get_vertices()
        }
        self._tag = {vid: tuple(keys) for vid, keys in self._keys.items()}

    # ---------------------------------------------------------------- vertices
    def encode_vertex_constraint(self) -> list[list[int]]:
        clauses: list[list[int]] = []
        vertices = list(self.graph.get_vertices())

        for vertex in vertices:
            clauses.extend(self.order.encode_exactly_one(self._keys[vertex.id]))

        for k in range(1, self.span):
            for vertex in vertices:
                clauses.append([-self.span_lit(k), self.le(vertex.id, k)])
        return clauses

    # ---------------------------------------------------------------- edges
    def _unique_edges(self) -> list[tuple[int, int, int]]:
        if self._edges_cache is not None:
            return self._edges_cache
        best: dict[tuple[int, int], int] = {}
        for edge in self.graph.get_edges():
            if edge.weight <= 0 or edge.u.id == edge.v.id:
                continue
            key = (min(edge.u.id, edge.v.id), max(edge.u.id, edge.v.id))
            best[key] = max(best.get(key, 0), edge.weight)
        self._edges_cache = [(a, b, w) for (a, b), w in best.items()]
        return self._edges_cache

    def encode_distance_constraint(self) -> list[list[int]]:
        clauses: list[list[int]] = []
        for u, v, w in self._unique_edges():
            for start in range(1, max(self.span - w + 1, 1) + 1):
                end = start + w - 1
                c1 = self.window_clause(u, start, end)
                c2 = self.window_clause(v, start, end)
                if c1 is not None and c2 is not None:
                    clauses.append(c1 + c2)
        return clauses

    def _order_clauses(self, u: int, v: int, w: int) -> list[list[int]]:
        clauses: list[list[int]] = []
        if 1 + w <= self.span:
            clauses.append([self.ge(v, 1 + w)])
        else:
            clauses.append([])
        for c in range(2, self.span + 1):
            if c + w <= self.span:
                clauses.append([-self.ge(u, c), self.ge(v, c + w)])
            else:
                clauses.append([-self.ge(u, c)])
        return clauses

    # ---------------------------------------------------------------- symmetry
    def encode_symmetry_breaking(self) -> list[list[int]]:
        if self.span < 2:
            return []

        clauses: list[list[int]] = [[self.x(v.id, 1) for v in self.graph.get_vertices()]]

        edges = self._unique_edges()
        if edges:
            degree: dict[int, int] = {}
            for a, b, _ in edges:
                degree[a] = degree.get(a, 0) + 1
                degree[b] = degree.get(b, 0) + 1
            u, v, w = max(edges, key=lambda e: (e[2], degree[e[0]] + degree[e[1]], -e[0], -e[1]))
            clauses.extend(self._order_clauses(u, v, w))
        return clauses

    # ---------------------------------------------------------------- window
    def window_clause(self, vertex_id: int, start_label: int, end_label: int) -> list[int] | None:
        start, end = max(start_label, 1), min(end_label, self.span)
        if start > end:
            return None
        if start == end:
            return [-self.x(vertex_id, start)]

        clause = []
        if start > 1:
            clause.append(-self.ge(vertex_id, start))
        if end < self.span:
            clause.append(self.ge(vertex_id, end + 1))
        return clause

    # ---------------------------------------------------------------- incremental
    def span_assumptions(self, k: int) -> list[int] | None:
        if k >= self.span:
            return []
        if k < 1:
            return None
        return [self.span_lit(k)]

    def decode_ends(self, model: set[int]) -> dict[int, int]:
        return {
            v.id: next(c for c in range(1, self.span + 1) if self.x(v.id, c) in model)
            for v in self.graph.get_vertices()
        }

    # ---------------------------------------------------------------- helpers
    def x(self, vertex_id: int, label: int) -> int:
        if not 1 <= label <= self.span:
            raise ValueError(f"X_(v={vertex_id},{label}) không hợp lệ (1..{self.span})")
        return self.get_var(("X", vertex_id, label))

    def ge(self, vertex_id: int, label: int) -> int:
        if not 2 <= label <= self.span:
            raise ValueError(f"G_(v={vertex_id},{label}) không hợp lệ (2..{self.span})")
        if label == self.span:
            return self.x(vertex_id, self.span)
        return self.get_var(("G", self._tag[vertex_id], label))

    def le(self, vertex_id: int, label: int) -> int:
        return -self.ge(vertex_id, label + 1)

    def span_lit(self, k: int) -> int:
        if not 1 <= k <= self.span - 1:
            raise ValueError(f"L_{k} không hợp lệ (1..{self.span - 1})")
        return self.get_var(("L", k))