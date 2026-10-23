#!/usr/bin/env python3
import argparse
import json
import os
import sys
import time
from pathlib import Path

import yaml

# Ensure imports work from src layout
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.bcp.bcp_problem import BCPProblem
from src.bcp.bcp_validator import BCPValidator
from src.graph.edge import Edge
from src.graph.graph import Graph
from src.graph.vertex import Vertex
from src.solvers.family import SolverFamilyFactory

# Import to trigger registrations
import src.solvers.cnf.cnf_family  # noqa
import src.solvers.cnf.incremental_bcp_solver  # noqa
import src.encoders.bcp_problem.bcp_sequential_counter_encoder  # noqa


def load_yaml_config(config_path):
    with open(config_path, 'r') as f:
        try:
            return yaml.safe_load(f) or {}
        except yaml.YAMLError as e:
            raise ValueError(f"Malformed YAML: {e}")


def load_input(input_path, input_format='json'):
    if input_format == 'json':
        with open(input_path, 'r') as f:
            return json.load(f)
    raise ValueError(f"Unsupported input format: {input_format}")


def build_graph(input_data):
    graph = Graph()
    vertices = input_data.get('vertices', [])
    for v in vertices:
        vid = v['id']
        vweight = v.get('weight', 1)
        graph.add_vertex(Vertex(id=vid, weight=vweight))
    edges = input_data.get('edges', [])
    for e in edges:
        graph.add_edge(e['u'], e['v'], e.get('weight', 1))
    return graph


def merge_run_config(defaults, run):
    merged = dict(defaults) if defaults else {}
    if run:
        merged.update(run)
    return merged


def run_experiment(config_path, cli_overrides=None):
    cli_overrides = cli_overrides or {}
    config = load_yaml_config(config_path)
    
    # Merge CLI overrides
    if cli_overrides.get('input'):
        if 'input' not in config:
            config['input'] = {}
        config['input']['path'] = cli_overrides['input']
    if cli_overrides.get('format'):
        if 'output' not in config:
            config['output'] = {}
        config['output']['format'] = cli_overrides['format']
    if cli_overrides.get('output'):
        if 'output' not in config:
            config['output'] = {}
        config['output']['path'] = cli_overrides['output']
    
    # Resolve paths relative to config file
    config_dir = Path(config_path).parent
    input_path = config.get('input', {}).get('path')
    if input_path and not os.path.isabs(input_path):
        input_path = os.path.normpath(os.path.join(config_dir, input_path))
    input_format = config.get('input', {}).get('format', 'json')
    
    input_data = load_input(input_path, input_format)
    graph_template_data = input_data
    
    solver_defaults = config.get('solver_defaults', {})
    runs = config.get('runs', [])
    if not runs:
        raise ValueError("No runs defined in configuration")
    
    execution = config.get('execution', {})
    fail_fast = execution.get('fail_fast', False)
    
    output_cfg = config.get('output', {})
    output_path = output_cfg.get('path')
    if output_path and not os.path.isabs(output_path):
        output_path = os.path.normpath(os.path.join(config_dir, output_path))
    
    results = []
    
    for run in runs:
        run_cfg = merge_run_config(solver_defaults, run)
        run_name = run_cfg.get('name') or run.get('name') or f"run_{len(results)}"
        
        start_time = time.time()
        result_record = {
            "name": run_name,
            "family": run_cfg.get('family'),
            "strategy": run_cfg.get('strategy'),
            "encoder": run_cfg.get('encoder'),
            "sat": run_cfg.get('sat'),
            "ub": run_cfg.get('ub'),
            "lb": run_cfg.get('lb'),
            "status": None,
            "span": None,
            "ends": None,
            "proven_optimal": False,
            "runtime_seconds": 0.0,
            "validation": {"valid": False},
            "error": None
        }
        
        try:
            # Build fresh graph for each run
            graph = build_graph(graph_template_data)
            ub = run_cfg.get('ub', 10)
            lb = run_cfg.get('lb', 1)
            family = run_cfg.get('family', 'cnf')
            strategy = run_cfg.get('strategy', 'incremental')
            encoder = run_cfg.get('encoder', 'sequential_counter')
            sat = run_cfg.get('sat', 'cadical153')
            
            # Create args object
            class Args:
                pass
            args = Args()
            args.encoder = encoder
            args.sat = sat
            
            solver = SolverFamilyFactory.create(family, strategy, graph, ub, lb, args)
            solve_result = solver.run()
            
            result_record["status"] = "SAT" if solve_result.span is not None else "UNSAT"
            result_record["span"] = solve_result.span
            result_record["ends"] = solve_result.ends
            result_record["proven_optimal"] = bool(solve_result.proven_optimal)
            
            # Validate
            if solve_result.ends is not None:
                valid, msg = BCPValidator.validate(graph, solve_result.ends, solve_result.span)
                result_record["validation"] = {"valid": valid, "message": msg}
                if not valid:
                    result_record["status"] = "INVALID"
            else:
                result_record["validation"] = {"valid": True, "message": "UNSAT"}
        except Exception as e:
            result_record["error"] = str(e)
            result_record["status"] = "ERROR"
            result_record["validation"] = {"valid": False, "message": str(e)}
            if fail_fast:
                results.append(result_record)
                break
        finally:
            result_record["runtime_seconds"] = time.time() - start_time
            results.append(result_record)
    
    experiment_result = {
        "experiment": {
            "input": input_path,
            "run_count": len(results)
        },
        "results": results
    }
    
    output_str = json.dumps(experiment_result, indent=2)
    if output_path:
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with open(output_path, 'w') as f:
            f.write(output_str)
    else:
        print(output_str)
    
    # Determine exit code
    has_error = any(r["status"] == "ERROR" for r in results)
    has_invalid = any(r["validation"].get("valid") is False and r["status"] not in ("ERROR", "UNSAT") for r in results)
    if has_error or has_invalid:
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser(description="BCP Solver")
    parser.add_argument('--config', required=True, help='Path to YAML config')
    parser.add_argument('--input', help='Override input path')
    parser.add_argument('--output', help='Override output path')
    parser.add_argument('--format', help='Override output format')
    args = parser.parse_args()
    
    cli_overrides = {}
    if args.input:
        cli_overrides['input'] = args.input
    if args.output:
        cli_overrides['output'] = args.output
    if args.format:
        cli_overrides['format'] = args.format
    
    try:
        exit_code = run_experiment(args.config, cli_overrides)
        sys.exit(exit_code)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
