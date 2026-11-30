from src.solvers.bcp_solver import BCPSolver


class CnfBCPSolver(BCPSolver):
    """Nhóm solver dùng encoder CNF."""

    def __init__(self, graph, ub: int, lb: int = 1, *,
                 encoder_name: str, sat_solver_name: str = "cadical153",
                 use_symmetry_breaking: bool = True, **kwargs):
        super().__init__(graph, ub, lb)
        self.encoder_name = encoder_name
        self.sat_solver_name = sat_solver_name
        self.use_symmetry_breaking = use_symmetry_breaking
