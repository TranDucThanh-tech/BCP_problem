import importlib.util
import random
from functools import lru_cache

import pytest
from src.bcp.bcp_problem import BCPProblem
from src.bcp.bcp_validator import BCPValidator
from src.experiments.benchmark import build_parser, default_time_limit, greedy_ub, lower_bound
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.solvers import SolverFamilyFactory
from src.solvers.mip.mip_backend import MipBackend
from src.solvers.mip.mip_formulation_factory import MipFormulationFactory
from src.solvers.mip.mip_solver_factory import MipSolverFactory
import src.solvers.mip
from tests.reference_bcp import find_optimal_span_bruteforce, make_triangle_graph, make_path_graph


def _requires(module: str):
    return pytest.mark.skipif(importlib.util.find_spec(module) is None,
                              reason=f"{module} is not installed")


ALL_BACKENDS = [
    pytest.param("gurobi", marks=_requires("gurobipy")),
    pytest.param("cplex", marks=_requires("cplex")),
]
ALL_MODELS = ["assignment", "bigm"]


class CountingBackend(MipBackend):
    """Only counts variables and constraints; needs no solver."""

    def __init__(self):
        self.num_variables = 0
        self.num_constraints = 0

    def add_var(self, name, lb, ub, kind):
        self.num_variables += 1
        return name

    def add_constraint(self, terms, sense, rhs):
        self.num_constraints += 1

    def minimize(self, terms):
        pass

    def solve(self, time_limit, workers):
        return "none"

    def get_value(self, var):
        return 0.0

    def delete(self):
        pass


def _count(mip_model: str, graph: Graph, span: int) -> CountingBackend:
    backend = CountingBackend()
    MipFormulationFactory.create(mip_model, BCPProblem(graph, span)).build(backend)
    return backend


def _solve(backend: str, mip_model: str, graph: Graph, ub: int, lb: int = 1):
    solver = MipSolverFactory.create(backend, graph, ub, lb, mip_model=mip_model, workers=1)
    return solver.run()


def _random_graph(seed: int, n: int = 5, p: float = 0.5, max_weight: int = 3) -> Graph:
    rng = random.Random(seed)
    g = Graph()
    for i in range(1, n + 1):
        g.add_vertex(Vertex(id=i))
    for u in range(1, n + 1):
        for v in range(u + 1, n + 1):
            if rng.random() < p:
                g.add_edge(u, v, rng.randint(1, max_weight))
    return g


@lru_cache(maxsize=None)
def _bruteforce_optimum(seed: int) -> int:
    return find_optimal_span_bruteforce(_random_graph(seed), max_search_span=20)


def test_assignment_model_size_matches_lemma_1():
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    h = 6
    backend = _count("assignment", g, h)

    # Lemma 1 (Faber et al., SAT 2024): H|V| + 1 variables and
    # (H + 1)|V| + sum_e [H(2d - 1) - (d^2 - d)] constraints
    n = len(g.get_vertices())
    weights = [e.weight for e in g.get_edges()]
    assert backend.num_variables == h * n + 1
    assert backend.num_constraints == (h + 1) * n + sum(h * (2 * d - 1) - (d * d - d) for d in weights)


def test_bigm_model_size():
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    backend = _count("bigm", g, 6)

    # One color per vertex + z + one direction bit per edge;
    # c_v <= z for every vertex plus two big-M constraints per edge
    assert backend.num_variables == 3 + 1 + 3
    assert backend.num_constraints == 3 + 2 * 3


@pytest.mark.parametrize("mip_model", ALL_MODELS)
def test_duplicate_edges_keep_max_weight(mip_model):
    g = Graph()
    g.add_vertex(Vertex(id=1))
    g.add_vertex(Vertex(id=2))
    g.add_edge(1, 2, 1)
    g.add_edge(2, 1, 3)
    g.add_edge(1, 2, 0)  # Weight 0 is always satisfied

    single = Graph()
    single.add_vertex(Vertex(id=1))
    single.add_vertex(Vertex(id=2))
    single.add_edge(1, 2, 3)

    # Parallel edges are merged into the heaviest one, so both graphs give the same model
    merged, expected = _count(mip_model, g, 6), _count(mip_model, single, 6)
    assert merged.num_variables == expected.num_variables
    assert merged.num_constraints == expected.num_constraints


@pytest.mark.parametrize("backend", ALL_BACKENDS)
@pytest.mark.parametrize("mip_model", ALL_MODELS)
def test_triangle_optimality(backend, mip_model):
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    # Triangle w=(1,2,3) has optimal span 4
    res = _solve(backend, mip_model, g, ub=6)

    assert res.span == 4
    assert res.proven_optimal is True
    assert res.ends is not None
    assert BCPValidator.is_valid(g, res.ends, max_span=4) is True


@pytest.mark.parametrize("backend", ALL_BACKENDS)
@pytest.mark.parametrize("mip_model", ALL_MODELS)
def test_path_optimality(backend, mip_model):
    g = make_path_graph(4, weight=2)
    # Alternating colors 1, 3, 1, 3 give the optimal span 3
    res = _solve(backend, mip_model, g, ub=8)

    assert res.span == 3
    assert res.proven_optimal is True
    assert res.ends is not None
    assert BCPValidator.is_valid(g, res.ends, max_span=3) is True


@pytest.mark.parametrize("backend", ALL_BACKENDS)
@pytest.mark.parametrize("mip_model", ALL_MODELS)
def test_ub_below_optimum_has_no_solution(backend, mip_model):
    g = make_triangle_graph(w1=1, w2=1, w3=1)
    # Unit-weight triangle needs 3 colors. UB = 2 is infeasible, and every weight is
    # below UB, so the MIP solver itself must prove it.
    res = _solve(backend, mip_model, g, ub=2)

    assert res.span is None
    assert res.proven_optimal is False


@pytest.mark.parametrize("backend", ["gurobi", "cplex"])
def test_edge_weight_at_least_ub_returns_early(backend):
    g = make_triangle_graph(w1=1, w2=2, w3=3)
    # Weight 3 needs |c_u - c_v| >= 3, impossible within [1, 3]; no solver is started
    res = _solve(backend, "assignment", g, ub=3)

    assert res.span is None
    assert res.proven_optimal is False


@pytest.mark.parametrize("backend", ["gurobi", "cplex"])
def test_empty_graph(backend):
    res = _solve(backend, "assignment", Graph(), ub=1)

    assert res.span == 0
    assert res.ends == {}
    assert res.proven_optimal is True


def test_default_time_limit_stops_before_timeout():
    # Leave at most 10 seconds for the solver to return its best solution
    assert default_time_limit(3600) == 3590
    assert default_time_limit(60) == 54
    assert default_time_limit(5) == 4.5


@pytest.mark.parametrize("backend", ALL_BACKENDS)
@pytest.mark.parametrize("mip_model", ALL_MODELS)
@pytest.mark.parametrize("seed", range(6))
def test_random_graphs_match_bruteforce(backend, mip_model, seed):
    g = _random_graph(seed)
    expected = _bruteforce_optimum(seed)
    res = _solve(backend, mip_model, g, ub=greedy_ub(g), lb=lower_bound(g))

    assert res.span == expected
    assert res.proven_optimal is True
    assert res.ends is not None
    assert BCPValidator.is_valid(g, res.ends, max_span=expected) is True


@pytest.mark.parametrize("backend", ALL_BACKENDS)
def test_mip_family_reads_benchmark_arguments(backend):
    args = build_parser().parse_args(["--mip-model", "bigm", "--workers", "1", "--time-limit", "30"])
    g = make_path_graph(4, weight=2)
    solver = SolverFamilyFactory.create("mip", backend, g, 8, 1, args)

    assert solver.mip_model == "bigm"
    assert solver.workers == 1
    assert solver.time_limit == 30.0
    assert solver.run().span == 3
