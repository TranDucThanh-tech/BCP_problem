from pysat.solvers import Solver

from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory
from src.solvers.cnf.cnf_solver_factory import CnfSolverFactory
from src.solvers.cnf.iterative_bcp_solver import IterativeBCMSolver


@CnfSolverFactory.register("incremental")
class IncrementalBCPSolver(IterativeBCMSolver):
    def prepare(self):
        self.encoder = BCPEncoderFactory.create(
            self.encoder_name, BCPProblem(self.graph, self.ub))
        clauses = self.encoder.encode_vertex_constraint() + \
                  self.encoder.encode_distance_constraint() + \
                  self.encoder.encode_bound_constraint()
        self.solver = Solver(name=self.sat_solver_name, bootstrap_with=clauses)

    def solve_with_span_at_most(self, k):
        assumptions = self.encoder.span_assumptions(k)
        if assumptions is None:
            return None
        if not assumptions:  # empty assumptions - treat as no assumptions
            if not self.solver.solve():
                return None
        else:
            if not self.solver.solve(assumptions=assumptions):
                return None
        model = self.solver.get_model()
        if model is None:
            return None
        return self.encoder.decode_ends({l for l in model if l > 0})

    def close(self):
        solver = getattr(self, "solver", None)
        if solver is not None:
            solver.delete()
