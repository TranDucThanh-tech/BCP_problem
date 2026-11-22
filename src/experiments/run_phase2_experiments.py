#!/usr/bin/env python3
"""Phase 2 Experiments and Benchmark Runner.

Executes the 8 required Phase 2 experiments:
1. Baseline vs Preprocessing enabled.
2. Variable reduction disabled vs enabled.
3. Edge-based LB vs Clique-based LB.
4. Different Greedy orderings (degree_desc, max_incident_weight_desc, weighted_degree_desc).
5. Greedy vs BCP-specific Greedy (degree_desc vs bcp_domain_size).
6. Greedy vs Greedy + Local Search.
7. Search strategies: Binary vs Bottom-up vs Galloping.
8. Baseline (cnf:plain) vs Full Phase 2 configuration.
"""

from __future__ import annotations

import csv
import json
import os
import sys
import time
from typing import Any

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.data_reader.graph_reader import GraphReader
from src.bcp.bcp_validator import BCPValidator
from src.config.config import load_config, BCPConfig
from src.solvers.cnf.phase2_bcp_solver import Phase2BCPSolver
from src.solvers.cnf.plain_bcp_solver import PlainBCPSolver
from src.bounds.clique import CliqueFinder, compute_combined_lower_bound
from src.bounds.greedy import BCPGreedyColorer
from src.bounds.local_search import BCPLocalSearchColorer
from src.bounds.initial_solution import InitialSolutionManager
from src.preprocessing.preprocessor import StaticPreprocessor, KDependentPreprocessor

RESULTS_DIR = os.path.join(ROOT, "results", "phase2")


def ensure_results_dir():
    os.makedirs(RESULTS_DIR, exist_ok=True)


def load_instances(instance_names: list[str]):
    graphs = {}
    for name in instance_names:
        path = os.path.join(ROOT, "data", name)
        if os.path.exists(path):
            graphs[name] = GraphReader(path, default_edge_weight=1).read()
    return graphs



def run_experiment_1(graphs: dict[str, Any]) -> list[dict[str, Any]]:
    """Exp 1: Preprocessing Disabled vs Enabled."""
    records = []
    for name, g in graphs.items():
        ub = max((e.weight for e in g.get_edges()), default=0) * 2 + 10
        lb = max((e.weight for e in g.get_edges()), default=0) + 1

        # Preprocessing disabled
        cfg_off = load_config(overrides={"preprocessing": {"enabled": False}})
        t0 = time.perf_counter()
        res_off = Phase2BCPSolver(g, ub=ub, lb=lb, config=cfg_off).run()
        w_off = time.perf_counter() - t0

        # Preprocessing enabled
        cfg_on = load_config(overrides={"preprocessing": {"enabled": True}})
        t0 = time.perf_counter()
        res_on = Phase2BCPSolver(g, ub=ub, lb=lb, config=cfg_on).run()
        w_on = time.perf_counter() - t0

        records.append({
            "experiment": "Exp1_Preprocessing",
            "instance": name,
            "span_no_prep": res_off.span,
            "wall_no_prep": round(w_off, 4),
            "span_with_prep": res_on.span,
            "wall_with_prep": round(w_on, 4),
            "prep_time": round(res_on.statistics.get("preprocessing_time", 0.0), 4),
            "components": res_on.statistics.get("component_count", 1),
            "isolated": res_on.statistics.get("isolated_vertices", 0),
        })
    return records


def run_experiment_2(graphs: dict[str, Any]) -> list[dict[str, Any]]:
    """Exp 2: Variable reduction Disabled vs Enabled."""
    records = []
    for name, g in graphs.items():
        ub = max((e.weight for e in g.get_edges()), default=0) * 2 + 10
        lb = max((e.weight for e in g.get_edges()), default=0) + 1

        # Reduction disabled
        cfg_off = load_config(overrides={"variable_reduction": {"enabled": False}})
        t0 = time.perf_counter()
        res_off = Phase2BCPSolver(g, ub=ub, lb=lb, config=cfg_off).run()
        w_off = time.perf_counter() - t0

        # Reduction enabled
        cfg_on = load_config(overrides={"variable_reduction": {"enabled": True}})
        t0 = time.perf_counter()
        res_on = Phase2BCPSolver(g, ub=ub, lb=lb, config=cfg_on).run()
        w_on = time.perf_counter() - t0

        records.append({
            "experiment": "Exp2_VariableReduction",
            "instance": name,
            "span_no_red": res_off.span,
            "wall_no_red": round(w_off, 4),
            "span_with_red": res_on.span,
            "wall_with_red": round(w_on, 4),
        })
    return records


def run_experiment_3(graphs: dict[str, Any]) -> list[dict[str, Any]]:
    """Exp 3: Edge-based LB vs Clique-based LB."""
    records = []
    for name, g in graphs.items():
        edge_lb = max((e.weight for e in g.get_edges()), default=0) + 1

        t0 = time.perf_counter()
        clique_res = CliqueFinder.find_clique(g)
        clique_time = time.perf_counter() - t0

        comb_lb, _ = compute_combined_lower_bound(g)

        records.append({
            "experiment": "Exp3_LowerBounds",
            "instance": name,
            "edge_lb": edge_lb,
            "clique_size": clique_res.size,
            "clique_lb": clique_res.lower_bound,
            "combined_lb": comb_lb,
            "clique_time": round(clique_time, 5),
            "clique_is_valid": clique_res.is_valid,
        })
    return records


def run_experiment_4_and_5(graphs: dict[str, Any]) -> list[dict[str, Any]]:
    """Exp 4 & 5: Greedy orderings and BCP-specific heuristics."""
    records = []
    strategies = [
        "degree_desc",
        "max_incident_weight_desc",
        "weighted_degree_desc",
        "bcp_domain_size",
    ]
    for name, g in graphs.items():
        row = {"experiment": "Exp4_5_GreedyOrderings", "instance": name}
        for strat in strategies:
            res = BCPGreedyColorer.color(g, strategy=strat)
            row[f"{strat}_span"] = res.span
            row[f"{strat}_time"] = round(res.time_taken, 5)
            row[f"{strat}_valid"] = res.is_valid
        records.append(row)
    return records


def run_experiment_6(graphs: dict[str, Any]) -> list[dict[str, Any]]:
    """Exp 6: Greedy vs Greedy + Local Search."""
    records = []
    for name, g in graphs.items():
        greedy_res = BCPGreedyColorer.color(g, strategy="degree_desc")
        t0 = time.perf_counter()
        ls_res = BCPLocalSearchColorer.improve(
            g, greedy_res.colors, max_iterations=5000, time_limit_seconds=10.0
        )
        ls_time = time.perf_counter() - t0

        records.append({
            "experiment": "Exp6_LocalSearch",
            "instance": name,
            "greedy_span": greedy_res.span,
            "greedy_time": round(greedy_res.time_taken, 5),
            "ls_span": ls_res.span,
            "ls_time": round(ls_time, 5),
            "ls_iterations": ls_res.iterations,
            "improvement": greedy_res.span - ls_res.span,
            "ls_valid": ls_res.is_valid,
        })
    return records


def run_experiment_7(graphs: dict[str, Any]) -> list[dict[str, Any]]:
    """Exp 7: Search strategies (Binary vs Bottom-Up vs Galloping)."""
    records = []
    for name, g in graphs.items():
        ub = max((e.weight for e in g.get_edges()), default=0) * 2 + 10
        lb = max((e.weight for e in g.get_edges()), default=0) + 1

        res_map = {}
        for strat in ["binary", "bottom_up", "galloping"]:
            cfg = load_config(overrides={"search": {"strategy": strat}})
            t0 = time.perf_counter()
            sol = Phase2BCPSolver(g, ub=ub, lb=lb, config=cfg).run()
            res_map[strat] = (sol.span, time.perf_counter() - t0, sol.proven_optimal, sol.statistics.get("total_feasibility_checks", 0))

        records.append({
            "experiment": "Exp7_SearchStrategies",
            "instance": name,
            "binary_span": res_map["binary"][0],
            "binary_wall": round(res_map["binary"][1], 4),
            "binary_checks": res_map["binary"][3],
            "bottom_up_span": res_map["bottom_up"][0],
            "bottom_up_wall": round(res_map["bottom_up"][1], 4),
            "bottom_up_checks": res_map["bottom_up"][3],
            "galloping_span": res_map["galloping"][0],
            "galloping_wall": round(res_map["galloping"][1], 4),
            "galloping_checks": res_map["galloping"][3],
        })
    return records


def run_experiment_8(graphs: dict[str, Any]) -> list[dict[str, Any]]:
    """Exp 8: Baseline (cnf:plain) vs Full Phase 2."""
    records = []
    for name, g in graphs.items():
        ub = max((e.weight for e in g.get_edges()), default=0) * 2 + 10
        lb = max((e.weight for e in g.get_edges()), default=0) + 1

        # Baseline
        plain = PlainBCPSolver(g, ub=ub, lb=lb, encoder_name="sequential_counter", sat_solver_name="cadical153")
        t0 = time.perf_counter()
        res_plain = plain.run()
        w_plain = time.perf_counter() - t0

        # Full Phase 2
        p2 = Phase2BCPSolver(g, ub=ub, lb=lb, encoder_name="order_2", sat_solver_name="cadical153")
        t0 = time.perf_counter()
        res_p2 = p2.run()
        w_p2 = time.perf_counter() - t0

        speedup = (w_plain / w_p2) if w_p2 > 0 else 1.0

        records.append({
            "experiment": "Exp8_BaselineVsPhase2",
            "instance": name,
            "baseline_span": res_plain.span,
            "baseline_wall": round(w_plain, 4),
            "phase2_span": res_p2.span,
            "phase2_wall": round(w_p2, 4),
            "speedup": round(speedup, 2),
            "phase2_vars": p2.num_variables(),
            "phase2_clauses": p2.num_clauses(),
            "phase2_checks": res_p2.statistics.get("total_feasibility_checks", 0),
        })
    return records


def save_csv(filename: str, records: list[dict[str, Any]]):
    if not records:
        return
    path = os.path.join(RESULTS_DIR, filename)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)
    print(f"Saved: {path}")


def generate_markdown_report(all_results: dict[str, list[dict[str, Any]]]):
    report_path = os.path.join(RESULTS_DIR, "phase2_benchmark_report.md")
    lines = [
        "# BCP Phase 2 Experimental Evaluation & Benchmark Report",
        "",
        f"**Date:** {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "**Environment:** Linux (x86_64), Python 3.14.4, PySAT / CaDiCaL 1.5.3",
        "",
        "## Summary of Experiments",
        "This evaluation verifies the 8 required Phase 2 experimental questions:",
        "1. Existing baseline vs Preprocessing enabled.",
        "2. Variable reduction disabled vs enabled.",
        "3. Edge-based LB vs Clique-based LB.",
        "4. Different Greedy orderings.",
        "5. Greedy vs BCP-specific Greedy (DSATUR).",
        "6. Greedy vs Greedy + Local Search.",
        "7. Search Strategies (Binary vs Bottom-Up vs Galloping).",
        "8. Full Phase 2 vs Baseline (cnf:plain).",
        "",
    ]

    for exp_name, records in all_results.items():
        if not records:
            continue
        lines.append(f"### {exp_name}")
        lines.append("")
        headers = list(records[0].keys())
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
        for r in records:
            row_str = " | ".join(str(r[h]) for h in headers)
            lines.append(f"| {row_str} |")
        lines.append("")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Generated Markdown report: {report_path}")


def main():
    ensure_results_dir()
    instance_names = [
        "c21_1_d1.col",
        "c21_2_d1.col",
        "c21_3_d1.col",
        "GEOM20.col",
        "GEOM20a.col",
        "GEOM30.col",
    ]
    print(f"Loading benchmark instances: {instance_names}")
    graphs = load_instances(instance_names)
    print(f"Loaded {len(graphs)} instances successfully.")

    all_results = {}

    print("Running Exp 1: Preprocessing...")
    all_results["Exp 1: Preprocessing"] = run_experiment_1(graphs)
    save_csv("exp1_preprocessing.csv", all_results["Exp 1: Preprocessing"])

    print("Running Exp 2: Variable Reduction...")
    all_results["Exp 2: Variable Reduction"] = run_experiment_2(graphs)
    save_csv("exp2_variable_reduction.csv", all_results["Exp 2: Variable Reduction"])

    print("Running Exp 3: Lower Bounds...")
    all_results["Exp 3: Lower Bounds"] = run_experiment_3(graphs)
    save_csv("exp3_lower_bounds.csv", all_results["Exp 3: Lower Bounds"])

    print("Running Exp 4 & 5: Greedy Orderings...")
    all_results["Exp 4 & 5: Greedy Orderings"] = run_experiment_4_and_5(graphs)
    save_csv("exp4_5_greedy_orderings.csv", all_results["Exp 4 & 5: Greedy Orderings"])

    print("Running Exp 6: Local Search...")
    all_results["Exp 6: Local Search"] = run_experiment_6(graphs)
    save_csv("exp6_local_search.csv", all_results["Exp 6: Local Search"])

    print("Running Exp 7: Search Strategies...")
    all_results["Exp 7: Search Strategies"] = run_experiment_7(graphs)
    save_csv("exp7_search_strategies.csv", all_results["Exp 7: Search Strategies"])

    print("Running Exp 8: Baseline vs Phase 2...")
    all_results["Exp 8: Baseline vs Phase 2"] = run_experiment_8(graphs)
    save_csv("exp8_baseline_vs_phase2.csv", all_results["Exp 8: Baseline vs Phase 2"])

    generate_markdown_report(all_results)
    print("All Phase 2 experiments completed successfully!")


if __name__ == "__main__":
    main()
