# Solver, encoding, and pipeline guide

This guide describes how the current BCP project is structured, where a new
solver or encoding belongs, and how the whole application is intended to run.
It is based on the checked-in source, not on an assumed CLI or input format.

## Current status: the full pipeline is not runnable yet

There is currently no supported command to execute the whole pipeline. The
repository has no application entry point, input parser, dependency manifest,
or tests. In addition, there are source-level blockers that need to be resolved
before solver integration can work:

- The BCP-specific encoder implementation files and validator are empty:
  `src/encoders/bcp_problem/bcp_ladder_encoder.py`,
  `src/encoders/bcp_problem/bcp_order_encoder.py`,
  `src/encoders/bcp_problem/bcp_pairwise_encoder.py`,
  `src/encoders/bcp_problem/bcp_sequential_counter_encoder.py`, and
  `src/bcp/bcp_validator.py`.
- `src/solvers/bcp_solver.py` defines `BCPSolver`, but
  `src/solvers/cnf/cnf_bcp_solver.py` imports and subclasses `BCMSolver`.
- `src/encoders/bcp_problem/bcp_encoder_factory.py` defines
  `BCPEncoderFactory`, but `src/solvers/cnf/incremental_bcp_solver.py` imports
  `BCMEncoderFactory`.
- `src/graph/graph.py` imports `Vertex` from `src/graph/vertex.py`, but that
  file currently defines another `Graph` class instead of `Vertex`. This also
  makes the graph imports unusable as written.
- PySAT is imported by the incremental solver, but the repository does not
  declare or pin it.

The steps and API descriptions below show how new work should fit the existing
design. They are not a claim that the current checkout can run those steps
end-to-end.

## Existing contracts

### Problem and graph

`BCPProblem` in `src/bcp/bcp_problem.py` is a small wrapper around a graph and
a span value. The graph API in `src/graph/graph.py` exposes vertices and edges
through `get_vertices()` and `get_edges()`. An edge has endpoints `u` and `v`
and a `weight`; a vertex is expected to have an `id` and `weight` (the
`Vertex` type itself still needs to be implemented).

### CNF and variable IDs

The encoders represent CNF as `list[list[int]]`:

- A positive integer is a SAT variable; a negative integer is its negation.
- Each inner list is one disjunction (clause).
- An empty clause (`[]`) makes the formula unsatisfiable.
- An empty list of clauses means there are no additional constraints.

Use one `VariableManager` per BCP encoder instance for all of its clauses and
for model decoding. `get_var(key)` assigns a stable, positive SAT ID to a
hashable key. Keep keys descriptive and structurally unambiguous, for example
tuples such as `("end", vertex_id, end_value)`. Do not allocate IDs manually.

### Solver result

Every solver implements `BCPSolver.run()` and returns a `SolveResult` from
`src/solvers/bcp_solver.py`:

- `span`: the best span found, or `None` if no solution was found.
- `ends`: a mapping from vertex ID to its end value, or `None` if there is no
  solution.
- `proven_optimal`: whether the solver proved the returned result optimal.

The solver receives a graph, an upper bound `ub`, and an optional lower bound
`lb` (default `1`).

## Adding a BCP encoding

Put a new problem-specific encoding under `src/encoders/bcp_problem/`. Subclass
`BCPEncoder` from `src/encoders/bcp_problem/bcp_encoder.py` and implement its
abstract operations:

1. `encode_vertex_constraint()` — encode each vertex's legal end choices and
   any per-vertex requirements.
2. `encode_distance_constraint()` — encode the pairwise/edge constraints for
   the BCP problem.
3. `span_assumptions(k)` — return SAT assumption literals that impose
   `span <= k`; return `None` only when that bound is known to be impossible
   without asking the SAT solver.
4. `decode_ends(model)` — translate the positive SAT model into
   `{vertex_id: end_value}`.

The base `encode()` method combines the vertex and distance constraints.
`encode_bound_constraint()` is a separate optional hook for clauses that do
not depend on the current `k`; the incremental solver adds those clauses when
it initializes the SAT solver.

Each encoder instance owns a `VariableManager` as `self.vm`. Use
`self.get_var(key)` consistently when creating literals. When decoding, use the
same key scheme and manager that created the variables. Keep the span-bound
encoding consistent across `span_assumptions(k)` and the clauses created by
the other methods.

Register the implementation in `BCPEncoderFactory` with a unique,
case-insensitive name, following the factory's decorator convention:

```python
@BCPEncoderFactory.register("my_encoding")
class MyBCPEncoder(BCPEncoder):
    ...
```

The current factory is `BCPEncoderFactory` (not `BCMEncoderFactory`) and
constructs the encoder with a `BCPProblem`. A solver configuration selects the
encoder by name using `encoder_name`.

### Cardinality encodings

Reusable cardinality encoders belong under `src/encoders/cardinality/`.
Subclass `CardinalityEncoder` and implement `encode_alo(keys)` and
`encode_amo(keys)`. The base class provides `encode_given(key)` and
`encode_exactly_one(keys)`, which combines at-least-one and at-most-one.
`PairwiseEncoder` and `SequentialCounterEncoder` illustrate the current
interface and their trade-offs: pairwise AMO is simple but quadratic in the
number of choices; a sequential counter uses auxiliary variables to reduce
clause growth.

The problem-specific encoder is responsible for selecting and using a
cardinality encoder. Pass the problem encoder's existing `VariableManager`
into the cardinality encoder so both layers share variable IDs.

## Adding a solver

### A solver that implements the problem directly

For a solver that does not use CNF, subclass `BCPSolver` and implement
`run()`. Return a `SolveResult`, preserve the meanings of `ub` and `lb`, and
set `proven_optimal` only when optimality is established.

### A CNF-based strategy

The existing CNF hierarchy is:

1. `CnfBCPSolver` stores the selected BCP encoder and SAT engine names.
2. `IterativeBCMSolver` supplies the common decreasing-span search loop.
3. A concrete strategy implements `prepare()`,
   `solve_with_span_at_most(k)`, and `close()`.

The checked-in incremental strategy illustrates the intended lifecycle:
prepare the encoder and SAT instance once, solve repeatedly with assumptions
for different span bounds, decode a satisfying model, and release the SAT
solver in `close()`. Make cleanup reliable even when solving raises an error.
The currently declared class is named `IterativeBCMSolver`; align naming with
the `BCPSolver` API when resolving the existing `BCMSolver`/`BCPSolver`
inconsistency.

Register a concrete strategy with `CnfSolverFactory`:

```python
@CnfSolverFactory.register("my_strategy")
class MyStrategy(IterativeBCMSolver):
    ...
```

Expose it through the family by ensuring
`CnfFamily.strategies()` can list it. The current `CnfFamily` is registered as
the `"cnf"` family with `SolverFamilyFactory`; its factory passes
`encoder_name` and `sat_solver_name` to the CNF strategy. Registries are
populated by importing the modules containing the registration decorators, so
an application entry point must import enabled implementations before
requesting names from a factory.

## Intended whole-pipeline execution

Once the blockers above are fixed and an application entry point is added, the
whole pipeline should follow this order:

1. Read input and construct a `Graph` with valid vertices and edges.
2. Choose `ub` and `lb` and validate the problem input.
3. Import/register the chosen solver family, strategy, and encoder.
4. Build the solver through `SolverFamilyFactory.create(...)`.
5. Call `run()` and inspect `SolveResult`.
6. Validate any returned assignment with the problem validator.
7. Report the assignment, span, proof status, and timing in a consistent
   application-level output format.

The existing solver-selection API is
`SolverFamilyFactory.create(family, strategy, graph, ub, lb, args)`. For the
current CNF family, `args` must provide `encoder` and `sat` attributes; its
`add_arguments(parser)` method adds those options (`--encoder` and `--sat`).
The current defaults are `sequential_counter` and `cadical153`. The repository
does not yet define how graph input is parsed, how a CLI chooses family or
strategy, or how results are printed. Those decisions belong in the missing
application entry point rather than in an encoder or solver implementation.

There is therefore no valid `python -m ...` or script command to run the
complete pipeline in this checkout. Before adding such a command, add an
entry point that wires the steps above, declare runtime dependencies (including
PySAT if the incremental solver remains in use), and provide representative
input and output examples.

## Verification checklist for new work

- Confirm the encoding is satisfiable exactly for legal assignments, including
  empty and singleton choice sets.
- Check that every auxiliary variable has a stable, non-colliding key.
- Check that tighter span assumptions cannot admit a solution excluded by a
  looser bound.
- Decode models and verify every graph vertex appears exactly once with the
  expected value.
- Compare solver results with small hand-checkable instances and verify
  `proven_optimal` behavior for both SAT and UNSAT bounds.
- Exercise cleanup on both normal completion and solver errors.
- Once tests and an entry point exist, run the focused tests first, then the
  complete test suite and the documented end-to-end command.
