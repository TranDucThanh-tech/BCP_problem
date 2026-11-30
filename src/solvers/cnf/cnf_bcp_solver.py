from src.solvers.bcp_solver import BCPSolver


class CnfBCPSolver(BCPSolver):
    """Nhóm solver dùng encoder CNF."""

    def __init__(self, graph, ub: int, lb: int = 1, *,
                 encoder_name: str, sat_solver_name: str = "cadical153"):
        super().__init__(graph, ub, lb)
        self.encoder_name = encoder_name
        self.sat_solver_name = sat_solver_name
        self.stats = None            # {"vars": int, "clauses": int | None}

    def record_stats(self, sat_solver, clauses=None):
        """Ghi số biến/mệnh đề, giữ lần có số biến lớn nhất.
        Gọi trước solve() để nếu timeout vẫn có số liệu."""
        try:
            n_vars = sat_solver.nof_vars()
        except Exception:                          # noqa: BLE001
            n_vars = max((abs(l) for c in (clauses or ()) for l in c), default=0)

        if clauses is not None:
            n_clauses = len(clauses)
        else:
            try:
                n_clauses = sat_solver.nof_clauses()
            except Exception:                      # noqa: BLE001
                n_clauses = None

        if self.stats is None or n_vars >= self.stats["vars"]:
            self.stats = {"vars": n_vars, "clauses": n_clauses}