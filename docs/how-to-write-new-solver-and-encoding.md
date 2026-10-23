# How to write a new solver or a new encoding (BCP/SAT core)

This document is based strictly on the current checked-in codebase. Treat the source as authoritative.

## Project layout relevant here
- Problem/graph: `src/bcp/bcp_problem.py`, `src/graph/graph.py`, `src/graph/vertex.py`, `src/graph/edge.py`
- BCP encoding base/factory: `src/encoders/bcp_problem/bcp_encoder.py`, `src/encoders/bcp_problem/bcp_encoder_factory.py`
- Cardinality encodings: `src/encoders/cardinality/cardinality_encoder.py`, `src/encoders/cardinality/order_encoder.py`, `src/encoders/cardinality/pairwise_encoder.py`, `src/encoders/cardinality/sequential_counter_encoder.py`
- Solver contracts/factories/registry: `src/solvers/bcp_solver.py`, `src/solvers/registry.py`, `src/solvers/family.py`
- CNF hierarchy: `src/solvers/cnf/cnf_bcp_solver.py`, `src/solvers/cnf/cnf_family.py`, `src/solvers/cnf/cnf_solver_factory.py`, `src/solvers/cnf/iterative_bcp_solver.py`, `src/solvers/cnf/incremental_bcp_solver.py`
- Variables: `src/variables/variable.py`, `src/variables/variable_manager.py`
- Validator: `src/bcp/bcp_validator.py` (currently empty)

Current blockers to be aware of (do not ignore): BCP encoder impl files and `bcp_validator.py` are empty; `cnf_bcp_solver.py` references `BCMSolver` (vs `BCPSolver`); `incremental_bcp_solver.py` references `BCMEncoderFactory` (vs `BCPEncoderFactory`); `graph/vertex.py` currently contains `Graph` code and circular-import issues (Vertex not defined there as expected); PySAT may be imported but not declared.

## Core contracts

### `BCPProblem`
```python
class BCPProblem:
    def __init__(self, graph, span): ...
    def get_graph(self): ...
    def get_span(self): ...
```
Treat `graph` as the graph instance and `span` as the problem span value.

### `BCPSolver` / `SolveResult`
```python
@dataclass
class SolveResult:
    span: int | None                 # None if no solution
    ends: dict[int, int] | None      # end color/value per vertex id
    proven_optimal: bool = False

class BCPSolver(ABC):
    def __init__(self, graph, ub: int, lb: int = 1): ...
    @abstractmethod
    def run(self) -> SolveResult: ...
```
Every solver must return `SolveResult` with correct semantics for `span/ends/proven_optimal`.

### CNF representation
Encoders return clauses as `list[list[int]]`:
- positive int = SAT variable, negative = negation
- inner list = disjunction (clause)
- `[]` = unsat clause
- `[]` list = no constraints

Use `VariableManager` (one per encoder instance) via `vm.get_var(key)` to allocate stable positive SAT IDs. Keys must be hashable and unambiguous (e.g. tuples like `("end", vertex_id, c)`).

## Writing a new BCP encoding

Location: `src/encoders/bcp_problem/`  
Base: `BCPEncoder` (`src/encoders/bcp_problem/bcp_encoder.py`)

Required methods:
1. `encode_vertex_constraint(self) -> list[list[int]]` — per-vertex legal end choices/requirements
2. `encode_distance_constraint(self) -> list[list[int]]` — pairwise/edge constraints for BCP
3. `span_assumptions(self, k: int) -> list[int] | None` — assumption literals to enforce `span <= k`; return `None` only if known impossible without SAT
4. `decode_ends(self, model: set[int]) -> dict[int, int]` — map positive model literals to `{vertex_id: end_value}`

Base helpers:
- `encode(self) -> list[list[int]]` combines vertex + distance constraints
- `encode_bound_constraint(self) -> list[list[int]]` optional clauses independent of k (added by incremental solver)
- `get_var(key)` uses `self.vm` (`VariableManager`)

Guidelines:
- Own `self.vm = VariableManager()` (base does this). Share it with any cardinality encoder you use.
- Keep key scheme consistent between encoding and decoding.
- Keep `span_assumptions(k)` consistent with the bound logic.
- Prefer descriptive tuple keys.

Registration:
```python
from src.encoders.bcp_problem.bcp_encoder import BCPEncoder
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory

@BCPEncoderFactory.register("my_encoding")
class MyBCPEncoder(BCPEncoder):
    def __init__(self, bcp_problem):
        super().__init__(bcp_problem)
        # set up cardinality encoder if needed, pass self.vm
    def encode_vertex_constraint(self): ...
    def encode_distance_constraint(self): ...
    def span_assumptions(self, k): ...
    def decode_ends(self, model): ...
```
Note: factory currently expects `BCPEncoderFactory` (not `BCMEncoderFactory`) and constructs with `BCPProblem`.

### Using cardinality encoders
Location: `src/encoders/cardinality/`  
Base: `CardinalityEncoder(vm: VariableManager)` with `encode_alo(keys)`, `encode_amo(keys)`, `encode_given(key)`, `encode_exactly_one(keys)`. Implementations: `PairwiseEncoder` (quadratic AMO), `SequentialCounterEncoder` (aux vars). Pass the problem encoder's `VariableManager` so IDs are shared.

## Writing a new solver

### Direct (non-CNF)
Subclass `BCPSolver`, implement `run() -> SolveResult`. Respect `ub/lb`, set `proven_optimal` only if proven.

### CNF-based strategy
Hierarchy:
1. `CnfBCPSolver` stores `encoder_name`, `sat_solver_name`
2. `IterativeBCMSolver` provides decreasing-span loop via `run()` calling `prepare()`, then loop with `solve_with_span_at_most(k)`, finally `close()`
3. Concrete strategy implements `prepare()`, `solve_with_span_at_most(k) -> dict[int,int]|None`, `close()`

Lifecycle (incremental example): build encoder+clauses once in `prepare()`, create SAT solver with `bootstrap_with` clauses, for each k get assumptions from encoder, solve with assumptions, decode positive model to ends, release solver in `close()` even on exceptions.

Registration:
```python
from src.solvers.cnf.cnf_solver_factory import CnfSolverFactory
from src.solvers.cnf.iterative_bcp_solver import IterativeBCMSolver

@CnfSolverFactory.register("my_strategy")
class MyStrategy(IterativeBCMSolver):
    def prepare(self): ...
    def solve_with_span_at_most(self, k): ...
    def close(self): ...
```
Expose via `CnfFamily` (registered as `"cnf"` in `SolverFamilyFactory`). Registries populate on import of modules with decorators.

### Naming notes
Be careful with class names in current codebase (`BCPSolver` vs `BCMSolver`, `BCPEncoderFactory` vs `BCMEncoderFactory`, `IterativeBCMSolver` naming). Follow actual class names in source when wiring.

## Verification checklist for new work
- Encoding satisfiable exactly for legal assignments (including empty/singleton)
- Every auxiliary variable has stable, non-colliding key
- Tighter span assumptions don't admit solutions excluded by looser bound
- Decode gives every vertex exactly once with expected value
- Compare on small hand-checkable instances; verify `proven_optimal` for SAT/UNSAT
- Cleanup on normal completion and errors
- If entry point/tests exist later, run focused tests then full suite + documented command
