from __future__ import annotations

import time
from typing import Any
from src.solvers.bcp_solver import SolveResult
from src.solvers.cnf.cnf_bcp_solver import CnfBCPSolver
from src.solvers.cnf.cnf_solver_factory import CnfSolverFactory
from src.config.config import BCPConfig, load_config
from src.preprocessing.preprocessor import StaticPreprocessor
from src.bounds.clique import compute_combined_lower_bound
from src.bounds.initial_solution import InitialSolutionManager
from src.search.feasibility import FeasibilityChecker
from src.search.binary_search import BinarySearchStrategy
from src.search.bottom_up import BottomUpSearchStrategy
from src.search.galloping import GallopingSearchStrategy
from src.bcp.bcp_validator import BCPValidator


@CnfSolverFactory.register("phase2")
class Phase2BCPSolver(CnfBCPSolver):
    """Integrated Phase 2 SAT-based Bandwidth Coloring Problem Solver.

    Pipeline:
    Static Preprocessing -> Clique LB & Greedy/Local Search UB -> Feasibility-guided Search -> Solution Reconstruction & Validation.
    """

    def __init__(
        self,
        graph,
        ub: int,
        lb: int = 1,
        *,
        encoder_name: str = "order_2",
        sat_solver_name: str = "cadical153",
        use_symmetry_breaking: bool = True,
        config: BCPConfig | dict[str, Any] | None = None,
    ):
        super().__init__(
            graph,
            ub,
            lb,
            encoder_name=encoder_name,
            sat_solver_name=sat_solver_name,
            use_symmetry_breaking=use_symmetry_breaking,
        )

        if config is None:
            self.config = load_config("configs/bcp.yaml")
        elif isinstance(config, str):
            self.config = load_config(config)
        elif isinstance(config, dict):
            self.config = load_config(overrides=config)
        elif isinstance(config, BCPConfig):
            self.config = config
        else:
            raise TypeError(f"Invalid config type: {type(config)}")


        # Override solver parameters with explicitly passed CLI/factory arguments
        self.config.solver.encoder = encoder_name
        self.config.solver.sat_solver = sat_solver_name
        self.config.solver.symmetry_breaking = use_symmetry_breaking

        self._last_vars: int | None = None
        self._last_clauses: int | None = None

    def num_variables(self) -> int | None:
        return self._last_vars

    def num_clauses(self) -> int | None:
        return self._last_clauses

    def number_of_variables(self) -> int | None:
        return self.num_variables()

    def number_of_clauses(self) -> int | None:
        return self.num_clauses()

    def run(self) -> SolveResult:
        start_time = time.perf_counter()
        vertices = self.graph.get_vertices()

        if not vertices:
            return SolveResult(
                span=0,
                ends={},
                proven_optimal=True,
                status="optimal",
                statistics={"total_time": time.perf_counter() - start_time},
            )

        # ------------------------------------------------------------------ Stage 1: Preprocessing
        prep_time_start = time.perf_counter()
        use_prep = (
            self.config.preprocessing.enabled
            and (
                self.config.preprocessing.static.remove_isolated_vertices
                or self.config.preprocessing.static.connected_components
            )
        )

        if use_prep:
            static_res = StaticPreprocessor.preprocess(self.graph)
            isolated_vertices = static_res.isolated_vertices
            components = static_res.components
        else:
            static_res = None
            isolated_vertices = []
            components = [self.graph]

        prep_time = time.perf_counter() - prep_time_start

        # If graph consisted only of isolated vertices
        if not components and isolated_vertices:
            coloring = {vid: 1 for vid in isolated_vertices}
            return SolveResult(
                span=1,
                ends=coloring,
                proven_optimal=True,
                status="optimal",
                statistics={"preprocessing_time": prep_time, "total_time": time.perf_counter() - start_time},
            )

        # ------------------------------------------------------------------ Stage 2: Solve each component
        comp_solutions: list[dict[int, int]] = []
        all_optimal = True
        total_iterations = 0
        total_checks = 0

        # Helper callback to bubble improvements up to benchmark harness
        def make_component_on_improve(comp_idx: int):
            def comp_callback(comp_span: int, comp_ends: dict[int, int]):
                on_improve = getattr(self, "on_improve", None)
                if on_improve:
                    # Construct intermediate full coloring
                    current_comp_solutions = list(comp_solutions)
                    if comp_idx < len(current_comp_solutions):
                        current_comp_solutions[comp_idx] = comp_ends
                    else:
                        current_comp_solutions.append(comp_ends)
                    temp_full = StaticPreprocessor.reconstruct_solution(
                        isolated_vertices, current_comp_solutions, self.graph
                    )
                    temp_span = max(temp_full.values()) if temp_full else comp_span
                    on_improve(temp_span, temp_full)
            return comp_callback

        for comp_idx, comp_graph in enumerate(components):
            # 2.1 Lower Bound
            if self.config.bounds.lower_bound.clique.enabled:
                comp_lb, _ = compute_combined_lower_bound(comp_graph)
            else:
                comp_lb = max((e.weight for e in comp_graph.get_edges()), default=0) + 1
            comp_lb = max(comp_lb, self.lb)

            # 2.2 Upper Bound & Initial Solution
            candidate_strats: list[str] = []
            if self.config.bounds.upper_bound.greedy.enabled:
                candidate_strats.extend(self.config.bounds.upper_bound.greedy.orderings)
            if self.config.bounds.upper_bound.bcp_specific_greedy.enabled:
                candidate_strats.extend(self.config.bounds.upper_bound.bcp_specific_greedy.strategies)
            if not candidate_strats:
                candidate_strats = ["degree_desc"]

            init_res = InitialSolutionManager.compute(
                comp_graph,
                strategies=candidate_strats,
                use_local_search=self.config.bounds.upper_bound.local_search.enabled,
                local_search_time_limit=self.config.bounds.upper_bound.local_search.time_limit_seconds,
                local_search_max_iterations=self.config.bounds.upper_bound.local_search.max_iterations,
            )

            comp_ub = min(self.ub, init_res.best_span) if init_res.best_span > 0 else self.ub
            comp_init_sol = init_res.best_colors if init_res.best_colors else None

            # 2.3 Feasibility Checker
            checker = FeasibilityChecker(
                comp_graph,
                encoder_name=self.config.solver.encoder,
                sat_solver_name=self.config.solver.sat_solver,
                use_symmetry_breaking=self.config.solver.symmetry_breaking,
                use_k_preprocessing=(
                    self.config.preprocessing.enabled
                    and self.config.preprocessing.k_dependent.feasibility_checks
                ),
                use_domain_reduction=self.config.variable_reduction.enabled,
            )

            # 2.4 Search Strategy Selection
            strat_name = self.config.search.strategy.lower()
            if strat_name == "binary":
                searcher = BinarySearchStrategy()
            elif strat_name == "bottom_up" or strat_name == "linear":
                searcher = BottomUpSearchStrategy()
            elif strat_name == "galloping":
                searcher = GallopingSearchStrategy()
            else:
                searcher = BinarySearchStrategy()

            search_res = searcher.search(
                checker=checker,
                lb=comp_lb,
                ub=comp_ub,
                initial_solution=comp_init_sol,
                time_limit=self.config.solver.timeout_seconds,
                on_improve=make_component_on_improve(comp_idx),
            )

            if checker.last_vars is not None:
                self._last_vars = max(self._last_vars or 0, checker.last_vars)
            if checker.last_clauses is not None:
                self._last_clauses = max(self._last_clauses or 0, checker.last_clauses)


            total_iterations += search_res.iterations
            total_checks += len(search_res.check_history)
            if not search_res.proven_optimal:
                all_optimal = False

            if search_res.best_colors is not None:
                comp_solutions.append(search_res.best_colors)
            elif comp_init_sol is not None:
                comp_solutions.append(comp_init_sol)
            else:
                # Infeasible or failure to find solution for component
                return SolveResult(
                    span=None,
                    ends=None,
                    proven_optimal=False,
                    status="INFEASIBLE",
                    statistics={"total_time": time.perf_counter() - start_time},
                )

        # ------------------------------------------------------------------ Stage 3: Reconstruct & Validate
        full_colors = StaticPreprocessor.reconstruct_solution(
            isolated_vertices, comp_solutions, self.graph
        )
        final_span = max(full_colors.values()) if full_colors else 0
        is_valid = BCPValidator.is_valid(self.graph, full_colors, max_span=final_span)

        if not is_valid:
            return SolveResult(
                span=final_span,
                ends=full_colors,
                proven_optimal=False,
                status="INVALID",
                statistics={"total_time": time.perf_counter() - start_time},
            )

        elapsed = time.perf_counter() - start_time
        status = "optimal" if all_optimal else "valid"

        stats = {
            "preprocessing_time": prep_time,
            "total_time": elapsed,
            "total_iterations": total_iterations,
            "total_feasibility_checks": total_checks,
            "component_count": len(components),
            "isolated_vertices": len(isolated_vertices),
            "proven_optimal": all_optimal,
        }

        return SolveResult(
            span=final_span,
            ends=full_colors,
            proven_optimal=all_optimal,
            status=status,
            statistics=stats,
        )
