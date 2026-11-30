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
        encoder = BCPEncoderFactory.create(self.encoder_name, BCPProblem(self.graph, k))
        clauses = (encoder.encode_vertex_constraint()
                   + encoder.encode_distance_constraint()
                   + encoder.encode_bound_constraint())
        with Solver(name=self.sat_solver_name, bootstrap_with=clauses) as solver:
            self.record_stats(solver, clauses)
            if not solver.solve():
                return None
            return encoder.decode_ends({l for l in solver.get_model() if l > 0})