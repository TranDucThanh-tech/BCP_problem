from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder import BCPEncoder
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory
from src.encoders.cardinality.order_encoder import OrderEncoder  # chỉnh đường import theo repo


@BCPEncoderFactory.register("order_2")
class BCPOrder2Encoder(BCPEncoder):
    """Order encoding (>=) cho BCP, mã hóa khoảng cách theo từng nhãn của u.

    X_{v,c} = [nhãn của v = c],  c = 1..span.
    G_{v,c} = [nhãn của v >= c], do OrderEncoder.encode_exactly_one sinh ra:
              G_1 = true, G_span = X_{v,span}, G_{span+1} = false,
              biến phụ thật sự chỉ là G_{v,1..span-1}.

    Ràng buộc đỉnh: exactly-one trên X_{v,1..span} (OrderEncoder).
    Ràng buộc khoảng cách |f(u) - f(v)| >= w: với mỗi nhãn l của u,
        X_{u,l} -> v không có nhãn trong [l-w+1, l+w-1]
                 = ¬X_{u,l} ∨ ¬G_{v,l-w+1} ∨ G_{v,l+w}      (mệnh đề 3 literal)
    Ràng buộc đối xứng nên chỉ cần viết một chiều (u -> v).

    Đồng bộ với "ladder" / "ladder_2":
      * Biến chọn span L_k = [mọi nhãn <= k]; span_assumptions(k) chỉ còn 1 literal.
      * Phá đối xứng đảo ngược bằng thứ tự f(u) + w <= f(v) trên cạnh nặng nhất
        (đúng với mọi k, không phụ thuộc span = UB).
      * Bỏ khối "thu hẹp miền" riêng (các nhãn bị cấm vẫn ra mệnh đơn ¬X_{u,l} một cách tự nhiên).
      * Bỏ qua cạnh khuyên u == v.

    Lưu ý: ge() dựa vào cách OrderEncoder đặt tên biến ("G", tuple(keys), i)
    và OrderEncoder phải dùng chung kho biến với encoder này.
    """

    def __init__(self, bcp_problem: BCPProblem):
        super().__init__(bcp_problem)
        self.graph = bcp_problem.get_graph()
        self.span = bcp_problem.get_span()
        self._edges_cache: list[tuple[int, int, int]] | None = None

        # Dòng này phụ thuộc constructor của CardinalityEncoder; chỉnh nếu khác.
        self.cardinality_encoder = OrderEncoder(self.vm)

        # keys của exactly-one cho từng đỉnh; tuple băm một lần để tra G nhanh
        self._keys = {
            v.id: [("X", v.id, c) for c in range(1, self.span + 1)]
            for v in self.graph.get_vertices()
        }
        self._tag = {vid: tuple(keys) for vid, keys in self._keys.items()}

    @property
    def supports_domain_reduction(self) -> bool:
        return True


    # ------------------------------------------------------------------ vertices
    def encode_vertex_constraint(self) -> list[list[int]]:
        """Exactly-one trên X_{v,1..span} (OrderEncoder) và biến chọn span L_k -> ¬G_{v,k+1}."""
        clauses: list[list[int]] = []
        vertices = list(self.graph.get_vertices())

        for vertex in vertices:
            clauses.extend(self.cardinality_encoder.encode_exactly_one(self._keys[vertex.id]))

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
        """X_{u,l} -> v không có nhãn trong [l-w+1, l+w-1], với mọi l = 1..span."""
        clauses: list[list[int]] = []
        for u, v, w in self._unique_edges():
            for label in range(1, self.span + 1):
                forbid = self.window_clause(v, label - w + 1, label + w - 1)
                if forbid is not None:                    # cửa sổ chứa label nên không bao giờ rỗng
                    clauses.append([-self.x(u, label)] + forbid)
        return clauses

    def _order_clauses(self, u: int, v: int, w: int) -> list[list[int]]:
        """Mệnh đề cho f(v) >= f(u) + w, viết bằng G_{.,c} = [nhãn >= c].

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

        1) Ít nhất một đỉnh nhãn 1 (tịnh tiến): dùng thẳng X_{v,1}.
        2) Cạnh (u, v, w) nặng nhất: f(u) + w <= f(v).
           Đảo f -> (M+1) - f với M = nhãn lớn nhất giữ nguyên min = 1, max = M và hoán đổi
           thứ tự f(u), f(v) (khác nhau vì w >= 1), nên mỗi lớp đối xứng còn đúng 1 nghiệm.
        """
        if self.span < 2:
            return []

        clauses: list[list[int]] = [[self.x(v.id, 1) for v in self.graph.get_vertices()]]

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

        if start == end:                                  # một nhãn: dùng thẳng X
            return [-self.x(vertex_id, start)]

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
        """Nhãn = c sao cho X_{v,c} đúng (exactly-one đảm bảo có đúng một)."""
        return {
            v.id: next(c for c in range(1, self.span + 1) if self.x(v.id, c) in model)
            for v in self.graph.get_vertices()
        }

    # ------------------------------------------------------------------ helpers
    def x(self, vertex_id: int, label: int) -> int:
        """[nhãn = label] = X_{v,label}, hợp lệ với 1 <= label <= span."""
        if not 1 <= label <= self.span:
            raise ValueError(f"X_(v={vertex_id},{label}) không phải biến (hợp lệ 1..{self.span})")
        return self.get_var(("X", vertex_id, label))

    def ge(self, vertex_id: int, label: int) -> int:
        """[nhãn >= label] = G_{v,label}, hợp lệ với 2 <= label <= span."""
        if not 2 <= label <= self.span:
            raise ValueError(f"G_(v={vertex_id},{label}) không phải biến (hợp lệ 2..{self.span})")
        if label == self.span:                            # G_span chính là X_{v,span}
            return self.x(vertex_id, self.span)
        return self.get_var(("G", self._tag[vertex_id], label))

    def le(self, vertex_id: int, label: int) -> int:
        """[nhãn <= label] = ¬G_{v,label+1}, hợp lệ với 1 <= label <= span-1."""
        return -self.ge(vertex_id, label + 1)

    def span_lit(self, k: int) -> int:
        """L_k = [mọi nhãn <= k], hợp lệ với 1 <= k <= span-1."""
        if not 1 <= k <= self.span - 1:
            raise ValueError(f"L_{k} không phải biến (hợp lệ 1..{self.span - 1})")
        return self.get_var(("L", k))