from src.solvers.cp.cp_solver_factory import CpSolverFactory
from src.solvers.family import SolverFamily, SolverFamilyFactory


@SolverFamilyFactory.register("cp")
class CpFamily(SolverFamily):
    @classmethod
    def create(cls, strategy, graph, ub, lb, args):
        # --time-limit và --workers là tham số chung của benchmark (dùng chung với họ mip).
        return CpSolverFactory.create(strategy, graph, ub, lb,
                                      time_limit=args.time_limit,
                                      workers=args.workers)

    @classmethod
    def strategies(cls):
        return CpSolverFactory.names()