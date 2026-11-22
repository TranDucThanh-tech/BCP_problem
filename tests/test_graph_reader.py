import tempfile
from pathlib import Path
import pytest
from src.data_reader.graph_reader import GraphReader


def test_graph_reader_dimacs_col():
    content = """c Test DIMACS graph
p edge 3 2
e 1 2
e 2 3
"""
    with tempfile.NamedTemporaryFile("w", suffix=".col", delete=False) as f:
        f.write(content)
        path = f.name

    try:
        reader = GraphReader(path, default_edge_weight=2)
        graph = reader.read()
        assert graph.get_vertex_count() == 3
        assert graph.get_edge_count() == 2
        assert graph.get_max_edge_weight() == 2
    finally:
        Path(path).unlink(missing_ok=True)


def test_graph_reader_band_format():
    content = """c Bandwidth graph with weights
p band 3 3
e 1 1 10
e 1 2 4
e 2 3 7
"""
    with tempfile.NamedTemporaryFile("w", suffix=".col", delete=False) as f:
        f.write(content)
        path = f.name

    try:
        reader = GraphReader(path)
        graph = reader.read()
        assert graph.get_vertex_count() == 3
        # Self-loop e 1 1 10 is filtered out, leaving 2 edges
        assert graph.get_edge_count() == 2
        assert graph.get_max_edge_weight() == 7
    finally:
        Path(path).unlink(missing_ok=True)


def test_graph_reader_duplicate_edge_merging():
    content = """p edge 2 2
e 1 2
e 2 1
"""
    with tempfile.NamedTemporaryFile("w", suffix=".col", delete=False) as f:
        f.write(content)
        path = f.name

    try:
        reader = GraphReader(path, default_edge_weight=3)
        graph = reader.read()
        assert graph.get_vertex_count() == 2
        # Parallel edges (1-2 and 2-1) merged into 1 edge
        assert graph.get_edge_count() == 1
    finally:
        Path(path).unlink(missing_ok=True)


def test_graph_reader_file_not_found():
    with pytest.raises(FileNotFoundError):
        GraphReader("/non/existent/path.col").read()
