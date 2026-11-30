from abc import ABC, abstractmethod


class MipBackend(ABC):
    """Giao diện trừu tượng cho MIP solver backend.

    Tách biệt mô hình MIP của BCP khỏi thư viện giải cụ thể (Gurobi, CPLEX).
    Biến là đối tượng do add_var trả về; mỗi số hạng trong terms là cặp (biến, hệ số).
    """

    BINARY, INTEGER, CONTINUOUS = "B", "I", "C"

    @abstractmethod
    def add_var(self, name: str, lb: float, ub: float, kind: str):
        """Thêm một biến có miền [lb, ub] và kiểu kind, trả về đối tượng biến."""
        pass

    @abstractmethod
    def add_constraint(self, terms: list[tuple], sense: str, rhs: float) -> None:
        """Thêm ràng buộc sum(hệ số * biến) <sense> rhs, với sense là '<=', '>=' hoặc '=='."""
        pass

    @abstractmethod
    def minimize(self, terms: list[tuple]) -> None:
        """Đặt mục tiêu min sum(hệ số * biến)."""
        pass

    @abstractmethod
    def solve(self, time_limit: float | None, workers: int) -> str:
        """Giải mô hình trong time_limit giây (None: không giới hạn) với workers luồng.

        Trả về:
            "optimal"  nếu chứng minh được tối ưu.
            "feasible" nếu có nghiệm nhưng chưa chứng minh tối ưu (hết giờ).
            "none"     nếu không có nghiệm.
        """
        pass

    @abstractmethod
    def get_value(self, var) -> float:
        """Trả về giá trị của biến trong nghiệm tốt nhất (chỉ gọi khi solve có nghiệm)."""
        pass

    @abstractmethod
    def delete(self) -> None:
        """Giải phóng tài nguyên solver (bộ nhớ, license)."""
        pass
