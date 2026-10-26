# How to write a new solver or a new encoding (BCP/SAT core)

This document is based strictly on the current checked-in codebase. Treat the source as authoritative.

## Current implementation status

### Implemented encoders (BCP)
- `src/encoders/bcp_problem/bcp_sequential_counter_encoder.py` - **Implemented** (registered as `sequential_counter`). Uses `SequentialCounterEncoder` cardinality encoder.
- `src/encoders/bcp_problem/bcp_order_encoder.py` - **Empty (not implemented)**
- `src/encoders/bcp_problem/bcp_pairwise_encoder.py` - **Empty (not implemented)**
- `src/encoders/bcp_problem/bcp_ladder_encoder.py` - **Empty (not implemented)**

### Cardinality encoders (implemented)
- `src/encoders/cardinality/cardinality_encoder.py` - Base class (**implemented**)
- `src/encoders/cardinality/pairwise_encoder.py` - **Implemented**
- `src/encoders/cardinality/sequential_counter_encoder.py` - **Implemented** (with `encode_exactly_one_with_prefix`)
- `src/encoders/cardinality/order_encoder.py` - Check contents

### Solvers
- `src/solvers/bcp_solver.py` - `BCPSolver` base, `SolveResult` (**implemented**)
- `src/solvers/cnf/cnf_bcp_solver.py` - `CnfBCPSolver` (**implemented**)
- `src/solvers/cnf/iterative_bcp_solver.py` - `IterativeBCMSolver` template (**implemented**)
- `src/solvers/cnf/incremental_bcp_solver.py` - `IncrementalBCPSolver` registered as `"incremental"` (**implemented**)
- Other CNF strategies - **None implemented yet**

### Core infrastructure
- `src/graph/vertex.py` - **Implemented** (fixed)
- `src/graph/graph.py`, `src/graph/edge.py` - **Implemented**
- `src/bcp/bcp_validator.py` - **Implemented** (basic validation)
- `src/solvers/registry.py`, `src/solvers/family.py` - **Implemented**
- Factories all in place

## Project layout relevant here
- Problem/graph: `src/bcp/bcp_problem.py`, `src/bcp/bcp_validator.py`, `src/graph/graph.py`, `src/graph/vertex.py`, `src/graph/edge.py`
- BCP encoding base/factory: `src/encoders/bcp_problem/bcp_encoder.py`, `src/encoders/bcp_problem/bcp_encoder_factory.py`
- Cardinality encodings: `src/encoders/cardinality/`
- Solver contracts/factories/registry: `src/solvers/bcp_solver.py`, `src/solvers/registry.py`, `src/solvers/family.py`
- CNF hierarchy: `src/solvers/cnf/`
- Variables: `src/variables/variable.py`, `src/variables/variable_manager.py`
- Entry point: `src/main.py` (YAML-driven CLI)

## Core contracts

### `BCPProblem`
```python
class BCPProblem:
    def __init__(self, graph, span): ...
    def get_graph(self): ...
    def get_span(self): ...
```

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
- `encode_bound_constraint(self) -> list[list[int]]` optional clauses independent of k
- `get_var(key)` uses `self.vm`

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

### Using cardinality encoders
Location: `src/encoders/cardinality/`  
Base: `CardinalityEncoder(vm: VariableManager)`. Implementations available: `PairwiseEncoder`, `SequentialCounterEncoder`. Pass the problem encoder's `VariableManager` so IDs are shared.

## Writing a new solver

### Direct (non-CNF)
Subclass `BCPSolver`, implement `run() -> SolveResult`. Respect `ub/lb`, set `proven_optimal` only if proven.

### CNF-based strategy
Hierarchy:
1. `CnfBCPSolver` stores `encoder_name`, `sat_solver_name`
2. `IterativeBCMSolver` provides decreasing-span loop via `run()` calling `prepare()`, then loop with `solve_with_span_at_most(k)`, finally `close()`
3. Concrete strategy implements `prepare()`, `solve_with_span_at_most(k) -> dict[int,int]|None`, `close()`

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
Expose via `CnfFamily` (registered as `"cnf"`). Registries populate on import of modules with decorators.

## Verification checklist
- Encoding satisfiable exactly for legal assignments
- Every auxiliary variable has stable, non-colliding key
- Tighter span assumptions don't admit solutions excluded by looser bound
- Decode gives every vertex exactly once with expected value
- Compare on small hand-checkable instances; verify `proven_optimal` for SAT/UNSAT
- Cleanup on normal completion and errors
