# Hướng dẫn thêm bộ mã hóa SAT mới (Adding a New SAT Encoding)

Tài liệu này hướng dẫn từng bước quy trình bổ sung một bộ mã hóa CNF mới cho bài toán BCP vào dự án.

---

## Quy trình 5 bước

### Bước 1: Tạo file mã hóa mới
Tạo file trong thư mục `src/encoders/bcp_problem/`, ví dụ `bcp_direct_encoder.py`.

### Bước 2: Kế thừa lớp trừu tượng `BCPEncoder`
Lớp mới phải kế thừa `BCPEncoder` và đăng ký với Factory bằng decorator `@BCPEncoderFactory.register("tên_encoder")`:

```python
from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder import BCPEncoder
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory


@BCPEncoderFactory.register("direct")
class BCPDirectEncoder(BCPEncoder):
    def __init__(self, bcp_problem: BCPProblem):
        super().__init__(bcp_problem)
        self.graph = bcp_problem.get_graph()
        self.span = bcp_problem.get_span()

    def encode_vertex_constraint(self) -> list[list[int]]:
        """Mã hóa ràng buộc mỗi đỉnh nhận đúng một màu (Exactly-One)."""
        clauses = []
        # Triển khai ALO + AMO cho từng đỉnh
        return clauses

    def encode_distance_constraint(self) -> list[list[int]]:
        """Mã hóa ràng buộc dải thông |c(u) - c(v)| >= w."""
        clauses = []
        # Triển khai mệnh đề cấm các cặp màu vi phạm
        return clauses

    def span_assumptions(self, k: int) -> list[int] | None:
        """Tập literal ép span <= k phục vụ giải tăng dần."""
        if k >= self.span:
            return []
        if k < 1:
            return None
        # Trả về danh sách literal
        return [...]

    def decode_ends(self, model: set[int]) -> dict[int, int]:
        """Giải mã model (tập literal dương) thành dict {vertex_id: color}."""
        return {v.id: ... for v in self.graph.get_vertices()}
```

### Bước 3: Đảm bảo tính độc lập thứ tự gọi
Không được giả định `encode_vertex_constraint()` luôn được gọi trước `encode_distance_constraint()`. Khởi tạo cấu trúc dữ liệu hoặc hỗ trợ nạp lười (lazy initialization) nếu phương thức này cần dữ liệu của phương thức kia.

### Bước 4: Khai báo trong `src/encoders/bcp_problem/__init__.py`
Thêm import để Factory tự động nạp lớp khi khởi động:
```python
from . import bcp_direct_encoder
```

### Bước 5: Viết bài kiểm thử (Testing)
Thêm tên encoder mới vào danh sách `ALL_ENCODERS` trong:
- `tests/test_encoders.py` (kiểm tra tính nhất quán API và độc lập thứ tự).
- `tests/test_reference_bruteforce.py` (kiểm tra tính đúng đắn so với brute-force reference).
- `tests/test_solvers.py` (kiểm tra tính tối ưu với Plain và Incremental solver).

Chạy kiểm thử:
```bash
python -m pytest tests/ -k direct
```
