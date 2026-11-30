from __future__ import annotations

import time
from dataclasses import dataclass
from src.graph.graph import Graph
from src.bcp.bcp_validator import BCPValidator
from src.bounds.greedy import BCPGreedyColorer, GreedyResult
from src.bounds.local_search import BCPLocalSearchColorer, LocalSearchResult


@dataclass(frozen=True)
class InitialSolutionResult:
    best_colors: dict[int, int]
    best_span: int
    best_strategy: str
    greedy_results: list[GreedyResult]
    local_search_result: LocalSearchResult | None
    total_time: float
    is_valid: bool


class InitialSolutionManager:
    """Orchestrates greedy heuristics and local search to find a tight upper bound

    and high-quality initial solution for the Bandwidth Coloring Problem.
    """

    DEFAULT_STRATEGIES = [
        "degree_desc",
        "max_incident_weight_desc",
        "weighted_degree_desc",
        "bcp_domain_size",
    ]

    @classmethod
    def compute(
        cls,
        graph: Graph,
        strategies: list[str] | None = None,
        use_local_search: bool = True,
        local_search_time_limit: float = 5.0,
        local_search_max_iterations: int = 1000,
    ) -> InitialSolutionResult:
        """Run enabled greedy heuristics, select best, and optionally refine with local search."""
        start_time = time.perf_counter()
        vertices = graph.get_vertices()

        if not vertices:
            return InitialSolutionResult(
                best_colors={},
                best_span=0,
                best_strategy="none",
                greedy_results=[],
                local_search_result=None,
                total_time=time.perf_counter() - start_time,
                is_valid=True,
            )

        strats = strategies if strategies is not None else cls.DEFAULT_STRATEGIES
        if not strats:
            strats = ["degree_desc"]

        greedy_results: list[GreedyResult] = []
        best_greedy: GreedyResult | None = None

        for s in strats:
            res = BCPGreedyColorer.color(graph, strategy=s)
            greedy_results.append(res)
            if best_greedy is None or res.span < best_greedy.span:
                best_greedy = res

        assert best_greedy is not None
        best_colors = best_greedy.colors
        best_span = best_greedy.span
        best_strat = best_greedy.strategy_name

        local_res: LocalSearchResult | None = None
        if use_local_search and best_span > 1:
            local_res = BCPLocalSearchColorer.improve(
                graph,
                initial_colors=best_colors,
                max_iterations=local_search_max_iterations,
                time_limit_seconds=local_search_time_limit,
            )
            if local_res.is_valid and local_res.span <= best_span:
                best_colors = local_res.colors
                best_span = local_res.span
                best_strat = f"{best_strat}+local_search"

        elapsed = time.perf_counter() - start_time
        is_valid = BCPValidator.is_valid(graph, best_colors, max_span=best_span)

        return InitialSolutionResult(
            best_colors=best_colors,
            best_span=best_span,
            best_strategy=best_strat,
            greedy_results=greedy_results,
            local_search_result=local_res,
            total_time=elapsed,
            is_valid=is_valid,
        )
