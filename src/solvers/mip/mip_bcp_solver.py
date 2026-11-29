import time
from abc import abstractmethod

from src.bcp.bcp_problem import BCPProblem
from src.solvers.bcp_solver import BCPSolver, SolveResult
from src.solvers.mip.mip_backend import MipBackend
from src.solvers.mip.mip_formulation_factory import MipFormulationFactory


class MipBCPSolver(BCPSolver):
    """Template method: dựng mô hình -> giải -> giải mã viết một lần cho mọi MIP solver.

    Lớp con chỉ cài create_backend(), nên Gurobi và CPLEX giải đúng cùng một mô hình.
    time_limit tính cả thời gian dựng mô hình (ASS-I-B trên đồ thị lớn mất vài giây để dựng).
    """

    def __init__(self, graph, ub: int, lb: int = 1, *, mip_model: str = "assignment",
                 time_limit=None, workers: int = 8):
        super().__init__(graph, ub, lb)
        self.mip_model = mip_model
        self.time_limit = time_limit
        self.workers = workers

    @abstractmethod
    def create_backend(self) -> MipBackend:
        """Backend rỗng của thư viện giải cụ thể."""

    def run(self) -> SolveResult:
        start = time.perf_counter()
        formulation = MipFormulationFactory.create(
            self.mip_model, BCPProblem(self.graph, self.ub), self.lb)
        if not self.graph.get_vertices():                # đồ thị rỗng: không cần màu nào
            return SolveResult(0, {}, proven_optimal=True)
        if self.ub < self.lb:                            # miền [lb, ub] rỗng
            return SolveResult(None, None)
        # Một cạnh có d >= ub thì không thể thỏa trong [1, ub], vì |c_u - c_v| <= ub - 1
        if any(e.weight >= self.ub for e in self.graph.get_edges()):
            return SolveResult(None, None)

        backend = self.create_backend()
        try:
            formulation.build(backend)

            remaining = None
            if self.time_limit is not None:
                remaining = self.time_limit - (time.perf_counter() - start)
                if remaining <= 0:                       # hết giờ ngay lúc dựng mô hình
                    return SolveResult(None, None)

            status = backend.solve(remaining, self.workers)
            if status == "none":
                return SolveResult(None, None)

            ends = formulation.decode_ends(backend)
            return SolveResult(max(ends.values()), ends, proven_optimal=status == "optimal")
        finally:
            backend.delete()
