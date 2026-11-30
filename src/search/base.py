from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class FeasibilityResult:
    status: str  # "SAT", "UNSAT", "TIMEOUT", "ERROR"
    span: int | None
    colors: dict[int, int] | None
    time_taken: float
    solver_stats: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_sat(self) -> bool:
        return self.status == "SAT"

    @property
    def is_unsat(self) -> bool:
        return self.status == "UNSAT"


@dataclass(frozen=True)
class SearchResult:
    best_span: int | None
    best_colors: dict[int, int] | None
    proven_optimal: bool
    iterations: int
    total_time: float
    check_history: list[tuple[int, str, float]] = field(default_factory=list)  # (K, status, elapsed)
    status: str = "COMPLETED"


class SearchStrategy(ABC):
    """Abstract base class for span optimization search strategies."""

    @abstractmethod
    def search(
        self,
        checker: Any,
        lb: int,
        ub: int,
        initial_solution: dict[int, int] | None = None,
        time_limit: float | None = None,
        on_improve: Callable[[int, dict[int, int]], None] | None = None,
    ) -> SearchResult:
        """Run search to find optimal span K in [lb, ub]."""
        pass
