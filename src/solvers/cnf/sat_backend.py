from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class SATBackend(ABC):
    """Giao diện trừu tượng cho SAT solver backend.

    Tách biệt logic mã hoá BCP khỏi thư viện giải SAT cụ thể (PySAT, minisat binary, v.v.).
    Cho phép tích hợp nhiều backend khác nhau qua cùng một hợp đồng thống nhất.
    """

    @abstractmethod
    def add_clause(self, clause: list[int]) -> None:
        """Thêm một mệnh đề vào solver."""
        pass

    @abstractmethod
    def add_clauses(self, clauses: list[list[int]]) -> None:
        """Thêm danh sách mệnh đề vào solver."""
        pass

    @abstractmethod
    def solve(self, assumptions: list[int] | None = None) -> bool:
        """Giải công thức với tập assumptions tùy chọn.

        Trả về:
            True nếu SAT.
            False nếu UNSAT.
        """
        pass

    @abstractmethod
    def get_model(self) -> list[int] | None:
        """Trả về mô hình (phép gán biến) nếu công thức SAT, ngược lại None."""
        pass

    @abstractmethod
    def get_statistics(self) -> dict[str, Any]:
        """Trả về thống kê nội bộ của solver (conflicts, decisions, propagations, v.v.)."""
        pass

    @abstractmethod
    def delete(self) -> None:
        """Giải phóng tài nguyên solver."""
        pass

    @property
    @abstractmethod
    def is_incremental(self) -> bool:
        """Cho biết backend này có hỗ trợ giải tăng dần (incremental) không."""
        pass


class PySATBackend(SATBackend):
    """Backend thực thi qua thư viện PySAT (python-sat)."""

    def __init__(self, solver_name: str = "cadical153", bootstrap_with: list[list[int]] | None = None):
        self.solver_name = solver_name
        self._solver = None
        self._init_solver(bootstrap_with)

    def _init_solver(self, bootstrap_with: list[list[int]] | None = None) -> None:
        try:
            from pysat.solvers import Solver
        except ImportError as exc:
            raise ImportError(
                "Thư viện python-sat (pysat) chưa được cài đặt. "
                "Cài đặt bằng: pip install python-sat"
            ) from exc

        self._solver = Solver(name=self.solver_name, bootstrap_with=bootstrap_with or [])

    def add_clause(self, clause: list[int]) -> None:
        if self._solver is not None:
            self._solver.add_clause(clause)

    def add_clauses(self, clauses: list[list[int]]) -> None:
        if self._solver is not None:
            self._solver.append_formula(clauses)

    def solve(self, assumptions: list[int] | None = None) -> bool:
        if self._solver is None:
            raise RuntimeError("Solver đã bị đóng hoặc chưa được khởi tạo.")
        if assumptions is not None:
            return bool(self._solver.solve(assumptions=assumptions))
        return bool(self._solver.solve())

    def get_model(self) -> list[int] | None:
        if self._solver is None:
            return None
        return self._solver.get_model()

    def get_statistics(self) -> dict[str, Any]:
        if self._solver is None:
            return {}
        stats: dict[str, Any] = {}
        # Thu thập thống kê tích luỹ từ PySAT nếu solver hỗ trợ
        for method_name in ("accum_stats", "get_stats"):
            method = getattr(self._solver, method_name, None)
            if callable(method):
                try:
                    s = method()
                    if isinstance(s, dict):
                        stats.update(s)
                    elif hasattr(s, "__dict__"):
                        stats.update(vars(s))
                    break
                except Exception:
                    pass

        # Bổ sung các thuộc tính trực tiếp nếu có
        for attr in ("conflicts", "decisions", "propagations", "restarts"):
            val = getattr(self._solver, f"nof_{attr}", None) or getattr(self._solver, attr, None)
            if isinstance(val, (int, float)):
                stats[attr] = val

        return stats

    def delete(self) -> None:
        if self._solver is not None:
            try:
                self._solver.delete()
            except Exception:
                pass
            self._solver = None

    @property
    def is_incremental(self) -> bool:
        # Hầu hết solver trong PySAT (CaDiCaL, Glucose, MiniSat) đều hỗ trợ incremental qua IPASIR
        return True

    def __enter__(self) -> PySATBackend:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.delete()
