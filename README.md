# BCP_problem: Nền tảng nghiên cứu & giải bài toán Bandwidth Coloring Problem bằng SAT

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Tests](https://img.shields.io/badge/tests-84%20passed-brightgreen.svg)]()
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)]()

`BCP_problem` là nền tảng nghiên cứu thực nghiệm dành cho bài toán **Tô màu đồ thị có dải thông (Bandwidth Coloring Problem - BCP)**. Dự án cung cấp một khung làm việc (framework) hoàn chỉnh, có khả năng mở rộng cao để mô hình hóa, mã hóa mệnh đề logic (SAT encodings), giải tăng dần với giả định (Incremental SAT with assumptions), phá đối xứng (symmetry breaking) và so sánh hiệu năng trực tiếp với Quy hoạch ràng buộc (Constraint Programming - OR-Tools CP-SAT).

---

## 1. Bài toán Bandwidth Coloring Problem (BCP) là gì?

Cho một đồ thị vô hướng $G = (V, E)$, mỗi cạnh $e = (u, v) \in E$ có một trọng số nguyên dương $w_{uv} > 0$ (dải thông yêu cầu).

- **Miền màu:** Mỗi đỉnh $v \in V$ nhận một màu $c(v) \in \{1, 2, \dots, K\}$.
- **Ràng buộc dải thông:** Với mọi cạnh $(u, v) \in E$:
  $$|c(u) - c(v)| \ge w_{uv}$$
- **Mục tiêu:** Tối thiểu hóa độ rộng dải màu sử dụng (**span**):
  $$\min K = \max_{v \in V} c(v)$$

Khi mọi $w_{uv} = 1$, bài toán trở thành bài toán tô màu đồ thị cổ điển (Vertex Coloring Problem - VCP).

> 📖 Xem chi tiết định nghĩa toán học tại: [docs/overview.md](docs/overview.md)

---

## 2. Tính năng nổi bật

- **5 Bộ mã hóa SAT chuyên dụng:**
  - `sequential_counter`: Mã hóa biến gán $X_{v,c}$ kết hợp bộ đếm tuần tự Sinz.
  - `order` (1G): Mã hóa thứ tự thuần túy trên biến $G_{v,c} \iff c(v) \ge c$ (tiết kiệm biến nhất).
  - `order_2` (2G): Mã hóa thứ tự lai giữa $X_{v,c}$ và $G_{v,c}$, rút ngắn mệnh đề khoảng cách xuống 3 literal.
  - `ladder`: Mã hóa cửa sổ trượt (sliding window) kích thước $w$, cắt giảm số mệnh đề mỗi cạnh từ $K$ xuống $K - w + 1$.
  - `ladder_2`: Mã hóa cửa sổ trượt lai, co thành mệnh đề xung đột 2 literal khi $w=1$.
  *(Xem chi tiết: [docs/sat-encodings.md](docs/sat-encodings.md))*
- **Giải tăng dần (Incremental SAT Solving):**
  - Xây dựng công thức CNF cơ sở một lần duy nhất tại cận trên (UB).
  - Thử nghiệm các giá trị span $k$ qua biến chọn giả định (selector assumption literal $L_k$).
  - Giữ nguyên các mệnh đề học (learned clauses) giữa các lần giải, tăng tốc độ hội tụ vượt trội.
  *(Xem chi tiết: [docs/solver-strategies.md](docs/solver-strategies.md))*
- **Phá đối xứng toán học chặt chẽ (Symmetry Breaking):**
  - *Phá đối xứng tịnh tiến:* $\bigvee_{v \in V} c(v) = 1$.
  - *Phá đối xứng đảo ngược:* $f(u) + w \le f(v)$ trên cạnh nặng nhất, bảo toàn tính tối ưu bất biến theo span $K$.
- **Thẩm định nghiệm độc lập (`BCPValidator`):**
  - Kiểm tra bao phủ đỉnh, miền giá trị màu $c(v) \ge 1$, vi phạm khoảng cách cạnh và đối chiếu span độc lập với mọi solver.
- **Tích hợp Constraint Programming:**
  - Solver `cp:cpsat` dựa trên OR-Tools CP-SAT làm baseline so sánh đa phương pháp.
- **Hệ thống Benchmark & Kiểm thử tự động:**
  - 84 bài kiểm thử tự động (`pytest`) đối chiếu trực tiếp với bộ giải vét cạn (brute-force ground truth).
  - Benchmark tự động chạy đa tiến trình, quản lý timeout, tự động dọn dẹp và xuất file CSV chi tiết.

---

## 3. Cấu trúc thư mục

```
BCP_problem/
├── data/                   # Tập dữ liệu benchmark chuẩn (.col: GEOM, c21, c25, c55)
├── docs/                   # Hệ thống tài liệu kỹ thuật chi tiết
│   ├── overview.md         # Tổng quan toán học và miền màu
│   ├── architecture.md     # Kiến trúc hệ thống và luồng thực thi
│   ├── sat-encodings.md    # Phân tích chi tiết 5 bộ mã hóa SAT
│   ├── solver-strategies.md# So sánh Plain vs Incremental SAT, chiến lược tìm kiếm
│   ├── experiments.md      # Hướng dẫn chạy benchmark và schema CSV
│   ├── adding-new-encoding.md # Hướng dẫn từng bước thêm BCP encoder mới
│   ├── adding-new-solver.md   # Hướng dẫn tích hợp SAT/MIP/CP backend mới
│   └── current-problem.md  # Hạn chế hiện tại và hướng nghiên cứu mở rộng
├── src/
│   ├── bcp/                # Mô hình BCPProblem và bộ thẩm định BCPValidator
│   ├── data_reader/        # Đọc dữ liệu DIMACS .col và 'p band'
│   ├── encoders/           # Mã hóa BCP và Cardinality (ALO/AMO)
│   ├── graph/              # Cấu trúc Graph, Vertex, Edge
│   ├── solvers/            # Các solver (cnf: plain, incremental; cp: cpsat)
│   ├── variables/          # Quản lý ánh xạ biến SAT (VariableManager)
│   └── experiments/        # Benchmark runner và công cụ vẽ đồ thị
└── tests/                  # Bộ kiểm thử tự động (unit tests, brute-force comparison)
```

> 📖 Xem chi tiết kiến trúc và pipeline thực thi tại: [docs/architecture.md](docs/architecture.md)

---

## 4. Cài đặt môi trường

Dự án yêu cầu **Python 3.10 trở lên** (đã kiểm chứng hoạt động tốt trên Python 3.14).

Cài đặt các thư viện phụ thuộc:
```bash
pip install python-sat ortools pytest pandas matplotlib
```

---

## 5. Hướng dẫn sử dụng nhanh (Quickstart)

### 5.1. Chạy toàn bộ bài kiểm thử tự động
```bash
pytest tests/ -v
```
Toàn bộ 84 bài kiểm thử sẽ chạy trong vòng chưa đến 1 giây, xác nhận tính đúng đắn của toàn bộ mô-đun đồ thị, validator, biến, 5 bộ mã hóa và các solver.

### 5.2. Chạy giải một đồ thị đơn lẻ
Chạy solver SAT tăng dần (Incremental SAT) với bộ mã hóa `ladder`:
```bash
python -m src.experiments.benchmark --data data/c21_1_d1.col --solvers cnf:incremental:encoder=ladder
```

### 5.3. So sánh đối đầu giữa các phương pháp
So sánh giữa **SAT tăng dần**, **SAT giải lại từ đầu (plain)** và **OR-Tools CP-SAT**:
```bash
python -m src.experiments.benchmark \
    --data data/c21_1_d1.col data/GEOM20.col \
    --solvers cnf:incremental:encoder=ladder cnf:plain:encoder=ladder cp:cpsat \
    --timeout 30
```

### 5.4. Bật / Tắt tính năng phá đối xứng
```bash
# Tắt phá đối xứng để đánh giá ảnh hưởng (ablation study):
python -m src.experiments.benchmark --data data/c21_1_d1.col --solvers cnf:incremental --no-symmetry-breaking
```

> 📖 Xem toàn bộ danh sách tham số và schema file CSV kết quả tại: [docs/experiments.md](docs/experiments.md)

---

## 6. Sơ đồ tài liệu hướng dẫn (Documentation Index)

Để tìm hiểu sâu hơn, vui lòng tham khảo các tài liệu chuyên đề:

| Tài liệu | Nội dung chính |
|---|---|
| 📘 [**docs/overview.md**](docs/overview.md) | Phát biểu bài toán BCP, miền màu $[1, K]$, ràng buộc dải thông, cận dưới và cận trên ban đầu. |
| 🏗️ [**docs/architecture.md**](docs/architecture.md) | Kiến trúc thành phần, sơ đồ luồng thực thi (pipeline) và ranh giới trách nhiệm giữa các mô-đun. |
| 🔠 [**docs/sat-encodings.md**](docs/sat-encodings.md) | Công thức logic, kích thước mệnh đề, bảng so sánh và cơ chế phá đối xứng của cả 5 bộ mã hóa. |
| ⚙️ [**docs/solver-strategies.md**](docs/solver-strategies.md) | Cơ chế assumptions trong Incremental SAT, thuật toán tìm kiếm tuyến tính giảm dần và các điểm mở rộng tương lai. |
| 📊 [**docs/experiments.md**](docs/experiments.md) | Hướng dẫn benchmark toàn diện, bảng tham số CLI, cấu trúc cột kết quả CSV và tính tái lập thực nghiệm. |
| ➕ [**docs/adding-new-encoding.md**](docs/adding-new-encoding.md) | Hướng dẫn 5 bước bổ sung một bộ mã hóa BCP mới vào hệ thống kèm mã nguồn mẫu. |
| 🔌 [**docs/adding-new-solver.md**](docs/adding-new-solver.md) | Hướng dẫn mở rộng SAT Backend trừu tượng (`SATBackend`) hoặc tích hợp thêm Solver MIP/CP. |
| ⚠️ [**docs/current-problem.md**](docs/current-problem.md) | Phân tích hạn chế của cận dưới cạnh hiện tại ($\text{LB}_{\text{edge}}$) và định hướng cải tiến (Clique bounds). |

---

## 7. Giấy phép (License)

Dự án được phân phối dưới giấy phép mã nguồn mở MIT License.
