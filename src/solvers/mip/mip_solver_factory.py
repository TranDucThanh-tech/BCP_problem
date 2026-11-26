from src.solvers.registry import Registry


class MipSolverFactory(Registry):
    @classmethod
    def create(cls, strategy: str, graph, ub: int, lb: int, *,
               mip_model: str = "assignment", time_limit=None, workers: int = 8):
        return cls.get(strategy)(graph, ub, lb, mip_model=mip_model,
                                 time_limit=time_limit, workers=workers)
