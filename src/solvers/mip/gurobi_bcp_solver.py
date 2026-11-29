from src.solvers.mip.mip_backend import MipBackend
from src.solvers.mip.mip_bcp_solver import MipBCPSolver
from src.solvers.mip.mip_solver_factory import MipSolverFactory


class GurobiBackend(MipBackend):
    """Backend thực thi qua thư viện gurobipy. Tắt log; delete() giải phóng model và license."""

    def __init__(self):
        # Import muộn: máy không cài gurobipy vẫn chạy được các họ solver khác.
        try:
            import gurobipy as gp
        except ImportError as exc:
            raise ImportError(
                "Thư viện gurobipy chưa được cài đặt. "
                "Cài đặt bằng: pip install gurobipy"
            ) from exc

        self.gp = gp
        self.env = gp.Env(empty=True)
        self.env.setParam("OutputFlag", 0)
        self.env.start()
        self.model = gp.Model(env=self.env)
        self.types = {MipBackend.BINARY: gp.GRB.BINARY,
                      MipBackend.INTEGER: gp.GRB.INTEGER,
                      MipBackend.CONTINUOUS: gp.GRB.CONTINUOUS}
        self.senses = {"<=": gp.GRB.LESS_EQUAL, ">=": gp.GRB.GREATER_EQUAL, "==": gp.GRB.EQUAL}

    def _expr(self, terms):
        return self.gp.LinExpr([coef for _, coef in terms], [var for var, _ in terms])

    def add_var(self, name, lb, ub, kind):
        return self.model.addVar(lb=lb, ub=ub, vtype=self.types[kind], name=name)

    def add_constraint(self, terms, sense, rhs):
        self.model.addLConstr(self._expr(terms), self.senses[sense], rhs)

    def minimize(self, terms):
        self.model.setObjective(self._expr(terms), self.gp.GRB.MINIMIZE)

    def solve(self, time_limit, workers):
        # MIPGap mặc định 1e-4 chỉ đúng khi span < 10^4; đặt 0 để "optimal" luôn là tối ưu thật.
        self.model.Params.MIPGap = 0
        self.model.Params.Threads = workers
        if time_limit is not None:
            self.model.Params.TimeLimit = time_limit
        self.model.optimize()
        if self.model.SolCount == 0:
            return "none"
        return "optimal" if self.model.Status == self.gp.GRB.OPTIMAL else "feasible"

    def get_value(self, var):
        return var.X

    def delete(self):
        self.model.dispose()
        self.env.dispose()


@MipSolverFactory.register("gurobi")
class GurobiBCPSolver(MipBCPSolver):
    """Gurobi giải mô hình chọn bởi --mip-model (mặc định ASS-I-B)."""

    def create_backend(self):
        return GurobiBackend()
