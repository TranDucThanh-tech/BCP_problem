from pysat.solvers import Solver

from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory
from src.solvers.cnf.cnf_solver_factory import CnfSolverFactory
from src.solvers.cnf.iterative_bcp_solver import IterativeBCPSolver


@CnfSolverFactory.register("plain")
class PlainBCPSolver(IterativeBCPSolver):
    """Mỗi giá trị k encode và giải lại từ đầu với span = k."""

    def solve_with_span_at_most(self, k):
        if k < 1:
            return None
        self.encoder = BCPEncoderFactory.create(self.encoder_name, BCPProblem(self.graph, k))
        clauses = (self.encoder.encode_vertex_constraint()
                   + self.encoder.encode_distance_constraint()
                   + self.encoder.encode_bound_constraint())
        if self.use_symmetry_breaking:
            clauses.extend(self.encoder.encode_symmetry_breaking())
        with Solver(name=self.sat_solver_name, bootstrap_with=clauses) as solver:
            if not solver.solve():
                return None
            return self.encoder.decode_ends({l for l in solver.get_model() if l > 0})