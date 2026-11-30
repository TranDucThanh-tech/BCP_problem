from __future__ import annotations

import time
from typing import Callable
from src.search.base import SearchStrategy, SearchResult
from src.search.feasibility import FeasibilityChecker
from src.search.binary_search import BinarySearchStrategy


class GallopingSearchStrategy(SearchStrategy):
    """Galloping / Exponential search strategy:

    Expands K exponentially from LB (LB, LB+1, LB+2, LB+4, LB+8, ...) until feasible,
    then executes binary search within the bounded bracket [K_prev + 1, K_sat].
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
        best_span = ub if best_colors is not None else None
        history: list[tuple[int, str, float]] = []
        iterations = 0
        proven_optimal = False

        effective_ub = ub if best_span is None else best_span

        # Step 1: Check LB directly
        iterations += 1
        check_start = time.perf_counter()
        res_lb = checker.check(lb)
        history.append((lb, res_lb.status, time.perf_counter() - check_start))

        if res_lb.is_sat and res_lb.colors is not None:
            best_span = res_lb.span if res_lb.span is not None else lb
            best_colors = res_lb.colors
            if on_improve:
                on_improve(best_span, best_colors)
            return SearchResult(
                best_span=best_span,
                best_colors=best_colors,
                proven_optimal=True,
                iterations=iterations,
                total_time=time.perf_counter() - start_time,
                check_history=history,
            )

        if not res_lb.is_unsat:
            # Timeout or error on LB check
            return SearchResult(
                best_span=best_span,
                best_colors=best_colors,
                proven_optimal=False,
                iterations=iterations,
                total_time=time.perf_counter() - start_time,
                check_history=history,
                status=res_lb.status,
            )

        # Step 2: Exponential expansion
        prev_k = lb
        step = 1
        bracket_lb = lb + 1
        bracket_ub = effective_ub

        while True:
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

            curr_k = min(lb + step, effective_ub)
            if curr_k <= prev_k:
                break

            iterations += 1
            check_start = time.perf_counter()
            res = checker.check(curr_k)
            check_duration = time.perf_counter() - check_start
            history.append((curr_k, res.status, check_duration))

            if res.is_sat and res.colors is not None:
                actual_span = res.span if res.span is not None else curr_k
                if best_span is None or actual_span < best_span:
                    best_span = actual_span
                    best_colors = res.colors
                    if on_improve:
                        on_improve(best_span, best_colors)

                bracket_lb = prev_k + 1
                bracket_ub = actual_span - 1
                break
            elif res.is_unsat:
                prev_k = curr_k
                step *= 2
                if curr_k >= effective_ub:
                    # All values up to effective_ub were UNSAT; effective_ub (if feasible) is optimal
                    bracket_lb = effective_ub
                    bracket_ub = effective_ub - 1
                    break
            else:
                return SearchResult(
                    best_span=best_span,
                    best_colors=best_colors,
                    proven_optimal=False,
                    iterations=iterations,
                    total_time=time.perf_counter() - start_time,
                    check_history=history,
                    status=res.status,
                )

        # Step 3: Binary search in the bracket [bracket_lb, bracket_ub]
        if bracket_lb <= bracket_ub:
            remaining_time = (time_limit - (time.perf_counter() - start_time)) if time_limit is not None else None
            bin_strategy = BinarySearchStrategy()
            bin_result = bin_strategy.search(
                checker=checker,
                lb=bracket_lb,
                ub=bracket_ub,
                initial_solution=best_colors,
                time_limit=remaining_time,
                on_improve=on_improve,
            )
            iterations += bin_result.iterations
            history.extend(bin_result.check_history)
            if bin_result.best_span is not None:
                best_span = bin_result.best_span
                best_colors = bin_result.best_colors
            proven_optimal = bin_result.proven_optimal
        elif best_span is not None and prev_k == best_span - 1:
            proven_optimal = True

        return SearchResult(
            best_span=best_span,
            best_colors=best_colors,
            proven_optimal=proven_optimal,
            iterations=iterations,
            total_time=time.perf_counter() - start_time,
            check_history=history,
        )
