from pathlib import Path

from src.graph.graph import Graph
from src.graph.vertex import Vertex


class GraphReader:
    """Đọc đồ thị cho bài toán BCP từ file .txt hoặc .col (DIMACS).

    Định dạng có trọng số cạnh:
        p band n m
        e u v weight

    Định dạng DIMACS .col:
        c comment
        p edge n m          (cũng chấp nhận 'p col n m')
        e u v               (không có trọng số cạnh -> dùng default_edge_weight)

    BCP không có trọng số đỉnh, nên các dòng 'n id weight' (nếu có) bị bỏ qua.
    """

    _BAND_TYPES = {"band"}
    _COL_TYPES = {"edge", "col", "edges"}

    def __init__(
        self,
        file_path: str | Path,
        default_edge_weight: int = 1,
    ):
        self._file_path = Path(file_path)
        self._default_edge_weight = default_edge_weight

    def read(self) -> Graph:
        if not self._file_path.is_file():
            raise FileNotFoundError(f"File not found: {self._file_path}")

        edge_records: list[tuple[int, int, int]] = []

        expected_vertices = None
        expected_edges = None
        graph_type = None

        with self._file_path.open("r", encoding="utf-8") as file:
            for line_number, raw_line in enumerate(file, start=1):
                line = raw_line.strip()

                if not line or line.startswith(("#", "%")):
                    continue

                parts = line.split()

                try:
                    record_type = parts[0]

                    if record_type == "c":
                        continue

                    elif record_type == "p":
                        if len(parts) != 4:
                            raise ValueError(
                                "Expected format: p edge n m  (or: p band n m)"
                            )

                        graph_type = parts[1].lower()
                        if graph_type not in self._BAND_TYPES | self._COL_TYPES:
                            raise ValueError(f"Unsupported graph type: {parts[1]}")

                        if expected_vertices is not None:
                            raise ValueError("Duplicate graph header.")

                        expected_vertices = int(parts[2])
                        expected_edges = int(parts[3])

                        if expected_vertices <= 0:
                            raise ValueError("Vertex count must be positive.")
                        if expected_edges < 0:
                            raise ValueError("Edge count must be non-negative.")

                    elif record_type == "n":
                        # BCP không dùng trọng số đỉnh: bỏ qua
                        continue

                    elif record_type == "e":
                        if len(parts) == 3:          # .col: e u v
                            u = int(parts[1])
                            v = int(parts[2])
                            weight = self._default_edge_weight
                        elif len(parts) == 4:        # band: e u v weight
                            u = int(parts[1])
                            v = int(parts[2])
                            weight = int(parts[3])
                        else:
                            raise ValueError(
                                "Expected format: e u v  (or: e u v weight)"
                            )

                        if u <= 0 or v <= 0:
                            raise ValueError("Vertex IDs must be positive.")
                        if weight < 0:
                            raise ValueError("Edge weight must be non-negative.")

                        edge_records.append((u, v, weight))

                    else:
                        raise ValueError(f"Unknown record type: {record_type}")

                except (ValueError, IndexError) as exc:
                    raise ValueError(
                        f"Invalid data at line {line_number}: "
                        f"{line}\nReason: {exc}"
                    ) from exc

        if expected_vertices is None:
            raise ValueError("Missing graph header.")

        # Định dạng band: kiểm tra chặt số cạnh. File .col có thể liệt kê cạnh trùng
        # (u-v lẫn v-u) nên không kiểm tra số cạnh.
        if graph_type in self._BAND_TYPES and len(edge_records) != expected_edges:
            raise ValueError(
                f"Expected {expected_edges} edges, but found {len(edge_records)}."
            )

        expected_ids = set(range(1, expected_vertices + 1))
        for u, v, _ in edge_records:
            if u not in expected_ids or v not in expected_ids:
                raise ValueError(f"Edge ({u}, {v}) references an invalid vertex.")

        graph = Graph()

        for vertex_id in range(1, expected_vertices + 1):
            graph.add_vertex(Vertex(id=vertex_id))

        # Gộp cạnh trùng (giữ trọng số lớn nhất), bỏ self-loop.
        merged: dict[tuple[int, int], int] = {}
        for u, v, weight in edge_records:
            if u == v:
                continue
            key = (u, v) if u < v else (v, u)
            merged[key] = max(weight, merged.get(key, weight))

        for (u, v), weight in merged.items():
            graph.add_edge(u, v, weight)

        return graph