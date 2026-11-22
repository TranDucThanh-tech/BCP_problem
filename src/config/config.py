from __future__ import annotations

import copy
import os
from dataclasses import dataclass, field
from typing import Any
import yaml


@dataclass
class StaticPreprocessingConfig:
    normalize_graph: bool = True
    handle_duplicate_edges: bool = True
    remove_isolated_vertices: bool = True
    connected_components: bool = True


@dataclass
class KDependentPreprocessingConfig:
    feasibility_checks: bool = True
    domain_propagation: bool = True


@dataclass
class PreprocessingConfig:
    enabled: bool = True
    static: StaticPreprocessingConfig = field(default_factory=StaticPreprocessingConfig)
    k_dependent: KDependentPreprocessingConfig = field(default_factory=KDependentPreprocessingConfig)


@dataclass
class VariableReductionConfig:
    enabled: bool = True
    strategy: str = "domain_based"


@dataclass
class CliqueLBConfig:
    enabled: bool = True
    strategy: str = "greedy"
    time_limit_seconds: float = 10.0


@dataclass
class LowerBoundConfig:
    edge_based: bool = True
    clique: CliqueLBConfig = field(default_factory=CliqueLBConfig)


@dataclass
class GreedyUBConfig:
    enabled: bool = True
    orderings: list[str] = field(
        default_factory=lambda: ["degree_desc", "max_incident_weight_desc", "weighted_degree_desc"]
    )


@dataclass
class BcpSpecificGreedyConfig:
    enabled: bool = True
    strategies: list[str] = field(
        default_factory=lambda: ["weighted_degree", "max_incident_weight", "domain_size"]
    )


@dataclass
class LocalSearchConfig:
    enabled: bool = True
    time_limit_seconds: float = 30.0
    max_iterations: int = 10000


@dataclass
class InitialSolutionConfig:
    enabled: bool = True
    selection: str = "best"


@dataclass
class UpperBoundConfig:
    greedy: GreedyUBConfig = field(default_factory=GreedyUBConfig)
    bcp_specific_greedy: BcpSpecificGreedyConfig = field(default_factory=BcpSpecificGreedyConfig)
    local_search: LocalSearchConfig = field(default_factory=LocalSearchConfig)
    initial_solution: InitialSolutionConfig = field(default_factory=InitialSolutionConfig)


@dataclass
class BoundsConfig:
    lower_bound: LowerBoundConfig = field(default_factory=LowerBoundConfig)
    upper_bound: UpperBoundConfig = field(default_factory=UpperBoundConfig)


@dataclass
class SearchBinaryConfig:
    enabled: bool = True


@dataclass
class SearchBottomUpConfig:
    enabled: bool = False


@dataclass
class SearchGallopingConfig:
    enabled: bool = False
    expansion_factor: int = 2


@dataclass
class SearchConfig:
    strategy: str = "binary"  # "binary", "bottom_up", "galloping", "linear"
    lower_bound: str = "auto"
    upper_bound: str = "auto"
    binary: SearchBinaryConfig = field(default_factory=SearchBinaryConfig)
    bottom_up: SearchBottomUpConfig = field(default_factory=SearchBottomUpConfig)
    galloping: SearchGallopingConfig = field(default_factory=SearchGallopingConfig)


@dataclass
class SolverConfig:
    encoder: str = "order_2"
    backend: str = "sat"
    sat_solver: str = "cadical153"
    symmetry_breaking: bool = True
    timeout_seconds: float = 300.0


@dataclass
class BenchmarkConfig:
    enabled: bool = True
    collect_solver_statistics: bool = True
    collect_phase_timings: bool = True
    validate_all_solutions: bool = True
    output_directory: str = "results/phase2"


@dataclass
class BCPConfig:
    version: int = 1
    mode: str = "manual"
    preprocessing: PreprocessingConfig = field(default_factory=PreprocessingConfig)
    variable_reduction: VariableReductionConfig = field(default_factory=VariableReductionConfig)
    bounds: BoundsConfig = field(default_factory=BoundsConfig)
    search: SearchConfig = field(default_factory=SearchConfig)
    solver: SolverConfig = field(default_factory=SolverConfig)
    benchmark: BenchmarkConfig = field(default_factory=BenchmarkConfig)


def validate_config_dict(data: dict[str, Any]) -> None:
    """Validate configuration dictionary against allowed schema and values."""
    if not isinstance(data, dict):
        raise ValueError("Configuration must be a dictionary/mapping")

    # Search strategy validation
    search_data = data.get("search", {})
    strat = search_data.get("strategy", "binary")
    valid_strats = {"binary", "bottom_up", "galloping", "linear"}
    if strat not in valid_strats:
        raise ValueError(
            f"Invalid search.strategy '{strat}'. Must be one of {valid_strats}"
        )

    # Encoder validation
    solver_data = data.get("solver", {})
    enc = solver_data.get("encoder", "order_2")
    valid_encoders = {"sequential_counter", "order", "order_2", "ladder", "ladder_2"}
    if enc not in valid_encoders:
        raise ValueError(
            f"Invalid solver.encoder '{enc}'. Must be one of {valid_encoders}"
        )


def _dict_to_dataclass(cls, data: dict[str, Any]):
    """Recursively convert nested dict to dataclass with default filling."""
    if not isinstance(data, dict):
        return data

    kwargs = {}
    for f in cls.__dataclass_fields__.values():
        field_type = f.type
        field_name = f.name
        if field_name in data:
            val = data[field_name]
            # Check if nested dataclass
            if hasattr(f.default_factory, "__call__") and hasattr(f.default_factory(), "__dataclass_fields__"):
                sub_cls = type(f.default_factory())
                kwargs[field_name] = _dict_to_dataclass(sub_cls, val)
            elif isinstance(val, dict) and hasattr(field_type, "__dataclass_fields__"):
                kwargs[field_name] = _dict_to_dataclass(field_type, val)
            else:
                kwargs[field_name] = val
    return cls(**kwargs)


def load_config(path: str | None = None, overrides: dict[str, Any] | None = None) -> BCPConfig:
    """Load configuration from YAML file, apply defaults and optional overrides."""
    data: dict[str, Any] = {}

    if path is not None and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            loaded = yaml.safe_load(f)
            if loaded:
                data = loaded

    if overrides:
        # Deep merge overrides
        def deep_update(target, src):
            for k, v in src.items():
                if isinstance(v, dict) and k in target and isinstance(target[k], dict):
                    deep_update(target[k], v)
                else:
                    target[k] = v
        deep_update(data, overrides)

    validate_config_dict(data)

    config = _dict_to_dataclass(BCPConfig, data)
    return config
