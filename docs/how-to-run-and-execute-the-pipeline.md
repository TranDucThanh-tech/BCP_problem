# How to run/execute the whole pipeline (current state)

This is based strictly on checked-in source. **There is currently no supported application entry point, CLI, input parser, dependency manifest, or tests.** The pipeline described below is the intended architecture; several blockers must be fixed before it runs end-to-end.

## Intended end-to-end flow
1. Read input and construct a `Graph` with valid vertices/edges
2. Choose `ub` and `lb`, validate problem input
3. Import/register solver family, strategy, encoder (registries populate on decorator import)
4. Build solver via `SolverFamilyFactory.create(family, strategy, graph, ub, lb, args)`
5. Call `solver.run()` -> `SolveResult(span, ends, proven_optimal)`
6. Validate returned assignment with `bcp_validator` (if/when implemented)
7. Report assignment, span, proof status, timing in consistent format

## Factories and arguments (as written)
- `SolverFamilyFactory` (from `src/solvers/family.py`) is a `Registry` of families; `create(family, strategy, graph, ub, lb, args)` calls `family_class.create(...)`
- `CnfFamily` registered as `"cnf"` adds args via `add_arguments(parser)`: adds `--encoder` (default `sequential_counter`) and `--sat` (default `cadical153`, PySAT engine). `create` passes `encoder_name=args.encoder, sat_solver_name=args.sat` to `CnfSolverFactory.create(...)`
- `CnfSolverFactory` (Registry) creates strategy instances: `get(strategy)(graph, ub, lb, encoder_name=..., sat_solver_name=...)`
- `BCPEncoderFactory` (from `src/encoders/bcp_problem/bcp_encoder_factory.py`) creates encoder with `create(name, bcp_problem)` where `BCPProblem(graph, span)`

## Current blockers
- No CLI/entry point (no `main.py`, no `__main__`, no argparse wiring)
- No input format/parser, no examples
- `src/bcp/bcp_validator.py` empty
- BCP encoder implementations under `src/encoders/bcp_problem/` are empty
- `src/solvers/cnf/cnf_bcp_solver.py` imports/subclasses `BCMSolver` (should align with `BCPSolver`)
- `src/solvers/cnf/incremental_bcp_solver.py` imports `BCMEncoderFactory` (should be `BCPEncoderFactory`) and constructs with `BCMProblem` (likely `BCPProblem`)
- `src/graph/vertex.py` contains `Graph` code (circular/import issues); `Vertex` class not defined as expected
- PySAT imported by incremental solver but not declared as dependency

## What needs to be done to run
1. Fix blockers above (at minimum make imports consistent and have a working Vertex/Graph)
2. Implement at least one BCP encoder (or smallest correct one) and `bcp_validator`
3. Add dependency manifest (e.g. `requirements.txt`/`pyproject.toml`) declaring `python-sat` (PySAT) if using incremental solver
4. Add entry point (e.g. `src/main.py`) with argparse: input, `--family`, `--strategy`, `--ub`, `--lb`, `--encoder`, `--sat`, output format
5. Define input schema (JSON suggested), parse to `Graph`/`BCPProblem`, ensure decorators imported to populate registries
6. Run through factories, call `run()`, validate, output JSON + exit codes, handle cleanup

## Suggested (illustrative) usage once implemented
```bash
python -m src.main \
  --input examples/basic.json \
  --family cnf \
  --strategy incremental \
  --encoder sequential_counter \
  --sat cadical153 \
  --ub 10 \
  --lb 1
```
Names must match actual registered names; verify via registries after imports. Output should include status/span/ends/proven_optimal/runtime/validation as appropriate.

## Quick inspection commands
```bash
# See structure
find src -name "*.py" | sort

# Check factories/registries
grep -rn "@.*register" src

# Look up solver/encoder classes
grep -rn "^class .*Solver\|^class .*Encoder" src
```
