from src.solvers.bcp_solver import BCPSolver


class CnfBCPSolver(BCPSolver):
    """Group of solvers using CNF encodings."""

    def __init__(self, graph, ub: int, lb: int = 1, *,
                 encoder_name: str, sat_solver_name: str = "cadical153"):
        super().__init__(graph, ub, lb)
        self.encoder_name = encoder_name
        self.sat_solver_name = sat_solver_name
