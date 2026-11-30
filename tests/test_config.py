import os
import pytest
from src.config.config import load_config, validate_config_dict, BCPConfig


def test_load_default_config():
    config = load_config("configs/bcp.yaml")
    assert isinstance(config, BCPConfig)
    assert config.version == 1
    assert config.search.strategy == "binary"
    assert config.solver.encoder == "order_2"
    assert config.bounds.lower_bound.clique.enabled is True
    assert config.preprocessing.static.remove_isolated_vertices is True


def test_load_config_with_overrides():
    config = load_config(
        "configs/bcp.yaml",
        overrides={"search": {"strategy": "bottom_up"}, "solver": {"encoder": "sequential_counter"}},
    )
    assert config.search.strategy == "bottom_up"
    assert config.solver.encoder == "sequential_counter"


def test_validate_config_rejects_invalid_strategy():
    with pytest.raises(ValueError, match="Invalid search.strategy"):
        validate_config_dict({"search": {"strategy": "invalid_strategy"}})


def test_validate_config_rejects_invalid_encoder():
    with pytest.raises(ValueError, match="Invalid solver.encoder"):
        validate_config_dict({"solver": {"encoder": "nonexistent_encoder"}})
