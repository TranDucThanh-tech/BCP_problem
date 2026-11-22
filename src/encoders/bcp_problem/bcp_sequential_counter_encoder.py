from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder import BCPEncoder
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory
from src.encoders.cardinality.sequential_counter_encoder import SequentialCounterEncoder


@BCPEncoderFactory.register("sequential_counter")
class BCPSequentialCounterEncoder(BCPEncoder):
    """Exactly-one (sequential counter) trên X_{v,c} + prefix R_{v,i} = [nhãn của v <= i].

    Ràng buộc cạnh |f(u)-f(v)| >= w, với mỗi nhãn l của u:
        X_{u,l} -> (¬R_{v,l+w-1} ∨ R_{v,l-w})
    Ràng buộc đối xứng nên chỉ cần viết một chiều (u -> v).
    """

    def __init__(self, bcp_problem: BCPProblem):
        super().__init__(bcp_problem)
        self.span = bcp_problem.get_span()
        # prefix[v.id][i] = R_{v,i+1} = [nhãn của v <= i+1], i = 0..span-2
        self.prefix: dict[int, list[int]] = {}
        self.cardinality_encoder = SequentialCounterEncoder(self.vm)

    @property
    def supports_domain_reduction(self) -> bool:
        return True


    def _ensure_prefix(self) -> None:
        """Đảm bảo self.prefix đã được khởi tạo mà không phụ thuộc vào thứ tự gọi."""
        if not self.prefix:
            for vertex in self.bcp_problem.get_graph().get_vertices():
                if vertex.id not in self.prefix:
                    keys = [("X", vertex.id, c) for c in range(1, self.span + 1)]
                    _, self.prefix[vertex.id] = \
                        self.cardinality_encoder.encode_exactly_one_with_prefix(keys)

    # ------------------------------------------------------------------ vertices
    def encode_vertex_constraint(self) -> list[list[int]]:
        clauses: list[list[int]] = []
        for vertex in self.bcp_problem.get_graph().get_vertices():
            keys = [("X", vertex.id, c) for c in range(1, self.span + 1)]
            vertex_clauses, self.prefix[vertex.id] = \
                self.cardinality_encoder.encode_exactly_one_with_prefix(keys)
            clauses.extend(vertex_clauses)
        return clauses

    # ------------------------------------------------------------------ edges
    def _unique_edges(self) -> list[tuple[int, int, int]]:
        """Gộp cạnh trùng / cạnh hai chiều (u,v) và (v,u), giữ trọng số lớn nhất.

        Bỏ cạnh w <= 0 (luôn thỏa; và với w = 0 công thức cũ còn gọi le(v, span) gây lỗi).
        """
        best: dict[tuple[int, int], int] = {}
        for edge in self.bcp_problem.get_graph().get_edges():
            if edge.weight <= 0:
                continue
            key = (min(edge.u.id, edge.v.id), max(edge.u.id, edge.v.id))
            best[key] = max(best.get(key, 0), edge.weight)
        return [(a, b, w) for (a, b), w in best.items()]

    def encode_distance_constraint(self) -> list[list[int]]:
        self._ensure_prefix()
        span = self.span
        clauses: list[list[int]] = []
        edges = self._unique_edges()

        # trọng số lớn nhất kề với mỗi đỉnh
        max_weight: dict[int, int] = {}
        for a, b, w in edges:
            max_weight[a] = max(max_weight.get(a, 0), w)
            max_weight[b] = max(max_weight.get(b, 0), w)

        # Thu hẹp miền: nhãn l của đỉnh có cạnh trọng số w chỉ hợp lệ nếu
        # l <= span-w hoặc l >= w+1, tức cấm [span-w+1, w]. Mỗi đỉnh một lần (dùng wmax)
        # thay vì lặp lại unit clause cho từng cạnh.
        forbidden: dict[int, tuple[int, int]] = {}
        for vid, w in max_weight.items():
            lo, hi = max(span - w + 1, 1), min(w, span)
            if lo <= hi:
                forbidden[vid] = (lo, hi)
                for label in range(lo, hi + 1):
                    clauses.append([-self.get_var(("X", vid, label))])

        for a, b, w in edges:
            # Viết theo đầu mút có miền hợp lệ nhỏ hơn (wmax lớn hơn) -> ít mệnh đề hơn.
            u, v = (a, b) if max_weight[a] >= max_weight[b] else (b, a)
            f_lo, f_hi = forbidden.get(u, (1, 0))          # (1, 0) = rỗng

            for label in range(1, span + 1):
                if f_lo <= label <= f_hi:
                    continue                                # X_{u,label} đã bị unit clause cấm
                clause = [-self.get_var(("X", u, label))]
                upper = label + w - 1
                lower = label - w
                if upper < span:                            # R_{v,k}, k >= span luôn đúng -> bỏ ¬R
                    clause.append(-self._le(v, upper))
                if lower >= 1:                              # R_{v,k}, k <= 0 luôn sai -> bỏ R
                    clause.append(self._le(v, lower))
                clauses.append(clause)
        return clauses

    # ------------------------------------------------------------------ symmetry
    def encode_symmetry_breaking(self) -> list[list[int]]:
        """Phá đối xứng tịnh tiến + đảo ngược.

        1) Ít nhất một đỉnh nhãn 1 (tịnh tiến).
        2) Cạnh (u, v, w) nặng nhất: f(u) + w <= f(v) (đảo ngược).
           Đúng với mọi k, không phụ thuộc span = UB.
        """
        if self.span < 2:
            return []

        self._ensure_prefix()
        graph = self.bcp_problem.get_graph()
        clauses: list[list[int]] = [[self._le(v.id, 1) for v in graph.get_vertices()]]

        edges = self._unique_edges()
        if edges:
            degree: dict[int, int] = {}
            for a, b, _ in edges:
                degree[a] = degree.get(a, 0) + 1
                degree[b] = degree.get(b, 0) + 1

            u, v, w = max(edges, key=lambda e: (e[2], degree[e[0]] + degree[e[1]], -e[0], -e[1]))
            # f(v) >= f(u) + w:
            # Với mỗi label l của u: X_{u,l} -> f(v) >= l + w
            # f(v) >= l + w <=> NOT (f(v) <= l + w - 1) = NOT R_{v, l+w-1}
            for label in range(1, self.span + 1):
                cutoff = label + w - 1
                if cutoff >= self.span:
                    clauses.append([-self.get_var(("X", u, label))])
                else:
                    clauses.append([-self.get_var(("X", u, label)), -self._le(v, cutoff)])

        return clauses

    # ------------------------------------------------------------------ incremental
    def span_assumptions(self, k: int) -> list[int] | None:
        """span <= k  <=>  le(v, k) với mọi v (nhãn của v <= k)."""
        if k >= self.span:
            return []                     # không cần ràng buộc gì thêm
        if k < 1:
            return None                   # không có nhãn nào <= k
        return [self._le(v.id, k) for v in self.bcp_problem.get_graph().get_vertices()]

    def decode_ends(self, model: set[int]) -> dict[int, int]:
        return {
            v.id: next(c for c in range(1, self.span + 1) if self.get_var(("X", v.id, c)) in model)
            for v in self.bcp_problem.get_graph().get_vertices()
        }

    # ------------------------------------------------------------------ helpers
    def _le(self, vertex_id: int, label: int) -> int:
        """[nhãn <= label] = R_{v,label}, hợp lệ với 1 <= label <= span-1."""
        prefix = self.prefix[vertex_id]
        index = label - 1
        if not 0 <= index < len(prefix):
            raise ValueError(
                f"no prefix variable for label {label} of vertex {vertex_id} "
                f"(valid labels 1..{len(prefix)})"
            )
        return prefix[index]

    def le(self, vertex, label: int) -> int:
        """Giữ chữ ký cũ (nhận đối tượng đỉnh) cho code bên ngoài."""
        return self._le(vertex.id, label)