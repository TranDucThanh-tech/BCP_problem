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
        # --time-limit và --workers do họ cp khai báo (argparse không cho khai báo trùng tên);
        # dùng chung để một bộ tham số áp dụng cho mọi solver không phải SAT.
        return MipSolverFactory.create(strategy, graph, ub, lb,
                                       mip_model=args.mip_model,
                                       time_limit=getattr(args, "time_limit", None),
                                       workers=getattr(args, "workers", 8))

    @classmethod
    def strategies(cls):
        return MipSolverFactory.names()
