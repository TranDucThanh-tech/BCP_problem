# Kiến trúc hệ thống (Architecture)

## 1. Cấu trúc mô-đun

```
src/
├── graph/                  # Cấu trúc dữ liệu đồ thị (Graph, Vertex, Edge)
├── data_reader/            # Bộ đọc dữ liệu chuẩn DIMACS (.col) và 'p band'
├── variables/              # Quản lý ánh xạ định danh biến SAT (VariableManager)
├── bcp/                    # Mô hình bài toán BCP và bộ thẩm định độc lập
│   ├── bcp_problem.py      # Chứa Graph và Span mục tiêu
│   └── bcp_validator.py    # Kiểm tra tính hợp lệ của lời giải (Single Source of Truth)
├── encoders/               # Các thuật toán mã hóa sang CNF
│   ├── cardinality/        # Bộ mã hóa ALO/AMO cơ sở (Pairwise, SequentialCounter, Order)
│   └── bcp_problem/        # Bộ mã hóa BCP (sequential_counter, order, order_2, ladder, ladder_2)
├── solvers/                # Các solver giải bài toán BCP
│   ├── bcp_solver.py       # Lớp trừu tượng BCPSolver và kết quả SolveResult
│   ├── registry.py         # Cơ chế Registry mẫu thiết kế Factory
│   ├── family.py           # Phân họ solver (cnf, cp)
│   ├── cnf/                # Họ solver SAT (Plain, Incremental, SATBackend)
│   └── cp/                 # Họ solver CP (OR-Tools CP-SAT)
└── experiments/            # Benchmark và công cụ trực quan hóa
    ├── benchmark.py        # Framework chạy đa tiến trình, quản lý timeout
    └── plot.py             # Vẽ đồ thị so sánh kết quả
```

---

## 2. Luồng thực thi chi tiết (Execution Pipeline)

```mermaid
flowchart TD
    A["File đồ thị (.col / .txt)"] --> B["GraphReader.read()"]
    B --> C["Cấu trúc Graph"]
    C --> D["Tính LB (Edge bound) & UB (Greedy coloring)"]
    D --> E["SolverFamilyFactory.create(family, strategy, ...)"]
    
    subgraph CNF_Solving ["Họ giải CNF SAT"]
        E -->|cnf:plain| F1["PlainBCPSolver"]
        E -->|cnf:incremental| F2["IncrementalBCPSolver"]
        
        F1 --> G1["Vòng lặp giảm K:<br>Mỗi bước mã hóa lại với span=k"]
        F2 --> G2["Chuẩn bị 1 lần với span=UB:<br>Giải với assumption L_k"]
        
        G1 --> H["SAT Backend / PySAT (CaDiCaL, Glucose)"]
        G2 --> H
        
        H -->|SAT| I["Decode Model sang {vertex_id: color}<br>Cập nhật best_span, k = best_span - 1"]
        H -->|UNSAT| J["Chứng minh tối ưu: Optimal Span = best_span"]
        I --> G1
        I --> G2
    end
    
    subgraph CP_Solving ["Họ giải Constraint Programming"]
        E -->|cp:cpsat| K1["CpSatBCPSolver"]
        K1 --> K2["Xây dựng CpModel (IntVar màu + BoolVar hướng)"]
        K2 --> K3["CpSolver.Solve() -> Minimize(span)"]
    end
    
    J --> L["BCPValidator.validate(graph, colors)"]
    K3 --> L
    L --> M["Ghi nhận số liệu: Span, CPU/Wall time, Vars, Clauses -> CSV"]
```

---

## 3. Ranh giới và Trách nhiệm giữa các thành phần

1. **BCPEncoder và VariableManager:**
   - `BCPEncoder` chịu trách nhiệm tạo ra các mệnh đề logic CNF và ánh xạ ngữ nghĩa bài toán sang các khóa băm (ví dụ: `("X", v, c)` hoặc `("G", v, c)`).
   - `VariableManager` chịu trách nhiệm duy nhất là quản lý ánh xạ hai chiều giữa khóa băm và số nguyên dương (SAT literal ID), đảm bảo không cấp phát trùng lặp biến.
2. **BCPEncoder và Solver:**
   - Encoder không tương tác trực tiếp với solver; encoder chỉ xuất ra danh sách mệnh đề tĩnh (`encode()`), giả định giảm span (`span_assumptions(k)`), và giải mã mô hình nghiệm (`decode_ends(model)`).
   - Solver điều phối việc nạp mệnh đề, gọi thuật toán tìm kiếm và quản lý vòng đời solver tăng dần.
3. **BCPValidator độc lập:**
   - Thẩm định trực tiếp trên đồ thị gốc và dict màu. Không phụ thuộc vào bất kỳ giả định hay biến nội bộ nào của SAT/CP.
