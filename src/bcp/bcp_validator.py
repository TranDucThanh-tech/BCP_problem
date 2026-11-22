from __future__ import annotations

from dataclasses import dataclass, field
from src.graph.graph import Graph


@dataclass(frozen=True)
class ValidationResult:
    """Kết quả kiểm tra tính hợp lệ của một phép gán màu BCP."""
    is_valid: bool
    span: int | None = None
    errors: list[str] = field(default_factory=list)

    def __bool__(self) -> bool:
        return self.is_valid


class BCPValidator:
    """Bộ kiểm tra tính hợp lệ độc lập cho bài toán Bandwidth Coloring Problem (BCP).

    Độc lập hoàn toàn với các encoder và solver, nhận trực tiếp đồ thị và dict ánh xạ
    từ vertex_id -> màu để thẩm định:
      1. Mọi đỉnh thuộc đồ thị đều được gán màu hợp lệ (nguyên dương >= 1).
      2. Mọi cạnh (u, v) có trọng số w > 0 phải thoả mãn |c(u) - c(v)| >= w.
      3. Nếu có max_span được chỉ định, mọi màu c(v) phải <= max_span.
      4. Nếu có expected_span được chỉ định, span thực tế max(c(v)) phải khớp.
    """

    @classmethod
    def validate(
        cls,
        graph: Graph,
        colors: dict[int, int] | None,
        max_span: int | None = None,
        expected_span: int | None = None,
    ) -> ValidationResult:
        errors: list[str] = []

        if colors is None:
            return ValidationResult(is_valid=False, span=None, errors=["Không có phép gán màu (colors is None)."])

        vertices = graph.get_vertices()
        vertex_ids = {v.id for v in vertices}

        if not vertices:
            # Đồ thị rỗng
            if colors:
                errors.append(f"Đồ thị rỗng nhưng colors có {len(colors)} phần tử.")
            return ValidationResult(is_valid=len(errors) == 0, span=0, errors=errors)

        # 1. Kiểm tra bao phủ đỉnh (mọi đỉnh phải có màu)
        missing_vertices = [vid for vid in vertex_ids if vid not in colors]
        if missing_vertices:
            errors.append(
                f"Thiếu màu cho {len(missing_vertices)} đỉnh: {missing_vertices[:10]}"
                + ("..." if len(missing_vertices) > 10 else "")
            )

        # Kiểm tra đỉnh lạ không thuộc đồ thị
        extra_vertices = [vid for vid in colors if vid not in vertex_ids]
        if extra_vertices:
            errors.append(
                f"Có {len(extra_vertices)} đỉnh không tồn tại trong đồ thị: {extra_vertices[:10]}"
                + ("..." if len(extra_vertices) > 10 else "")
            )

        # 2. Kiểm tra miền giá trị màu (phải là số nguyên >= 1)
        invalid_domain = []
        for vid, c in colors.items():
            if not isinstance(c, int) or isinstance(c, bool) or c < 1:
                invalid_domain.append((vid, c))
            elif max_span is not None and c > max_span:
                errors.append(f"Màu của đỉnh {vid} là {c} vượt quá giới hạn max_span={max_span}.")

        if invalid_domain:
            errors.append(
                f"Có {len(invalid_domain)} đỉnh nhận màu không hợp lệ (< 1 hoặc không phải số nguyên): {invalid_domain[:5]}"
            )

        # 3. Kiểm tra ràng buộc khoảng cách cạnh |c(u) - c(v)| >= w
        violated_edges = []
        for edge in graph.get_edges():
            u_id, v_id, w = edge.u.id, edge.v.id, edge.weight
            if u_id not in colors or v_id not in colors:
                continue  # Đã báo lỗi thiếu đỉnh ở trên

            c_u = colors[u_id]
            c_v = colors[v_id]
            if not (isinstance(c_u, int) and isinstance(c_v, int)):
                continue

            diff = abs(c_u - c_v)
            if diff < w:
                violated_edges.append((u_id, v_id, w, c_u, c_v, diff))

        if violated_edges:
            sample = violated_edges[:5]
            sample_str = "; ".join(
                f"({u},{v}, w={w}): |{cu} - {cv}| = {diff} < {w}"
                for u, v, w, cu, cv, diff in sample
            )
            errors.append(
                f"Có {len(violated_edges)} cạnh vi phạm ràng buộc bandwidth: {sample_str}"
                + ("..." if len(violated_edges) > 5 else "")
            )

        # Tính span thực tế
        valid_colors = [c for vid, c in colors.items() if vid in vertex_ids and isinstance(c, int) and c >= 1]
        actual_span = max(valid_colors) if valid_colors else None

        # 4. Kiểm tra expected_span nếu được truyền vào
        if expected_span is not None and actual_span is not None:
            if actual_span != expected_span:
                errors.append(
                    f"Span thực tế ({actual_span}) không khớp với expected_span ({expected_span})."
                )

        is_valid = len(errors) == 0
        return ValidationResult(is_valid=is_valid, span=actual_span, errors=errors)

    @classmethod
    def is_valid(
        cls,
        graph: Graph,
        colors: dict[int, int] | None,
        max_span: int | None = None,
    ) -> bool:
        """Hàm tiện ích trả về True/False nhanh."""
        return cls.validate(graph, colors, max_span=max_span).is_valid
