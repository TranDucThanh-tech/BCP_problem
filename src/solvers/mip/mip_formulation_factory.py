from src.bcp.bcp_problem import BCPProblem
from src.solvers.registry import Registry


class MipFormulationFactory(Registry):
    @classmethod
    def create(cls, name: str, bcp_problem: BCPProblem, lb: int = 1):
        return cls.get(name)(bcp_problem, lb)
