# Chiến lược giải và Tìm kiếm tối ưu (Solver Strategies)

## 1. Plain SAT vs. Incremental SAT

```mermaid
graph TD
    subgraph Plain_SAT ["Plain SAT (Giải độc lập)"]
        P1["Nhận span = k"] --> P2["Khởi tạo encoder mới"]
        P2 --> P3["Tạo toàn bộ CNF cho span = k"]
        P3 --> P4["Khởi tạo PySAT Solver mới"]
        P4 --> P5["solve() -> Trả về nghiệm"]
        P5 --> P6["Hủy solver hoàn toàn"]
    end

    subgraph Incremental_SAT ["Incremental SAT (Giải tăng dần)"]
        I1["Nhận span = UB"] --> I2["Khởi tạo encoder 1 lần duy nhất"]
        I2 --> I3["Tạo CNF cơ sở với selector L_k"]
        I3 --> I4["Khởi tạo PySAT Solver 1 lần duy nhất"]
        I4 --> I5["solve(assumptions=[L_k])"]
        I5 --> I6["Giữ nguyên learned clauses"]
        I6 --> I7["Tiếp tục truy vấn với k' < k"]
    end
```

### So sánh kỹ thuật
- **Plain SAT:**
  - *Ưu điểm:* Mỗi lần giải là một bài toán độc lập, bộ nhớ được dọn sạch, solver có thể áp dụng toàn bộ kỹ thuật inprocessing/preprocessing mạnh nhất mà không bị giới hạn bởi giao diện tăng dần IPASIR.
  - *Nhược điểm:* Phải mã hóa lại và xây dựng lại mệnh đề ở mỗi giá trị $k$; mất toàn bộ các mệnh đề học (learned conflict clauses) từ các lần giải trước.
- **Incremental SAT:**
  - *Ưu điểm:* Tận dụng tối đa các mệnh đề học được giữa các truy vấn $k$; tốc độ giải vượt trội trên các đồ thị lớn và khó.
  - *Cơ chế:* Khởi tạo công thức tại $K = \text{UB}$. Khi muốn thử nghiệm span $k$, truyền giả định $L_k$. Khi $L_k = \text{True}$, bộ suy diễn lan truyền đơn vị (Unit Propagation) lập tức suy ra $c(v) \le k$ cho mọi đỉnh $v \in V$.

---

## 2. Thủ tục tối ưu hóa hiện tại: Tìm kiếm tuyến tính giảm dần (Linear Decreasing Search)

Thuật toán hiện tại trong `IterativeBCPSolver.run()` thực hiện như sau:

1. Thiết lập $k \leftarrow \text{UB}$, `best_span` $\leftarrow \text{None}$, `best_ends` $\leftarrow \text{None}$.
2. Trong khi $k \ge \text{LB}$:
   a. Gọi `solve_with_span_at_most(k)`.
   b. Nếu **SAT**:
      - Nhận nghiệm màu, tính `actual_span = max(ends.values())`.
      - Cập nhật `best_span = actual_span`, `best_ends = ends`.
      - Kích hoạt callback `on_improve` để lưu lại nghiệm tốt nhất phòng khi timeout.
      - Đặt bước nhảy: $k \leftarrow \text{best\_span} - 1$.
   c. Nếu **UNSAT**:
      - Dừng vòng lặp; nghiệm `best_span` được chứng minh là tối ưu toàn cục (`proven_optimal = True`).
3. Trả về `SolveResult(best_span, best_ends, proven_optimal)`.

---

## 3. Điểm mở rộng kiến trúc cho các chiến lược tương lai

Kiến trúc đã chuẩn bị sẵn sàng các ranh giới mở rộng:

1. **Tìm kiếm nhị phân (Binary Search over $K$):**
   Duy trì khoảng $[\text{LB}, \text{UB}]$. Thử nghiệm $k_{\text{mid}} = \lfloor (\text{LB} + \text{UB}) / 2 \rfloor$.
   - Nếu SAT: $\text{UB} \leftarrow k_{\text{found}}$.
   - Nếu UNSAT: $\text{LB} \leftarrow k_{\text{mid}} + 1$.
   Giảm số lượng truy vấn solver từ $O(\text{UB} - K^*)$ xuống còn $O(\log(\text{UB} - \text{LB}))$.
2. **Tìm kiếm tăng dần từ dưới lên (Bottom-Up Linear Search):**
   Bắt đầu từ $k = \text{LB}$ tăng dần lên. Mỗi bước không thỏa mãn là một chứng minh UNSAT. Khi gặp SAT đầu tiên, nghiệm đó chắc chắn là tối ưu.
3. **Tối ưu hóa Core-Guided (MaxSAT / PBO):**
   Khai thác tập xung đột không thỏa mãn tối thiểu (Unsatisfiable Core / MUS) từ backend để tự động sinh ra cận dưới cấu trúc chặt chẽ hơn trong quá trình giải.
