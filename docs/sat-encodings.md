# Phân tích các bộ mã hóa SAT (SAT Encodings)

Hệ thống hiện tại cài đặt 5 bộ mã hóa BCP kế thừa từ lớp cơ sở `BCPEncoder`.

---

## 1. Bảng so sánh tổng quan

| Tên bộ mã hóa | Loại biến chính | Kích thước mệnh đề khoảng cách | Số mệnh đề khoảng cách / cạnh | Số literal giả định (Assumption) |
|---|---|---|---|---|
| `sequential_counter` | $X_{v,c}$ và $R_{v,i}$ | 3 literal | $O(K)$ | $\|V\|$ literal |
| `order` (1G) | Chỉ $G_{v,c}$ | 4 literal | $K$ literal | 1 literal ($L_k$) |
| `order_2` (2G) | $X_{v,c}$ và $G_{v,c}$ | 3 literal | $K$ literal | 1 literal ($L_k$) |
| `ladder` | Chỉ $S_{v,c}$ | 4 literal | $K - w + 1$ literal | 1 literal ($L_k$) |
| `ladder_2` | $X_{v,c}$ và $G_{v,c}$ | 4 literal (2 khi $w=1$) | $K - w + 1$ literal | 1 literal ($L_k$) |

---

## 2. Chi tiết từng phương pháp

### 2.1. `sequential_counter` (Bộ đếm tuần tự)
- **Biến Boolean:**
  - $X_{v,c} \iff c(v) = c$, với $c \in \{1, \dots, K\}$.
  - $R_{v,i} \iff c(v) \le i$, với $i \in \{1, \dots, K-1\}$.
- **Ràng buộc đỉnh (Exactly-One):** Sử dụng bộ đếm tuần tự Sinz (Sequential Counter) với chuỗi prefix $R_{v,i}$.
- **Ràng buộc khoảng cách:**
  $$X_{u,l} \implies (c(v) > l + w - 1 \lor c(v) \le l - w) \equiv \neg X_{u,l} \lor \neg R_{v, l+w-1} \lor R_{v, l-w}$$
- **Ưu điểm:** Mệnh đề ngắn (3 literal).
- **Hạn chế:** Khi giải tăng dần, assumption cần $\|V\|$ literal ($[R_{v, k} \mid v \in V]$) thay vì 1 literal duy nhất.

### 2.2. `order` (Mã hóa thứ tự thuần túy - 1G)
- **Biến Boolean:** Chỉ dùng biến thứ tự $G_{v,c} \iff c(v) \ge c$ với $c \in \{2, \dots, K\}$. Không có biến $X_{v,c}$; $X_{v,l}$ được biểu diễn gián tiếp qua $G_{v,l} \land \neg G_{v,l+1}$.
- **Ràng buộc đỉnh:** Tính đơn điệu $\neg G_{v,c+1} \lor G_{v,c}$.
- **Ràng buộc khoảng cách:** Cấm cửa sổ $[l-w+1, l+w-1]$ trên đỉnh $v$:
  $$\neg G_{u,l} \lor G_{u,l+1} \lor \neg G_{v,l-w+1} \lor G_{v,l+w}$$
- **Ưu điểm:** Số biến ít nhất; giả định span chỉ tốn đúng 1 literal $L_k$ qua mệnh đề $L_k \implies \neg G_{v, k+1}$.

### 2.3. `order_2` (Mã hóa thứ tự lai - 2G)
- **Biến Boolean:** Có cả $X_{v,c}$ ($c(v)=c$) lẫn $G_{v,c}$ ($c(v) \ge c$).
- **Ràng buộc khoảng cách:** Kết hợp $X$ và $G$:
  $$\neg X_{u,l} \lor \neg G_{v,l-w+1} \lor G_{v,l+w}$$
- **Ưu điểm:** Rút ngắn mệnh đề khoảng cách xuống 3 literal, giúp suy diễn lan truyền đơn vị (Unit Propagation) nhanh hơn.

### 2.4. `ladder` (Cửa sổ trượt đơn biến)
- **Ý tưởng:** u và v vi phạm khoảng cách khi và chỉ khi cả u và v cùng rơi vào một cửa sổ độ dài $w$: $[t, t+w-1]$.
- **Mệnh đề:** Với mỗi $t \in \{1, \dots, K-w+1\}$:
  $$(\neg S_{u,t} \lor S_{u,t+w}) \lor (\neg S_{v,t} \lor S_{v,t+w})$$
- **Ưu điểm vượt trội:** Số mệnh đề cho mỗi cạnh giảm từ $K$ xuống còn $K - w + 1$. Với các cạnh có $w$ lớn, kích thước công thức nhỏ hơn đáng kể so với `order`.

### 2.5. `ladder_2` (Cửa sổ trượt lai)
- **Ý tưởng:** Kết hợp cửa sổ trượt của `ladder` với biểu diễn lai $X$ và $G$.
- Khi $w = 1$, cửa sổ co thành 1 nhãn, sinh ra trực tiếp mệnh đề xung đột 2 literal: $\neg X_{u,t} \lor \neg X_{v,t}$.

---

## 3. Phá đối xứng (Symmetry Breaking)

Tất cả 5 bộ mã hóa đều được đồng bộ cơ chế phá đối xứng toán học chặt chẽ:

1. **Phá đối xứng tịnh tiến (Translation Symmetry):**
   Mọi phép gán màu hợp lệ đều có thể tịnh tiến về màu nhỏ nhất là 1 mà không làm tăng span:
   $$\bigvee_{v \in V} [c(v) = 1]$$
2. **Phá đối xứng đảo ngược (Reversal / Reflection Symmetry):**
   Phép đảo màu $g(x) = K^* + 1 - f(x)$ đảo ngược thứ tự màu của mọi cặp đỉnh.
   Trên cạnh nặng nhất $(u, v)$ có $w = \max_{(a,b)\in E} w_{ab} \ge 1$, ta ép cố định thứ tự:
   $$f(u) + w \le f(v)$$
   Ràng buộc này hoàn toàn **độc lập với span $K$ mục tiêu**, bảo toàn tính khả thi và tính tối ưu trong cả chế độ giải Plain lẫn Incremental.
