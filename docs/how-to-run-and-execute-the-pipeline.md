# How to run/execute the whole pipeline

## Current status
The pipeline is now runnable via YAML-driven CLI entry point. Core infrastructure has been fixed/implemented.

### Implemented components
- **Entry point**: `src/main.py` - YAML-driven CLI with single-run and experiment mode
- **Graph/Vertex/Edge**: All implemented
- **BCPProblem**: Implemented
- **Solvers**: `BCPSolver`, `CnfBCPSolver`, `IterativeBCMSolver`, `IncrementalBCPSolver` (registered as `incremental`)
- **Encoders**: `BCPSequentialCounterEncoder` registered as `sequential_counter` (only this one implemented)
- **Factories/Registries**: All implemented and working
- **Validator**: Basic `BCPValidator` implemented
- **Dependencies**: `requirements.txt`, `pyproject.toml` added with `PyYAML` and `python-sat`

### What's missing/not implemented
- **BCP Encoders**: `bcp_order_encoder.py`, `bcp_pairwise_encoder.py`, `bcp_ladder_encoder.py` are empty - need implementation if used
- **Other solver strategies**: Only `incremental` strategy implemented under CNF family
- **Advanced features**: Parallel execution not implemented (sequential only)

## Installation
```bash
pip install -r requirements.txt
# or
pip install .
```

## Usage

### Single run via YAML config
```bash
python -m src.main --config configs/default.yaml
```

### With CLI overrides
```bash
python -m src.main \
  --config configs/default.yaml \
  --input examples/another.json \
  --output results/another.json
```

### From repository root
All paths in configs are resolved relative to config file location.

## Configuration

### Schema
See `configs/default.yaml` and `configs/experiment.yaml` for examples.

Key fields:
- `input.path`, `input.format` (json supported)
- `solver_defaults`: `family`, `strategy`, `ub`, `lb`, `sat`
- `runs[]`: per-run overrides with `name`, `encoder`, etc. (inherits from defaults)
- `output`: `format` (json), `path` (optional), `include_model`
- `execution`: `mode` (sequential), `fail_fast` (bool)
- `version`: config version

### Precedence
CLI overrides > YAML values > documented defaults

## Input format (JSON)
```json
{
  "vertices": [
    {"id": 1, "weight": 1}
  ],
  "edges": [
    {"u": 1, "v": 2, "weight": 1}
  ],
  "span": 5
}
```

## Output format (JSON)
```json
{
  "experiment": {
    "input": "...",
    "run_count": 1
  },
  "results": [
    {
      "name": "...",
      "family": "cnf",
      "strategy": "incremental",
      "encoder": "sequential_counter",
      "sat": "cadical153",
      "ub": 10,
      "lb": 1,
      "status": "SAT|UNSAT|ERROR|INVALID",
      "span": 2,
      "ends": {"1": 1, "2": 2},
      "proven_optimal": true,
      "runtime_seconds": 0.0003,
      "validation": {"valid": true, "message": "OK"},
      "error": null
    }
  ]
}
```

## Supported combinations (currently working)
- **Family**: `cnf` (registered)
- **Strategy**: `incremental` (registered under CNF)
- **Encoders**: `sequential_counter` (working). Others need implementation.
- **SAT backends**: Any supported by PySAT (default `cadical153`)

## End-to-end flow
1. Load YAML config → merge CLI overrides → validate
2. Load input JSON → build `Graph` with `Vertex`/`Edge` objects (fresh graph per run)
3. Import modules to trigger registrations
4. For each run: merge configs → create args with encoder/sat → `SolverFamilyFactory.create(family, strategy, graph, ub, lb, args)`
5. Call `solver.run()` → get `SolveResult`
6. Validate with `BCPValidator.validate()` → record results
7. Write JSON output (atomic-ish), exit with appropriate code

## Exit codes
- `0`: All runs successful and validated
- `1`: Errors or validation failures occurred
- `2`: Configuration/input errors

## Testing
Example test run:
```bash
cd /home/guts/P2/BCP_problem
PYTHONPATH=/home/guts/P2/BCP_problem:/home/guts/P2/BCP_problem/src python3 -m src.main --config configs/default.yaml
```
