from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder import BCPEncoder
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory


@BCPEncoderFactory.register("staircase_aux")
class BCPStaircaseWithAuxVarsEncoder(BCPEncoder):
    """Staircase encoding (có biến phụ) cho Bandwidth Coloring Problem.

    Mỗi đỉnh v nhận đúng một màu c ∈ [1, span]; mỗi cạnh (u,v,w) yêu cầu
    |c_u - c_v| >= w. Biến chính: x[v,c] = [c_v = c].

    Với mỗi đỉnh, dải màu [1..span] được chia thành các khối rộng k_v:
        khối j = [bs, be],  bs = j*k_v + 1,  be = min(bs + k_v - 1, span)
    Trong mỗi khối có các biến phụ
        Suf(c) = OR x[c..be]   (hậu tố)      Pre(c) = OR x[bs..c]   (tiền tố)
    Biến của cả khối B_j = Suf(bs) = Pre(be).

    - Đỉnh : at-most-one trong khối nhờ chuỗi Suf, exactly-one giữa các khối
             trên các biến B_j.
    - Cạnh : conflict <=> tồn tại s sao cho c_u, c_v cùng ∈ [s, s+w-1].
             Cửa sổ dài w <= k_u nên rơi vào tối đa 2 khối: một hậu tố của khối
             trước + một tiền tố của khối sau -> đã có sẵn biến phụ. Mỗi cặp
             mảnh (u, v) cho 1 mệnh đề 2 literal. Mảnh nằm giữa khối dùng biến
             hiệu  D <-> Suf(lo) ∧ ¬Suf(hi+1)  (đúng vì mỗi đỉnh chỉ có 1 màu).

    width = "vary" : k_v = trọng số cạnh lớn nhất kề v.
    width = "fixed": mọi đỉnh không cô lập dùng k = trọng số cạnh lớn nhất toàn cục
                     (giống bản C++; các cửa sổ ngắn hơn k thường rơi vào giữa khối
                     nên biến hiệu D được cache theo (v, lo, hi) là rất quan trọng).
    use_heuristic  : cạnh trọng số 1 chỉ dùng ¬x[u,c] ∨ ¬x[v,c] (không cần cửa sổ).
    Đỉnh cô lập chỉ cần cố định màu 1.
    Giả định trọng số cạnh w >= 1.
    """

    def __init__(self, bcp_problem: BCPProblem, width: str = "fixed", use_heuristic: bool = True):
        super().__init__(bcp_problem)
        if width not in ("vary", "fixed"):
            raise ValueError(f"width phải là 'vary' hoặc 'fixed', nhận được {width!r}")
        self.width = width
        self.use_heuristic = use_heuristic
        self.graph = bcp_problem.get_graph()
        self.span = bcp_problem.get_span()          # horizon = UB

        self.edges: list[tuple[int, int, int]] = self._unique_edges()
        self.isolated: set[int] = self._find_isolated()
        self.k: dict[int, int] = self._compute_block_width()
        self._diff_defined: set[tuple] = set()      # các biến hiệu D đã được định nghĩa

    # ------------------------------------------------------------------ setup
    def _unique_edges(self) -> list[tuple[int, int, int]]:
        """Gộp cạnh trùng / hai chiều, giữ trọng số lớn nhất, bỏ self-loop."""
        best: dict[tuple[int, int], int] = {}
        for edge in self.graph.get_edges():
            if edge.u.id == edge.v.id:
                continue
            key = (min(edge.u.id, edge.v.id), max(edge.u.id, edge.v.id))
            best[key] = max(best.get(key, edge.weight), edge.weight)
        return [(a, b, w) for (a, b), w in best.items()]

    def _find_isolated(self) -> set[int]:
        touched: set[int] = set()
        for a, b, _ in self.edges:
            touched.add(a)
            touched.add(b)
        return {v.id for v in self.graph.get_vertices() if v.id not in touched}

    def _is_pairwise_edge(self, w: int) -> bool:
        """Cạnh trọng số 1 (khi bật heuristic) không cần cửa sổ."""
        return self.use_heuristic and w == 1

    def _compute_block_width(self) -> dict[int, int]:
        """k_v = trọng số lớn nhất của các cạnh cần cửa sổ kề v (cửa sổ dài nhất <= k_v)."""
        need: dict[int, int] = {v.id: 0 for v in self.graph.get_vertices()}
        for a, b, w in self.edges:
            if self._is_pairwise_edge(w):
                continue
            need[a] = max(need[a], w)
            need[b] = max(need[b], w)
        w_max = max((w for _, _, w in self.edges), default=1)   # trọng số lớn nhất toàn cục

        k: dict[int, int] = {}
        for vid, nd in need.items():
            if vid not in self.isolated and self.width == "fixed":
                raw = w_max                          # như bản C++: mọi đỉnh không cô lập dùng chung k
            elif nd == 0:                            # không có cạnh cần cửa sổ: khối rộng 1
                raw = 1
            else:
                raw = nd
            k[vid] = max(1, min(raw, self.span))
        return k

    # ------------------------------------------------------------------ variables
    def _x(self, vertex_id: int, c: int) -> int:
        """x[v,c] = [c_v = c], 1 <= c <= span."""
        if not 1 <= c <= self.span:
            raise ValueError(f"x(v={vertex_id}, c={c}) ngoài miền 1..{self.span}")
        return self.get_var(("X", vertex_id, c))

    def _range_var(self, vertex_id: int, lo: int, hi: int) -> int:
        """Biến cho OR x[lo..hi]; lo == hi thì chính là x. Khối đầy đủ dùng chung
        một biến cho cả vai trò tiền tố lẫn hậu tố."""
        if lo == hi:
            return self._x(vertex_id, lo)
        return self.get_var(("R", vertex_id, lo, hi))

    def _blocks(self, vertex_id: int) -> list[tuple[int, int]]:
        n, k = self.span, self.k[vertex_id]
        return [(bs, min(bs + k - 1, n)) for bs in range(1, n + 1, k)]

    @staticmethod
    def _or_def(r: int, a: int, b: int) -> list[list[int]]:
        """r <-> (a ∨ b)."""
        return [[-a, r], [-b, r], [-r, a, b]]

    # ------------------------------------------------------------------ vertices
    def encode_block(self, vertex_id: int, bs: int, be: int) -> list[list[int]]:
        """Biến phụ + AMO bên trong một khối [bs, be].

        Hậu tố: Suf(c) <-> x[c] ∨ Suf(c+1),  c = be-1 .. bs
                 và  ¬x[c] ∨ ¬Suf(c+1)         (at-most-one trong khối)
        Tiền tố: Pre(c) <-> Pre(c-1) ∨ x[c],  c = bs+1 .. be-1
                 (Pre(be) = Suf(bs) đã có, Pre(bs) = x[bs])
        Phân hoạch: với mỗi c = bs+1 .. be-1,  B <-> Pre(c) ∨ Suf(c+1)  và
                 ¬Pre(c) ∨ ¬Suf(c+1)  (giúp propagate hai chiều giữa Pre, Suf, B)
        """
        clauses: list[list[int]] = []
        for c in range(be - 1, bs - 1, -1):
            x_c = self._x(vertex_id, c)
            suf_next = self._range_var(vertex_id, c + 1, be)
            suf = self._range_var(vertex_id, c, be)
            clauses.extend(self._or_def(suf, x_c, suf_next))
            clauses.append([-x_c, -suf_next])
        for c in range(bs + 1, be):
            pre = self._range_var(vertex_id, bs, c)
            pre_prev = self._range_var(vertex_id, bs, c - 1)
            clauses.extend(self._or_def(pre, pre_prev, self._x(vertex_id, c)))

        # c = bs bị bỏ qua vì trùng đúng với định nghĩa Suf(bs) ở trên
        if be - bs >= 2:
            block = self._range_var(vertex_id, bs, be)
            for c in range(bs + 1, be):
                left = self._range_var(vertex_id, bs, c)
                right = self._range_var(vertex_id, c + 1, be)
                clauses += [[-left, -right], [-left, block],
                            [-right, block], [-block, left, right]]
        return clauses

    def _exactly_one(self, vertex_id: int, lits: list[int]) -> list[list[int]]:
        """Exactly-one trên các biến khối (pairwise nếu ít, sequential counter nếu nhiều)."""
        clauses: list[list[int]] = [list(lits)]
        m = len(lits)
        if m <= 1:
            return clauses
        if m <= 4:
            for i in range(m):
                for j in range(i + 1, m):
                    clauses.append([-lits[i], -lits[j]])
            return clauses

        s = [self.get_var(("EO", vertex_id, i)) for i in range(m - 1)]
        clauses.append([-lits[0], s[0]])
        for i in range(1, m - 1):
            clauses.append([-lits[i], s[i]])
            clauses.append([-s[i - 1], s[i]])
            clauses.append([-lits[i], -s[i - 1]])
        clauses.append([-lits[m - 1], -s[m - 2]])
        return clauses

    def encode_vertex_constraint(self) -> list[list[int]]:
        """Mỗi đỉnh đúng một màu: staircase trong khối + exactly-one giữa các khối."""
        clauses: list[list[int]] = []
        for vertex in self.graph.get_vertices():
            vid = vertex.id
            if vid in self.isolated:                 # không bị ràng buộc: cố định màu 1
                clauses.append([self._x(vid, 1)])
                continue
            block_vars: list[int] = []
            for bs, be in self._blocks(vid):
                clauses.extend(self.encode_block(vid, bs, be))
                block_vars.append(self._range_var(vid, bs, be))
            clauses.extend(self._exactly_one(vid, block_vars))
        return clauses

    # ------------------------------------------------------------------ window
    def _piece_lit(self, vertex_id: int, lo: int, hi: int, bs: int, be: int,
                   out: list[list[int]]) -> int:
        """Literal cho [màu ∈ lo..hi] với [lo..hi] nằm trong khối [bs..be]."""
        if lo == bs:                                  # tiền tố (gồm cả khối đầy đủ)
            return self._range_var(vertex_id, bs, hi)
        if hi == be:                                  # hậu tố
            return self._range_var(vertex_id, lo, be)

        # nằm giữa khối: D <-> Suf(lo) ∧ ¬Suf(hi+1)
        key = ("D", vertex_id, lo, hi)
        s = self.get_var(key)
        if key not in self._diff_defined:
            self._diff_defined.add(key)
            a = self._range_var(vertex_id, lo, be)
            b = self._range_var(vertex_id, hi + 1, be)
            out.append([-a, b, s])
            out.append([-s, a])
            out.append([-s, -b])
        return s

    def encode_window(self, vertex_id: int, start: int, end: int,
                      out: list[list[int]]) -> list[int] | None:
        """Tách cửa sổ màu [start, end] (cắt vào [1, span]) thành các mảnh,
        trả về danh sách literal; màu của v ∈ cửa sổ <=> OR các literal.
        None nếu cửa sổ rỗng. Các mệnh đề định nghĩa biến hiệu (nếu có) được đẩy vào `out`."""
        lo, hi = max(start, 1), min(end, self.span)
        if lo > hi:
            return None

        k, n = self.k[vertex_id], self.span
        lits: list[int] = []
        cur = lo
        while cur <= hi:
            bs = (cur - 1) // k * k + 1
            be = min(bs + k - 1, n)
            top = min(hi, be)
            lits.append(self._piece_lit(vertex_id, cur, top, bs, be, out))
            cur = top + 1
        return lits

    # ------------------------------------------------------------------ edges
    def encode_distance_constraint(self) -> list[list[int]]:
        clauses: list[list[int]] = []
        span = self.span

        # Loại màu thừa (dư thừa về logic nhưng giúp propagate):
        # màu c của r không có màu hợp lệ cho đầu kia nếu c - w < 1 và c + w > span
        forbidden: dict[int, set[int]] = {}
        for a, b, w in self.edges:
            for r in (a, b):
                for c in range(1, span + 1):
                    if c - w < 1 and c + w > span:
                        forbidden.setdefault(r, set()).add(c)
        for r, colors in forbidden.items():
            for c in sorted(colors):
                clauses.append([-self._x(r, c)])

        for u, v, w in self.edges:
            if self._is_pairwise_edge(w):
                for c in range(1, span + 1):
                    clauses.append([-self._x(u, c), -self._x(v, c)])
                continue

            # Cửa sổ chung điểm bắt đầu s, độ dài w
            for s in range(1, max(span - w + 1, 1) + 1):
                pieces_u = self.encode_window(u, s, s + w - 1, clauses)
                pieces_v = self.encode_window(v, s, s + w - 1, clauses)
                if pieces_u is None or pieces_v is None:
                    continue
                for lu in pieces_u:
                    for lv in pieces_v:
                        clauses.append([-lu, -lv])
        return clauses

    # ------------------------------------------------------------------ symmetry
    def encode_symmetry_breaking(self) -> list[list[int]]:
        """Phá đối xứng không phụ thuộc span (đúng với mọi k khi giải incremental).

        1) Tịnh tiến: ít nhất một đỉnh ở màu 1.
        2) Phản chiếu c -> K + 1 - c đổi thứ tự trên mọi cạnh, nên có thể ép
           c_a < c_b trên cạnh nặng nhất (a, b, w): cấm c_a >= c_b + w, tức
               x[b,cb] -> ¬(c_a ∈ [cb + w, span]).

        Lưu ý: kiểu "đỉnh bậc cao nhất chỉ dùng nửa đầu dải màu" phản chiếu qua
        span nên không còn đúng khi assumption ép span giảm xuống k < span.
        """
        vertices = self.graph.get_vertices()
        if not vertices:
            return []

        clauses: list[list[int]] = [[self._x(v.id, 1) for v in vertices]]

        if self.edges:
            a, b, w = max(self.edges, key=lambda e: e[2])
            for cb in range(1, self.span + 1):
                pieces = self.encode_window(a, cb + w, self.span, clauses)
                if pieces is None:
                    continue
                x_b = self._x(b, cb)
                for la in pieces:
                    clauses.append([-x_b, -la])
        return clauses

    # ------------------------------------------------------------------ incremental
    def span_assumptions(self, k: int) -> list[int] | None:
        """span <= k  <=>  ¬x[v,c] với mọi c > k."""
        if k >= self.span:
            return []
        if k < 1:
            return None

        lits: list[int] = []
        for vertex in self.graph.get_vertices():
            for c in range(k + 1, self.span + 1):
                lits.append(-self._x(vertex.id, c))
        return lits

    def decode_ends(self, model: set[int]) -> dict[int, int]:
        """Màu của v = c với x[v,c] đúng (exactly-one đảm bảo duy nhất)."""
        colors: dict[int, int] = {}
        for v in self.graph.get_vertices():
            for c in range(1, self.span + 1):
                if self._x(v.id, c) in model:
                    colors[v.id] = c
                    break
            else:
                raise RuntimeError(f"Đỉnh {v.id} không có màu nào được gán trong model")
        return colors