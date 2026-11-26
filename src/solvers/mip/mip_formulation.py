from abc import ABC, abstractmethod

from src.bcp.bcp_problem import BCPProblem
from src.solvers.mip.mip_backend import MipBackend


class MipFormulation(ABC):
    """Mô hình MIP của BCP, viết một lần và dựng được trên mọi MipBackend.

    span của bcp_problem là cận trên H của màu; lb là cận dưới của span.
    """

    def __init__(self, bcp_problem: BCPProblem, lb: int = 1):
        self.bcp_problem = bcp_problem
        self.graph = bcp_problem.get_graph()
        self.span = bcp_problem.get_span()
        self.lb = lb

    @abstractmethod
    def build(self, backend: MipBackend) -> None:
        """Thêm biến, ràng buộc và mục tiêu vào backend."""
        pass

    @abstractmethod
    def decode_ends(self, backend: MipBackend) -> dict[int, int]:
        """Giải mã nghiệm của backend thành màu của từng đỉnh."""
        pass

    def _unique_edges(self) -> list[tuple[int, int, int]]:
        """Gộp cạnh trùng / hai chiều, bỏ cạnh khuyên và trọng số <= 0; giữ trọng số lớn nhất."""
        best: dict[tuple[int, int], int] = {}
        for edge in self.graph.get_edges():
            if edge.weight <= 0:                          # |f(u)-f(v)| >= 0 luôn đúng
                continue
            if edge.u.id == edge.v.id:                    # cạnh khuyên (trọng số đỉnh), bỏ qua
                continue
            key = (min(edge.u.id, edge.v.id), max(edge.u.id, edge.v.id))
            best[key] = max(best.get(key, 0), edge.weight)
        return [(a, b, w) for (a, b), w in best.items()]
