from __future__ import annotations

import time
from typing import Callable
from src.search.base import SearchStrategy, SearchResult
from src.search.feasibility import FeasibilityChecker


class BinarySearchStrategy(SearchStrategy):
    """Binary Search optimization strategy over span range [lb, ub]."""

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
        current_lb = lb
        current_ub = ub
        proven_optimal = False

        if current_lb > current_ub:
            return SearchResult(
                best_span=best_span,
                best_colors=best_colors,
                proven_optimal=(best_span is not None),
                iterations=0,
                total_time=time.perf_counter() - start_time,
                check_history=[],
            )

        while current_lb <= current_ub:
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

            mid = (current_lb + current_ub) // 2
            iterations += 1

            check_start = time.perf_counter()
            res = checker.check(mid)
            check_duration = time.perf_counter() - check_start
            history.append((mid, res.status, check_duration))

            if res.is_sat and res.colors is not None:
                actual_span = res.span if res.span is not None else mid
                if best_span is None or actual_span <= best_span:
                    best_span = actual_span
                    best_colors = res.colors
                    if on_improve:
                        on_improve(best_span, best_colors)


                # Search lower range
                current_ub = actual_span - 1
            elif res.is_unsat:
                # Search upper range
                current_lb = mid + 1
            else:
                # Timeout or error during check
                break

        # If search completed without timeout/interruption and a solution was found,
        # it is proven optimal because current_lb reached best_span.
        if best_span is not None and current_lb >= best_span:
            proven_optimal = True

        return SearchResult(
            best_span=best_span,
            best_colors=best_colors,
            proven_optimal=proven_optimal,
            iterations=iterations,
            total_time=time.perf_counter() - start_time,
            check_history=history,
        )
