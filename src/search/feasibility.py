from __future__ import annotations

import time
from typing import Any
from src.graph.graph import Graph
from src.bcp.bcp_problem import BCPProblem
from src.bcp.bcp_validator import BCPValidator
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory
from src.preprocessing.preprocessor import KDependentPreprocessor
from src.reduction.domain import DomainManager
from src.solvers.cnf.sat_backend import PySATBackend
from src.search.base import FeasibilityResult


class FeasibilityChecker:
    """Unified SAT-based feasibility checker for a target span K."""

    def __init__(
        self,
        graph: Graph,
        encoder_name: str = "sequential_counter",
        sat_solver_name: str = "cadical153",
        use_symmetry_breaking: bool = True,
        use_k_preprocessing: bool = True,
        use_domain_reduction: bool = True,
    ):
        self.graph = graph
        self.encoder_name = encoder_name
        self.sat_solver_name = sat_solver_name
        self.use_symmetry_breaking = use_symmetry_breaking
        self.use_k_preprocessing = use_k_preprocessing
        self.use_domain_reduction = use_domain_reduction
        self.last_vars: int | None = None
        self.last_clauses: int | None = None


    def check(self, k: int) -> FeasibilityResult:
        """Check whether the graph can be colored with span <= k."""
        start_time = time.perf_counter()

        # Handle empty graph
        if self.graph.get_vertex_count() == 0:
            return FeasibilityResult(
                status="SAT",
                span=0,
                colors={},
                time_taken=time.perf_counter() - start_time,
                metadata={"reason": "empty_graph"},
            )

        if k < 1:
            return FeasibilityResult(
                status="UNSAT",
                span=None,
                colors=None,
                time_taken=time.perf_counter() - start_time,
                metadata={"reason": f"span_too_small (K={k})"},
            )

        # 1. Target-span (K) dependent preprocessing
        if self.use_k_preprocessing:
            k_prep = KDependentPreprocessor.preprocess_k(self.graph, k)
            if not k_prep.is_feasible:
                return FeasibilityResult(
                    status="UNSAT",
                    span=None,
                    colors=None,
                    time_taken=time.perf_counter() - start_time,
                    metadata={"reason": k_prep.reason, "filtered_by_preprocessor": True},
                )

        # 2. Encode BCP problem
        bcp_problem = BCPProblem(self.graph, k)
        encoder = BCPEncoderFactory.create(self.encoder_name, bcp_problem)

        clauses = (
            encoder.encode_vertex_constraint()
            + encoder.encode_distance_constraint()
            + encoder.encode_bound_constraint()
        )

        if self.use_symmetry_breaking:
            clauses.extend(encoder.encode_symmetry_breaking())

        # 3. Domain reduction unit clauses
        if self.use_domain_reduction:
            dm = DomainManager(self.graph, k)
            unit_clauses = dm.get_unit_reduction_clauses(encoder)
            clauses.extend(unit_clauses)

        self.last_vars = encoder.num_variables()
        self.last_clauses = len(clauses)

        # 4. Solve via SAT backend

        backend = PySATBackend(solver_name=self.sat_solver_name, bootstrap_with=clauses)
        try:
            sat_result = backend.solve()
            solve_time = time.perf_counter() - start_time
            stats = backend.get_statistics()

            if not sat_result:
                return FeasibilityResult(
                    status="UNSAT",
                    span=None,
                    colors=None,
                    time_taken=solve_time,
                    solver_stats=stats,
                    metadata={"clauses": len(clauses), "variables": encoder.num_variables()},
                )

            # SAT: decode model
            raw_model = backend.get_model()
            if raw_model is None:
                return FeasibilityResult(
                    status="UNSAT",
                    span=None,
                    colors=None,
                    time_taken=solve_time,
                    solver_stats=stats,
                )

            model_set = {lit for lit in raw_model if lit > 0}
            decoded_colors = encoder.decode_ends(model_set)

            # Validate solution
            span = max(decoded_colors.values()) if decoded_colors else 0
            is_valid = BCPValidator.is_valid(self.graph, decoded_colors, max_span=k)
            if not is_valid:
                return FeasibilityResult(
                    status="ERROR",
                    span=None,
                    colors=None,
                    time_taken=solve_time,
                    solver_stats=stats,
                    metadata={"error": "Decoded solution failed BCP validation"},
                )

            return FeasibilityResult(
                status="SAT",
                span=span,
                colors=decoded_colors,
                time_taken=solve_time,
                solver_stats=stats,
                metadata={"clauses": len(clauses), "variables": encoder.num_variables()},
            )
        finally:
            backend.delete()
