from __future__ import annotations

from typing import Any
from src.graph.graph import Graph
from src.preprocessing.preprocessor import KDependentPreprocessor, KPreprocessResult


class DomainManager:
    """Manages color domains D(v) subset {1, ..., K} for each vertex v

    and generates unit domain reduction clauses for SAT encodings.
    """

    def __init__(self, graph: Graph, k: int):
        self.graph = graph
        self.k = k
        self._prep_result: KPreprocessResult = KDependentPreprocessor.preprocess_k(graph, k)

    @property
    def is_feasible(self) -> bool:
        return self._prep_result.is_feasible

    @property
    def reason(self) -> str:
        return self._prep_result.reason

    @property
    def reduction_ratio(self) -> float:
        return self._prep_result.reduction_ratio

    def get_domain(self, vertex_id: int) -> set[int]:
        return self._prep_result.domains.get(vertex_id, set())

    def is_in_domain(self, vertex_id: int, color: int) -> bool:
        return color in self.get_domain(vertex_id)

    def total_domain_size(self) -> int:
        return sum(len(d) for d in self._prep_result.domains.values())

    def original_domain_size(self) -> int:
        return self.graph.get_vertex_count() * self.k

    def get_unit_reduction_clauses(self, encoder: Any) -> list[list[int]]:
        """Generate unit clauses [-X_{v, c}] for all c in {1..K} that are forbidden."""
        if not hasattr(encoder, "supports_domain_reduction") or not encoder.supports_domain_reduction:
            return []

        clauses: list[list[int]] = []
        for vid, domain in self._prep_result.domains.items():
            forbidden = set(range(1, self.k + 1)) - domain
            for c in sorted(forbidden):
                # Variable key for X_{v, c}
                var = encoder.get_var(("X", vid, c))
                clauses.append([-var])
        return clauses
