# Tổng quan bài toán Bandwidth Coloring Problem (BCP)

## 1. Mục đích dự án
Dự án `BCP_problem` là nền tảng nghiên cứu và thực nghiệm các phương pháp tối ưu hóa chính xác cho bài toán Tô màu đồ thị có dải thông (**Bandwidth Coloring Problem - BCP**). Hệ thống tập trung vào việc nghiên cứu, so sánh và mở rộng các kỹ thuật:
- Mã hóa SAT (SAT Encodings).
- Giải SAT tăng dần (Incremental SAT Solving với Assumptions).
- Phá đối xứng (Symmetry Breaking).
- Đối sánh thực nghiệm với Quy hoạch ràng buộc (Constraint Programming - OR-Tools CP-SAT) và Quy hoạch nguyên (MIP).

---

## 2. Phát biểu toán học

Cho một đơn đồ thị vô hướng $G = (V, E)$, trong đó mỗi cạnh $e = (u, v) \in E$ được gán một trọng số nguyên dương $w_{uv} > 0$ đại diện cho dải thông (khoảng cách tối thiểu giữa các màu).

### 2.1. Biến quyết định
Mỗi đỉnh $v \in V$ được gán một màu số nguyên $c(v)$.

### 2.2. Quy ước miền màu (Color Domain Convention)
Trong toàn bộ dự án này, miền màu tuân theo chuẩn toán học:
$$c(v) \in \{1, 2, \dots, K\} \quad \forall v \in V$$
- Màu nhỏ nhất hợp lệ là **1** (không sử dụng màu 0 trong biểu diễn bài toán gốc).
- $K$ là số màu khả dụng (cận trên của dải màu).

### 2.3. Ràng buộc dải thông (Bandwidth Constraints)
Với mọi cạnh $(u, v) \in E$ có trọng số $w_{uv}$:
$$|c(u) - c(v)| \ge w_{uv}$$
Nghĩa là hai đỉnh kề nhau không những không được cùng màu (trường hợp $w_{uv} = 1$ tương đương tô màu đồ thị cổ điển VCP), mà khoảng cách giữa hai màu phải đạt tối thiểu $w_{uv}$.

### 2.4. Hàm mục tiêu
Mục tiêu là tìm một phép gán màu hợp lệ sao cho màu lớn nhất được sử dụng là nhỏ nhất (tối thiểu hóa độ rộng dải màu - span):
$$\min K = \max_{v \in V} c(v)$$
Điểm tối ưu được ký hiệu là $K^*$.

---

## 3. Cận dưới và Cận trên

1. **Cận dưới tầm thường (Trivial Lower Bound):**
   Với mỗi cạnh $(u, v)$ có trọng số $w_{uv}$, do $c(u) \ge 1$ và $c(v) \ge c(u) + w_{uv}$, span tối thiểu phải là:
   $$\text{LB}_{\text{edge}} = \max_{(u,v) \in E} w_{uv} + 1$$
2. **Cận trên tham lam (Greedy Upper Bound):**
   Được xác định bằng thuật toán tô màu tham lam theo thứ tự bậc giảm dần: mỗi đỉnh lần lượt nhận màu nguyên dương nhỏ nhất không xung đột với các đỉnh kề đã tô trước đó.
