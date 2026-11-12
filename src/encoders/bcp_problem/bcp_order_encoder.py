from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder import BCPEncoder
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory


@BCPEncoderFactory.register("order")
class BCPOrderEncoder(BCPEncoder):
    """Order encoding (>=) chỉ dùng biến G, ràng buộc khoảng cách theo kiểu order.

    - G[v, c] : label(v) >= c, c = 2 .. span   (G_1 luôn True, G_{span+1} luôn False)
    - Không có biến X; biến phụ duy nhất là biến chọn span L_k.
    - X_{u,l} được thay bằng G_{u,l} ∧ ¬G_{u,l+1}.

    Ràng buộc đỉnh: G_{v,c+1} -> G_{v,c}. Nhãn của v = 1 + số biến G_{v,c} đúng.
    Ràng buộc khoảng cách |f(u) - f(v)| >= w: với mỗi nhãn l của u,
        X_{u,l} -> v không có nhãn trong [l-w+1, l+w-1]
                 = ¬G_{u,l} ∨ G_{u,l+1} ∨ ¬G_{v,l-w+1} ∨ G_{v,l+w}
    Ràng buộc đối xứng nên chỉ cần viết một chiều (u -> v).

    Đồng bộ với "ladder" / "ladder_2" / "order_2":
      * Biến chọn span L_k = [mọi nhãn <= k]; span_assumptions(k) chỉ còn 1 literal.
      * Phá đối xứng đảo ngược bằng thứ tự f(u) + w <= f(v) trên cạnh nặng nhất
        (đúng với mọi k, không phụ thuộc span = UB).
      * Bỏ khối "thu hẹp miền" riêng (các nhãn bị cấm vẫn ra mệnh đề rút gọn một cách tự nhiên).
      * Bỏ qua cạnh khuyên u == v.
    """

    def __init__(self, bcp_problem: BCPProblem):
        super().__init__(bcp_problem)
        self.graph = bcp_problem.get_graph()
        self.span = bcp_problem.get_span()
        self._edges_cache: list[tuple[int, int, int]] | None = None

    # ------------------------------------------------------------------ vertices
    def encode_vertex_constraint(self) -> list[list[int]]:
        """Tính đơn điệu G_{v,c+1} -> G_{v,c} và biến chọn span L_k -> ¬G_{v,k+1}."""
        clauses: list[list[int]] = []
        vertices = list(self.graph.get_vertices())

        for vertex in vertices:
            for c in range(2, self.span):
                clauses.append([-self.ge(vertex.id, c + 1), self.ge(vertex.id, c)])

        # L_k đúng  =>  mọi đỉnh có nhãn <= k.  Chỉ cần chiều L_k -> ..., vì L_k chỉ
        # xuất hiện như assumption. Chuỗi order lo phần các k lớn hơn.
        for k in range(1, self.span):
            for vertex in vertices:
                clauses.append([-self.span_lit(k), self.le(vertex.id, k)])
        return clauses

    # ------------------------------------------------------------------ edges
    def _unique_edges(self) -> list[tuple[int, int, int]]:
        """Gộp cạnh trùng / hai chiều, bỏ cạnh khuyên và trọng số <= 0; giữ trọng số lớn nhất."""
        if self._edges_cache is not None:
            return self._edges_cache
        best: dict[tuple[int, int], int] = {}
        for edge in self.graph.get_edges():
            if edge.weight <= 0:                          # |f(u)-f(v)| >= 0 luôn đúng
                continue
            if edge.u.id == edge.v.id:                    # cạnh khuyên (trọng số đỉnh), bỏ qua
                continue
            key = (min(edge.u.id, edge.v.id), max(edge.u.id, edge.v.id))
            best[key] = max(best.get(key, 0), edge.weight)
        self._edges_cache = [(a, b, w) for (a, b), w in best.items()]
        return self._edges_cache

    def encode_distance_constraint(self) -> list[list[int]]:
        """X_{u,l} -> v không có nhãn trong [l-w+1, l+w-1], với X_{u,l} = G_{u,l} ∧ ¬G_{u,l+1}."""
        span = self.span
        clauses: list[list[int]] = []
        for u, v, w in self._unique_edges():
            for label in range(1, span + 1):
                clause: list[int] = []
                if label > 1:                             # ¬G_{u,l}: G_{u,1} luôn True
                    clause.append(-self.ge(u, label))
                if label < span:                          # G_{u,l+1}: G_{u,span+1} luôn False
                    clause.append(self.ge(u, label + 1))
                forbid = self.window_clause(v, label - w + 1, label + w - 1)
                if forbid is not None:                    # cửa sổ chứa label nên không bao giờ rỗng
                    clauses.append(clause + forbid)       # [] nghĩa là UNSAT
        return clauses

    def _order_clauses(self, u: int, v: int, w: int) -> list[list[int]]:
        """Mệnh đề cho f(v) >= f(u) + w.

        Với c = nhãn của u: G_{u,c} -> G_{v,c+w}. G_{u,1} luôn đúng nên c = 1 cho mệnh đề đơn;
        nếu c + w > span thì G_{u,c} phải sai.
        """
        clauses: list[list[int]] = []

        if 1 + w <= self.span:
            clauses.append([self.ge(v, 1 + w)])
        else:
            clauses.append([])                            # f(u) >= 1 luôn đúng nên vô nghiệm

        for c in range(2, self.span + 1):
            if c + w <= self.span:
                clauses.append([-self.ge(u, c), self.ge(v, c + w)])
            else:
                clauses.append([-self.ge(u, c)])
        return clauses

    # ------------------------------------------------------------------ symmetry
    def encode_symmetry_breaking(self) -> list[list[int]]:
        """Phá đối xứng tịnh tiến + đảo ngược. Cả hai đúng với mọi k.

        1) Ít nhất một đỉnh nhãn 1 (tịnh tiến).
        2) Cạnh (u, v, w) nặng nhất: f(u) + w <= f(v).
           Đảo f -> (M+1) - f với M = nhãn lớn nhất giữ nguyên min = 1, max = M và hoán đổi
           thứ tự f(u), f(v) (khác nhau vì w >= 1), nên mỗi lớp đối xứng còn đúng 1 nghiệm.
        """
        if self.span < 2:
            return []

        clauses: list[list[int]] = [[-self.ge(v.id, 2) for v in self.graph.get_vertices()]]

        edges = self._unique_edges()
        if edges:
            degree: dict[int, int] = {}
            for a, b, _ in edges:
                degree[a] = degree.get(a, 0) + 1
                degree[b] = degree.get(b, 0) + 1
            # Nặng nhất; hòa thì tổng bậc hai đầu lớn nhất (propagate nhiều hơn); hòa nữa thì id nhỏ.
            u, v, w = max(edges, key=lambda e: (e[2], degree[e[0]] + degree[e[1]], -e[0], -e[1]))
            clauses.extend(self._order_clauses(u, v, w))
        return clauses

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
        if start > 1:                                     # ¬G_start: nhãn < start
            clause.append(-self.ge(vertex_id, start))
        if end < self.span:                               # G_{end+1}: nhãn > end
            clause.append(self.ge(vertex_id, end + 1))
        return clause

    # ------------------------------------------------------------------ incremental
    def span_assumptions(self, k: int) -> list[int] | None:
        """span <= k  <=>  L_k (một literal duy nhất)."""
        if k >= self.span:
            return []                     # không cần ràng buộc thêm
        if k < 1:
            return None                   # không có nhãn nào <= k
        return [self.span_lit(k)]

    def decode_ends(self, model: set[int]) -> dict[int, int]:
        """Nhãn = 1 + số biến G_{v,c} đúng (chuỗi đơn điệu đảm bảo tính liên tục)."""
        return {
            v.id: 1 + sum(1 for c in range(2, self.span + 1) if self.ge(v.id, c) in model)
            for v in self.graph.get_vertices()
        }

    # ------------------------------------------------------------------ helpers
    def ge(self, vertex_id: int, label: int) -> int:
        """[nhãn >= label] = G_{v,label}, hợp lệ với 2 <= label <= span."""
        if not 2 <= label <= self.span:
            raise ValueError(f"G_(v={vertex_id},{label}) không phải biến (hợp lệ 2..{self.span})")
        return self.get_var(("G", vertex_id, label))

    def le(self, vertex_id: int, label: int) -> int:
        """[nhãn <= label] = ¬G_{v,label+1}, hợp lệ với 1 <= label <= span-1."""
        return -self.ge(vertex_id, label + 1)

    def span_lit(self, k: int) -> int:
        """L_k = [mọi nhãn <= k], hợp lệ với 1 <= k <= span-1."""
        if not 1 <= k <= self.span - 1:
            raise ValueError(f"L_{k} không phải biến (hợp lệ 1..{self.span - 1})")
        return self.get_var(("L", k))