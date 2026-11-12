from ortools.sat.python import cp_model

from src.solvers.bcp_solver import BCPSolver, SolveResult
from src.solvers.cp.cp_solver_factory import CpSolverFactory


@CpSolverFactory.register("cpsat")
class CpSatBCPSolver(BCPSolver):
    """Mỗi đỉnh v nhận một màu c[v] trong [0, ub].
    Mỗi cạnh (u, v) với khoảng cách d chọn hướng bằng biến bool x:
        x     : c[v] - c[u] >= d
        not x : c[u] - c[v] >= d
    Hai nhánh này tương đương |c[u] - c[v]| >= d.
    Mục tiêu: minimize span = max_v c[v]."""

    def __init__(self, graph, ub, lb=0, *, time_limit=None, workers=8):
        super().__init__(graph, ub, lb)
        self.time_limit = time_limit
        self.workers = workers

    def _build_model(self):
        vertices = self.graph.get_vertices()
        edges = self.graph.get_edges()

        # Một cạnh có d > ub thì không thể thỏa trong [0, ub]
        if any(e.weight > self.ub for e in edges):
            return None, None

        model = cp_model.CpModel()
        color = {v.id: model.NewIntVar(1, self.ub, f"c_{v.id}") for v in vertices}
        span = model.NewIntVar(max(self.lb, 1), self.ub, "span")
        for v in vertices:
            model.Add(color[v.id] <= span)

        for e in edges:
            u, v, d = e.u, e.v, e.weight
            if d <= 0:
                continue
            x = model.NewBoolVar(f"x_{u.id}_{v.id}")
            model.Add(color[v.id] - color[u.id] >= d).OnlyEnforceIf(x)
            model.Add(color[u.id] - color[v.id] >= d).OnlyEnforceIf(x.Not())

        model.Minimize(span)
        return model, color

    def run(self) -> SolveResult:
        model, color = self._build_model()
        if model is None:
            return SolveResult(None, None)

        solver = cp_model.CpSolver()
        solver.parameters.num_workers = self.workers
        if self.time_limit is not None:
            solver.parameters.max_time_in_seconds = self.time_limit

        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return SolveResult(None, None)

        colors = {vid: solver.Value(var) for vid, var in color.items()}
        return SolveResult(max(colors.values()), colors,
                           proven_optimal=(status == cp_model.OPTIMAL))