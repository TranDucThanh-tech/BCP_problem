from src.solvers.family import SolverFamily, SolverFamilyFactory
from src.solvers.mip.mip_solver_factory import MipSolverFactory


@SolverFamilyFactory.register("mip")
class MipFamily(SolverFamily):
    @classmethod
    def add_arguments(cls, parser):
        g = parser.add_argument_group("mip")
        g.add_argument("--mip-model", default="assignment",
                       help="mô hình MIP: assignment (ASS-I-B) hoặc bigm")

    @classmethod
    def create(cls, strategy, graph, ub, lb, args):
        # --time-limit và --workers là tham số chung của benchmark (dùng chung với họ cp).
        return MipSolverFactory.create(strategy, graph, ub, lb,
                                       mip_model=args.mip_model,
                                       time_limit=args.time_limit,
                                       workers=args.workers)

    @classmethod
    def strategies(cls):
        return MipSolverFactory.names()
