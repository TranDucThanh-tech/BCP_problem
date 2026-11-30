from __future__ import annotations

import time
from typing import Callable
from src.search.base import SearchStrategy, SearchResult
from src.search.feasibility import FeasibilityChecker


class BottomUpSearchStrategy(SearchStrategy):
    """Bottom-Up linear search strategy starting from lower bound LB upwards to UB.

    The first feasible span K encountered is immediately proven optimal!
    """

    def search(
        self,
        checker: FeasibilityChecker,
        lb: int,
        ub: int,
        initial_solution: dict[int, int] | None = None,
        time_limit: float | None = None,
        on_improve: Callable[[int, dict[int, int]], None] | None = None,
    ) -> SearchResult:
        start_time = time.perf_counter()

        best_colors = dict(initial_solution) if initial_solution else None
        best_span = max(best_colors.values()) if best_colors else None
        history: list[tuple[int, str, float]] = []
        iterations = 0
        proven_optimal = False

        k = lb
        effective_ub = ub if best_span is None else min(ub, best_span)

        while k <= effective_ub:
            if time_limit is not None and (time.perf_counter() - start_time) >= time_limit:
                return SearchResult(
                    best_span=best_span,
                    best_colors=best_colors,
                    proven_optimal=False,
                    iterations=iterations,
                    total_time=time.perf_counter() - start_time,
                    check_history=history,
                    status="TIMEOUT",
                )

            iterations += 1
            check_start = time.perf_counter()
            res = checker.check(k)
            check_duration = time.perf_counter() - check_start
            history.append((k, res.status, check_duration))

            if res.is_sat and res.colors is not None:
                best_span = res.span if res.span is not None else k
                best_colors = res.colors
                proven_optimal = True
                if on_improve:
                    on_improve(best_span, best_colors)
                break
            elif res.is_unsat:
                k += 1
            else:
                break

        return SearchResult(
            best_span=best_span,
            best_colors=best_colors,
            proven_optimal=proven_optimal,
            iterations=iterations,
            total_time=time.perf_counter() - start_time,
            check_history=history,
        )
