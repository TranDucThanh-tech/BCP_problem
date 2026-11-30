from abc import ABC, abstractmethod
from src.bcp.bcp_problem import BCPProblem
from src.variables.variable_manager import VariableManager


class BCPEncoder(ABC):
    def __init__(self, bcp_problem: BCPProblem):
        self.bcp_problem = bcp_problem
        self.vm = VariableManager()
        self.cardinality_encoder = None  # Sẽ được thiết lập trong các lớp con

    def encode(self) -> list[list[int]]:
        clauses = []
        clauses.extend(self.encode_vertex_constraint())
        clauses.extend(self.encode_distance_constraint())
        return clauses

    def get_var(self, key):
        return self.vm.get_var(key)

    @abstractmethod
    def encode_vertex_constraint(self) -> list[list[int]]:
        pass

    @abstractmethod
    def encode_distance_constraint(self) -> list[list[int]]:
        pass

    @abstractmethod
    def span_assumptions(self, k: int) -> list[int] | None:
        """Literal ép span <= k. Trả None nếu k chắc chắn UNSAT."""
        pass

    @abstractmethod
    def encode_symmetry_breaking(self) -> list[list[int]]:
        """Các mệnh đề phụ trợ để giảm đối xứng. Mặc định không có."""
        pass

    @abstractmethod
    def decode_ends(self, model: set[int]) -> dict[int, int]:
        """Giải mã model từ SAT solver thành kết quả bài toán."""
        pass

    def encode_bound_constraint(self) -> list[list[int]]:
        """Clause phụ trợ cho span bound (độc lập với K). Mặc định không có."""
        return []

    def number_of_clauses(self) -> int:
        return len(self.encode())

    def number_of_variables(self) -> int:
        return self.vm.number_of_variables()