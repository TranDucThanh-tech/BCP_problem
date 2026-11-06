from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder import BCPEncoder
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory


@BCPEncoderFactory.register("ladder")
class BCPLadderEncoder(BCPEncoder):
    """Ladder encoding thuần cho BCP, chỉ dùng biến S_{v,c} = [nhãn của v >= c], c = 2..span.

    Ràng buộc đỉnh: S_{v,c+1} -> S_{v,c}. Nhãn của v = 1 + số biến S_{v,c} đúng.
    Cửa sổ [a, b]: OR(window[a,b]) = S_a ∧ ¬S_{b+1}   (S_1 luôn đúng, S_{span+1} luôn sai).
    Ràng buộc khoảng cách |f(u) - f(v)| >= w: với mọi cửa sổ [i, i+w-1],
    u và v không được cùng có nhãn trong cửa sổ đó.
    """

    def __init__(self, bcp_problem: BCPProblem):
        super().__init__(bcp_problem)
        self.graph = bcp_problem.get_graph()
        self.span = bcp_problem.get_span()

    # ------------------------------------------------------------------ vertices
    def encode_vertex_constraint(self) -> list[list[int]]:
        """Chuỗi ladder: S_{v,c+1} -> S_{v,c}. Không còn biến X hay biến phụ."""
        clauses: list[list[int]] = []
        for vertex in self.graph.get_vertices():
            for c in range(2, self.span):
                clauses.append([-self.ge(vertex.id, c + 1), self.ge(vertex.id, c)])
        return clauses

    # ------------------------------------------------------------------ edges
    def _unique_edges(self) -> list[tuple[int, int, int]]:
        """Gộp cạnh trùng / cạnh hai chiều (u,v) và (v,u), giữ trọng số lớn nhất."""
        best: dict[tuple[int, int], int] = {}
        for edge in self.graph.get_edges():
            if edge.weight <= 0:                          # |f(u)-f(v)| >= 0 luôn đúng
                continue
            key = (min(edge.u.id, edge.v.id), max(edge.u.id, edge.v.id))
            best[key] = max(best.get(key, 0), edge.weight)
        return [(a, b, w) for (a, b), w in best.items()]

    def encode_distance_constraint(self) -> list[list[int]]:
        clauses: list[list[int]] = []
        max_weight: dict[int, int] = {}                   # trọng số lớn nhất kề với mỗi đỉnh

        for u, v, w in self._unique_edges():
            max_weight[u] = max(max_weight.get(u, 0), w)
            max_weight[v] = max(max_weight.get(v, 0), w)

            for start in range(1, max(self.span - w + 1, 1) + 1):
                end = start + w - 1
                c1 = self.window_clause(u, start, end)
                c2 = self.window_clause(v, start, end)
                if c1 is not None and c2 is not None:
                    clauses.append(c1 + c2)

        # Thu hẹp miền: đỉnh có cạnh trọng số w chỉ nhận nhãn <= span-w hoặc >= w+1,
        # tức cấm cửa sổ [span-w+1, w]. Dư thừa về logic nhưng giúp propagate.
        for vid, w in max_weight.items():
            clause = self.window_clause(vid, self.span - w + 1, w)
            if clause is not None:
                clauses.append(clause)
        return clauses

    # ------------------------------------------------------------------ symmetry
    def encode_symmetry_breaking(self) -> list[list[int]]:
        """Có ít nhất một đỉnh nhãn 1 (dịch cả lời giải xuống vẫn hợp lệ).

        Đúng với mọi k trong span_assumptions.
        """
        if self.span < 2:
            return []
        return [[-self.ge(v.id, 2) for v in self.graph.get_vertices()]]

    # ------------------------------------------------------------------ window
    def window_clause(self, vertex_id: int, start_label: int, end_label: int) -> list[int] | None:
        """Mệnh đề cho ¬OR(nhãn của v trong [start, end]), cắt trong [1, span]. O(1).

        None  : luôn đúng (cửa sổ rỗng).
        []    : luôn sai (cửa sổ phủ hết [1, span]).
        """
        start, end = max(start_label, 1), min(end_label, self.span)
        if start > end:
            return None

        clause = []
        if start > 1:                                     # ¬S_start: nhãn < start
            clause.append(-self.ge(vertex_id, start))
        if end < self.span:                               # S_{end+1}: nhãn > end
            clause.append(self.ge(vertex_id, end + 1))
        return clause

    # ------------------------------------------------------------------ incremental
    def span_assumptions(self, k: int) -> list[int] | None:
        """span <= k  <=>  mọi đỉnh có nhãn <= k."""
        if k >= self.span:
            return []                     # không cần ràng buộc thêm
        if k < 1:
            return None                   # không có nhãn nào <= k
        return [self.le(v.id, k) for v in self.graph.get_vertices()]

    def decode_ends(self, model: set[int]) -> dict[int, int]:
        """Nhãn = 1 + số biến S_{v,c} đúng (chuỗi ladder đảm bảo S đơn điệu)."""
        return {
            v.id: 1 + sum(1 for c in range(2, self.span + 1) if self.ge(v.id, c) in model)
            for v in self.graph.get_vertices()
        }

    # ------------------------------------------------------------------ helpers
    def ge(self, vertex_id: int, label: int) -> int:
        """[nhãn >= label] = S_{v,label}, hợp lệ với 2 <= label <= span."""
        if not 2 <= label <= self.span:
            raise ValueError(f"S_(v={vertex_id},{label}) không phải biến (hợp lệ 2..{self.span})")
        return self.get_var(("S", vertex_id, label))

    def le(self, vertex_id: int, label: int) -> int:
        """[nhãn <= label] = ¬S_{v,label+1}, hợp lệ với 1 <= label <= span-1."""
        return -self.ge(vertex_id, label + 1)