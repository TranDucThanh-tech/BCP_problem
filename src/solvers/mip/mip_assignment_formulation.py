from src.bcp.bcp_problem import BCPProblem
from src.solvers.mip.mip_backend import MipBackend
from src.solvers.mip.mip_formulation import MipFormulation
from src.solvers.mip.mip_formulation_factory import MipFormulationFactory


@MipFormulationFactory.register("assignment")
class MipAssignmentFormulation(MipFormulation):
    """ASS-I-B trong Faber, Jabrayilov, Mutzel (SAT 2024), mục 2.1.1, với H = span (= UB).

    - x[v, i] : v nhận màu i, i = 1 .. H (nhị phân)
    - z       : màu lớn nhất (liên tục, như paper), z trong [lb, H]

        (3a) sum_i x[v, i] = 1                 với mọi đỉnh v
        (3b) x[u, i] + x[v, j] <= 1             với mọi cạnh (u, v, d), mọi i, j có |i - j| < d
        (3c) z >= i * x[v, i]                   với mọi v, i
        mục tiêu: min z

    Số ràng buộc khớp Lemma 1 của paper: (H + 1)|V| + sum_e [H(2d - 1) - (d^2 - d)].
    """

    def __init__(self, bcp_problem: BCPProblem, lb: int = 1):
        super().__init__(bcp_problem, lb)
        self.x: dict[tuple[int, int], object] = {}

    def build(self, backend: MipBackend) -> None:
        colors = range(1, self.span + 1)
        vertices = [v.id for v in self.graph.get_vertices()]

        self.x = {(v, i): backend.add_var(f"x_{v}_{i}", 0, 1, MipBackend.BINARY)
                  for v in vertices for i in colors}
        z = backend.add_var("z", max(self.lb, 1), self.span, MipBackend.CONTINUOUS)

        for v in vertices:                                # (3a)
            backend.add_constraint([(self.x[v, i], 1) for i in colors], "==", 1)

        for u, v, d in self._unique_edges():              # (3b)
            for i in colors:
                for j in range(max(1, i - d + 1), min(self.span, i + d - 1) + 1):
                    backend.add_constraint([(self.x[u, i], 1), (self.x[v, j], 1)], "<=", 1)

        for v in vertices:                                # (3c)
            for i in colors:
                backend.add_constraint([(z, 1), (self.x[v, i], -i)], ">=", 0)

        backend.minimize([(z, 1)])

    def decode_ends(self, backend: MipBackend) -> dict[int, int]:
        """Màu của v là i có x[v, i] lớn nhất (bằng 1, chỉ lệch do sai số số học)."""
        colors = range(1, self.span + 1)
        return {
            v.id: max(colors, key=lambda i: backend.get_value(self.x[v.id, i]))
            for v in self.graph.get_vertices()
        }
