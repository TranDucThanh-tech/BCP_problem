# Hướng dẫn tích hợp Solver Backend mới (Adding a New Solver Backend)

Tài liệu này hướng dẫn cách mở rộng dự án với các SAT solver hoặc solver ngoài (MIP, CP khác).

---

## 1. Tích hợp SAT Backend mới

Mọi backend giải SAT cần tuân thủ giao diện trừu tượng `SATBackend` trong `src/solvers/cnf/sat_backend.py`:

```python
from src.solvers.cnf.sat_backend import SATBackend


class CustomSATBackend(SATBackend):
    def __init__(self, **kwargs):
        # Khởi tạo tiến trình solver hoặc thư viện C-binding
        pass

    def add_clause(self, clause: list[int]) -> None:
        """Nạp 1 mệnh đề vào solver."""
        pass

    def add_clauses(self, clauses: list[list[int]]) -> None:
        """Nạp danh sách mệnh đề vào solver."""
        pass

    def solve(self, assumptions: list[int] | None = None) -> bool:
        """Giải công thức SAT có hoặc không có giả định assumptions."""
        pass

    def get_model(self) -> list[int] | None:
        """Trả về model phép gán biến (danh sách literal dương/âm)."""
        pass

    def get_statistics(self) -> dict[str, Any]:
        """Trả về thống kê nội bộ (conflicts, decisions, propagations, memory)."""
        return {"conflicts": ..., "decisions": ...}

    def delete(self) -> None:
        """Thu hồi bộ nhớ và dọn dẹp tiến trình."""
        pass

    @property
    def is_incremental(self) -> bool:
        """Cho biết backend có hỗ trợ cơ chế giả định tăng dần (IPASIR assumptions) hay không."""
        return True
```

---

## 2. Tích hợp họ Solver mới (Solver Family)

Nếu muốn tích hợp một công nghệ solver hoàn toàn mới (ví dụ họ `mip` cho Gurobi/CPLEX):

### Bước 1: Kế thừa `BCPSolver`
Cài đặt lớp solver thừa kế từ `BCPSolver` trong `src/solvers/`:
```python
from src.solvers.bcp_solver import BCPSolver, SolveResult


class GurobiBCPSolver(BCPSolver):
    def run(self) -> SolveResult:
        # Xây dựng mô hình MIP, giải và trả về SolveResult
        return SolveResult(span=..., ends=..., proven_optimal=True)
```

### Bước 2: Tạo `SolverFamily` và đăng ký
Tạo họ solver mới trong `src/solvers/mip/mip_family.py`:
```python
from src.solvers.family import SolverFamily, SolverFamilyFactory


@SolverFamilyFactory.register("mip")
class MipFamily(SolverFamily):
    @classmethod
    def add_arguments(cls, parser):
        g = parser.add_argument_group("mip")
        g.add_argument("--mip-solver", default="gurobi")

    @classmethod
    def create(cls, strategy, graph, ub, lb, args):
        # Trả về solver tương ứng
        return ...

    @classmethod
    def strategies(cls):
        return ["direct", "order"]
```

### Bước 3: Đăng ký trong `src/solvers/__init__.py`
Import package mới để tự động nạp vào Factory khi chạy CLI hoặc benchmark.
