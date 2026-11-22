# BCP_problem: Nền tảng nghiên cứu & giải bài toán Bandwidth Coloring Problem bằng SAT

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Tests](https://img.shields.io/badge/tests-127%20passed-brightgreen.svg)]()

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
- **Phase 2 Pipeline Cải tiến Toàn diện:**
  - *Tiền xử lý đồ thị (Static & K-dependent Preprocessing):* Tách đỉnh cô lập, phân rã thành phần liên thông, phát hiện sớm các span bất khả thi mà không cần gọi solver SAT.
  - *Thu hẹp miền biến (Domain-based Variable Reduction):* Tính toán cửa sổ cấm $[K - w + 1, w]$ cho các cạnh kề, thu gọn miền biến và giảm tới 70% số biến Boolean.
  - *Cận dưới Clique (Clique-based Lower Bound):* Tìm clique cực đại bằng heuristic tham lam, nâng độ chặt của cận dưới $LB$ lên bằng chính span tối ưu.
  - *Heuristics tham lam đa tiêu chí & Tìm kiếm cục bộ (Greedy & Local Search):* Hỗ trợ sắp xếp đỉnh theo bậc, trọng số lớn nhất, trọng số tích luỹ, và BCP DSATUR động; tinh chỉnh bằng Local Search 1-opt/2-opt giúp hạ cận trên UB trong mili-giây.
  - *Các chiến lược tối ưu hoá span:* Tìm kiếm nhị phân (Binary Search), Tìm kiếm từ dưới lên (Bottom-up), và Tìm kiếm phi mã mũ (Galloping Search) trên giao diện `FeasibilityChecker` thống nhất.
  - *Cấu hình tập trung bằng YAML:* Kiểm soát toàn bộ luồng thực thi qua `configs/bcp.yaml`.
  - *Solver tích hợp `cnf:phase2`:* Tự động điều phối toàn bộ pipeline tiền xử lý -> cận -> tìm kiếm -> tái tạo nghiệm.
- **Tích hợp Constraint Programming:**

  - Solver `cp:cpsat` dựa trên OR-Tools CP-SAT làm baseline so sánh đa phương pháp.
- **Hệ thống Benchmark & Kiểm thử tự động:**
  - 84 bài kiểm thử tự động (`pytest`) đối chiếu trực tiếp với bộ giải vét cạn (brute-force ground truth).
  - Benchmark tự động chạy đa tiến trình, quản lý timeout, tự động dọn dẹp và xuất file CSV chi tiết.

---

## 3. Cấu trúc thư mục

```
BCP_problem/
├── configs/                # Cấu hình trung tâm cho pipeline giải BCP (bcp.yaml)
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
├── results/                # Kết quả benchmark và báo cáo Phase 2 (phase2_benchmark_report.md)
├── src/
│   ├── bcp/                # Mô hình BCPProblem và bộ thẩm định BCPValidator
│   ├── bounds/             # Cận dưới (Clique LB), tham lam đa tiêu chí, Local Search, Initial Solution
│   ├── config/             # Nạp và kiểm định cấu hình YAML (BCPConfig)
│   ├── data_reader/        # Đọc dữ liệu DIMACS .col và 'p band'
│   ├── encoders/           # Mã hóa BCP và Cardinality (ALO/AMO)
│   ├── experiments/        # Benchmark runner và script chạy 8 bài thực nghiệm Phase 2
│   ├── graph/              # Cấu trúc Graph, Vertex, Edge
│   ├── preprocessing/      # Tiền xử lý đồ thị tĩnh và tiền xử lý phụ thuộc span K
│   ├── reduction/          # Quản lý thu hẹp miền màu và sinh mệnh đề đơn (DomainManager)
│   ├── search/             # Giao diện FeasibilityChecker và các thuật toán Binary, Bottom-up, Galloping Search
│   ├── solvers/            # Các solver (cnf: plain, incremental, phase2; cp: cpsat)
│   └── variables/          # Quản lý ánh xạ biến SAT (VariableManager)
└── tests/                  # 127 bài kiểm thử tự động (unit tests, brute-force comparison)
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
Toàn bộ 127 bài kiểm thử sẽ chạy trong vòng ~1 giây, xác nhận tính đúng đắn của toàn bộ mô-đun đồ thị, validator, biến, 5 bộ mã hóa, các thuật toán cận, tìm kiếm và solver Phase 2.

### 5.2. Chạy Solver Phase 2 tích hợp (Toàn bộ pipeline)
Chạy solver Phase 2 với cấu hình trung tâm `configs/bcp.yaml` trên một đồ thị:
```bash
python -m src.experiments.benchmark --data data/GEOM20.col --solvers cnf:phase2 --config configs/bcp.yaml
```

### 5.3. Chạy 8 bài thực nghiệm Phase 2 (Benchmark Suite)
Chạy tự động toàn bộ 8 bài thử nghiệm thực nghiệm Phase 2 và tự động xuất file báo cáo Markdown:
```bash
python src/experiments/run_phase2_experiments.py
```
*(Kết quả chi tiết được lưu trong `results/phase2/phase2_benchmark_report.md` và các file CSV tương ứng)*

### 5.4. Chạy giải một đồ thị đơn lẻ bằng Incremental SAT
Chạy solver SAT tăng dần (Incremental SAT) với bộ mã hóa `ladder`:
```bash
python -m src.experiments.benchmark --data data/c21_1_d1.col --solvers cnf:incremental:encoder=ladder
```

### 5.5. So sánh đối đầu giữa các phương pháp
So sánh giữa **SAT Phase 2**, **SAT tăng dần**, **SAT giải lại từ đầu (plain)** và **OR-Tools CP-SAT**:
```bash
python -m src.experiments.benchmark \
    --data data/c21_1_d1.col data/GEOM20.col \
    --solvers cnf:phase2 cnf:incremental:encoder=ladder cnf:plain:encoder=ladder cp:cpsat \
    --timeout 30
```

### 5.6. Bật / Tắt tính năng phá đối xứng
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
