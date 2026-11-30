from src.bcp.bcp_problem import BCPProblem
from src.solvers.mip.mip_backend import MipBackend
from src.solvers.mip.mip_formulation import MipFormulation
from src.solvers.mip.mip_formulation_factory import MipFormulationFactory


@MipFormulationFactory.register("bigm")
class MipBigMFormulation(MipFormulation):
    """Mô hình big-M, cùng ý tưởng với mô hình CP-SAT (cp:cpsat).

    - c[v] : màu của v, nguyên trong [1, H]
    - y[e] : chọn chiều của cạnh e = (u, v, d) (nhị phân)
    - z    : màu lớn nhất, nguyên trong [lb, H] (như biến span của CP-SAT)

        c[v] <= z                               với mọi đỉnh v
        y[e] = 1 : c[v] - c[u] >= d   <=>   c[v] - c[u] - M y[e] >= d - M
        y[e] = 0 : c[u] - c[v] >= d   <=>   c[u] - c[v] + M y[e] >= d
        mục tiêu: min z

    M = H - 1 + d là giá trị nhỏ nhất vẫn đúng, vì |c[u] - c[v]| <= H - 1.
    """

    def __init__(self, bcp_problem: BCPProblem, lb: int = 1):
        super().__init__(bcp_problem, lb)
        self.c: dict[int, object] = {}

    def build(self, backend: MipBackend) -> None:
        vertices = [v.id for v in self.graph.get_vertices()]

        self.c = {v: backend.add_var(f"c_{v}", 1, self.span, MipBackend.INTEGER) for v in vertices}
        z = backend.add_var("z", max(self.lb, 1), self.span, MipBackend.INTEGER)

        for v in vertices:
            backend.add_constraint([(self.c[v], 1), (z, -1)], "<=", 0)

        for u, v, d in self._unique_edges():
            y = backend.add_var(f"y_{u}_{v}", 0, 1, MipBackend.BINARY)
            big_m = self.span - 1 + d
            backend.add_constraint([(self.c[v], 1), (self.c[u], -1), (y, -big_m)], ">=", d - big_m)
            backend.add_constraint([(self.c[u], 1), (self.c[v], -1), (y, big_m)], ">=", d)

        backend.minimize([(z, 1)])

    def decode_ends(self, backend: MipBackend) -> dict[int, int]:
        return {v.id: round(backend.get_value(self.c[v.id])) for v in self.graph.get_vertices()}
