from src.solvers.cnf.cnf_solver_factory import CnfSolverFactory
from src.solvers.family import SolverFamily, SolverFamilyFactory


@SolverFamilyFactory.register("cnf")
class CnfFamily(SolverFamily):
    @classmethod
    def add_arguments(cls, parser):
        g = parser.add_argument_group("cnf")
        g.add_argument("--encoder", default="sequential_counter")
        g.add_argument("--sat", default="cadical153", help="engine SAT của PySAT")
        g.add_argument("--symmetry-breaking", dest="symmetry_breaking", action="store_true",
                       default=True, help="Bật phá đối xứng (mặc định)")
        g.add_argument("--no-symmetry-breaking", dest="symmetry_breaking", action="store_false",
                       help="Tắt phá đối xứng")

    @classmethod
    def create(cls, strategy, graph, ub, lb, args):
        use_sb = getattr(args, "symmetry_breaking", True)
        config = getattr(args, "config", None)
        kwargs = {}
        if strategy == "phase2" and config is not None:
            kwargs["config"] = config
        return CnfSolverFactory.create(strategy, graph, ub, lb,
                                       encoder_name=args.encoder,
                                       sat_solver_name=args.sat,
                                       use_symmetry_breaking=use_sb,
                                       **kwargs)



    @classmethod
    def strategies(cls):
        return CnfSolverFactory.names()