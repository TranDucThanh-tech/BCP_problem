# Hướng dẫn thực nghiệm và Benchmark (Experiments)

## 1. Cách chạy Benchmark

Thực thi benchmark qua dòng lệnh từ thư mục gốc của dự án:

```bash
# Chạy mặc định trên 1 file:
python -m src.experiments.benchmark --data data/c21_1_d1.col --solvers cnf:plain cnf:incremental

# Chạy so sánh nhiều encoder và CP-SAT:
python -m src.experiments.benchmark \
    --data data/c21_*.col \
    --solvers cnf:incremental:encoder=ladder cnf:incremental:encoder=order cp:cpsat \
    --timeout 300 \
    --repeat 1

# Bật/tắt tính năng phá đối xứng:
python -m src.experiments.benchmark --data data/c21_1_d1.col --solvers cnf:incremental --no-symmetry-breaking
```

---

## 2. Tham số dòng lệnh chính

| Tham số | Ý nghĩa | Mặc định |
|---|---|---|
| `--data` | Danh sách đường dẫn file, thư mục hoặc glob pattern (`data/*.col`) | `data/test.txt` |
| `--solvers` | Danh sách solver dạng `họ:chiến_lược[:khóa=giá_trị,...]` | `cnf:plain cnf:incremental` |
| `--timeout` | Giới hạn thời gian (giây) cho mỗi lần chạy trên một instance | `None` (không giới hạn) |
| `--repeat` | Số lần lặp lại trên mỗi instance (lấy trung bình kết quả) | `1` |
| `--ub` / `--lb` | Ghi đè cận trên / cận dưới thủ công | Tự động tính (`greedy_ub` / `lower_bound`) |
| `--symmetry-breaking` | Bật phá đối xứng trong SAT solver | `True` |
| `--no-symmetry-breaking`| Tắt phá đối xứng trong SAT solver | |
| `--csv` | Tên file CSV xuất kết quả (lưu trong thư mục `result/`) | Tự động sinh theo tên solver/timeout/thời gian |
| `--clean` | Tự động dọn dẹp các file CSV cũ cùng bộ tham số | Tắt |

---

## 3. Cấu trúc và Schema file kết quả CSV

Mỗi dòng trong file kết quả CSV đại diện cho một lần chạy:

- `instance`: Tên file đồ thị.
- `V`: Số đỉnh của đồ thị.
- `E`: Số cạnh của đồ thị.
- `LB`: Cận dưới sử dụng.
- `UB`: Cận trên khởi tạo ban đầu.
- `solver`: Cấu hình solver cụ thể.
- `span`: Span tốt nhất tìm được.
- `vars`: Số biến CNF (đối với SAT).
- `clauses`: Số mệnh đề CNF (đối với SAT).
- `cpu`: Thời gian CPU thực tế (giây).
- `wall`: Thời gian thực tế (wall-clock time, giây).
- `status`: Trạng thái kết thúc (`optimal`, `valid`, `TIMEOUT`, `INFEASIBLE`, `INVALID`, `ERROR`).
- `error`: Ghi chú lỗi hoặc chi tiết chẩn đoán nếu có.

---

## 4. Tính tái lập (Reproducibility)

Để đảm bảo tính khách quan và khoa học khi công bố kết quả:
- Mọi nghiệm đều được thẩm định tự động qua `BCPValidator.is_valid()`. Nếu vi phạm bất kỳ cạnh nào, trạng thái sẽ bị đánh dấu là `INVALID`.
- Cần ghi nhận cấu hình phần cứng (CPU model, RAM) và phiên bản các thư viện (`python-sat`, `ortools`).
