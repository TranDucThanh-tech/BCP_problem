"""Solver interfaces and shared solver infrastructure."""

from .bcp_solver import BCPSolver, SolveResult
from .family import SolverFamily, SolverFamilyFactory
from .registry import Registry

__all__ = [
    "BCPSolver",
    "Registry",
    "SolveResult",
    "SolverFamily",
    "SolverFamilyFactory",
]
