"""Chạy benchmark với các encoder có phá đối xứng (tên <encoder>_sb), không sửa code cũ.

Đặt tại src/experiments/benchmark_sb.py, chạy từ thư mục gốc dự án:
    python -m src.experiments.benchmark_sb --data data/ \
        --solvers cnf:plain:encoder=ladder_sb --timeout 3600
"""
from src.experiments import benchmark          # nạp và đăng ký các encoder gốc
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory

BASES = ["order", "order_2", "sequential_counter", "staircase_aux", "ladder", "ladder_2"]


def with_symmetry(base):
    class SymmetryBreaking(base):
        # Solver gọi hàm này sau mệnh đề đỉnh và khoảng cách.
        def encode_bound_constraint(self):
            return super().encode_bound_constraint() + self.encode_symmetry_breaking()

    SymmetryBreaking.__name__ = base.__name__ + "SB"
    return SymmetryBreaking


for name in BASES:
    base = BCPEncoderFactory._registry[name]
    BCPEncoderFactory.register(name + "_sb")(with_symmetry(base))


if __name__ == "__main__":
    benchmark.main()