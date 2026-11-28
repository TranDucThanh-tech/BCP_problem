from src.solvers.mip.mip_backend import MipBackend
from src.solvers.mip.mip_bcp_solver import MipBCPSolver
from src.solvers.mip.mip_solver_factory import MipSolverFactory


class CplexBackend(MipBackend):
    """Backend thực thi qua API cấp thấp của cplex (nhanh hơn docplex với mô hình lớn).

    Biến là chỉ số cột. Ràng buộc được gom thành từng lô rồi mới nạp vào CPLEX,
    vì nạp từng ràng buộc một rất chậm khi mô hình có hàng triệu ràng buộc (ASS-I-B).
    """

    BATCH_SIZE = 10000
    TYPES = {MipBackend.BINARY: "B", MipBackend.INTEGER: "I", MipBackend.CONTINUOUS: "C"}
    SENSES = {"<=": "L", ">=": "G", "==": "E"}

    def __init__(self):
        # Import muộn: máy không cài cplex vẫn chạy được các họ solver khác.
        try:
            import cplex
        except ImportError as exc:
            raise ImportError(
                "Thư viện cplex chưa được cài đặt. "
                "Cài đặt bằng: pip install cplex"
            ) from exc

        self.cplex = cplex
        self.model = cplex.Cplex()
        for set_stream in (self.model.set_log_stream, self.model.set_results_stream,
                           self.model.set_warning_stream, self.model.set_error_stream):
            set_stream(None)
        self.model.objective.set_sense(self.model.objective.sense.minimize)
        self.rows, self.row_senses, self.row_rhs = [], [], []
        self.values = None

    def add_var(self, name, lb, ub, kind):
        return self.model.variables.add(lb=[lb], ub=[ub], types=[self.TYPES[kind]], names=[name])[0]

    def add_constraint(self, terms, sense, rhs):
        self.rows.append(self.cplex.SparsePair(ind=[var for var, _ in terms],
                                               val=[float(coef) for _, coef in terms]))
        self.row_senses.append(self.SENSES[sense])
        self.row_rhs.append(float(rhs))
        if len(self.rows) >= self.BATCH_SIZE:
            self._flush()

    def _flush(self):
        if self.rows:
            self.model.linear_constraints.add(lin_expr=self.rows, senses=self.row_senses,
                                              rhs=self.row_rhs)
            self.rows, self.row_senses, self.row_rhs = [], [], []

    def minimize(self, terms):
        self.model.objective.set_linear([(var, float(coef)) for var, coef in terms])

    def solve(self, time_limit, workers):
        self._flush()
        # mipgap mặc định 1e-4 chỉ đúng khi span < 10^4; đặt 0 để "optimal" luôn là tối ưu thật.
        self.model.parameters.mip.tolerances.mipgap.set(0.0)
        self.model.parameters.threads.set(workers)
        if time_limit is not None:
            self.model.parameters.timelimit.set(time_limit)
        self.model.solve()

        solution = self.model.solution
        if not solution.is_primal_feasible():
            return "none"
        self.values = solution.get_values()
        optimal = (solution.status.MIP_optimal, solution.status.optimal_tolerance)
        return "optimal" if solution.get_status() in optimal else "feasible"

    def get_value(self, var):
        return self.values[var]

    def delete(self):
        self.model.end()


@MipSolverFactory.register("cplex")
class CplexBCPSolver(MipBCPSolver):
    """CPLEX MIP giải mô hình chọn bởi --mip-model (mặc định ASS-I-B)."""

    def create_backend(self):
        return CplexBackend()
