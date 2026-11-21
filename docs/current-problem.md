## Hạn chế: Cận dưới hiện tại còn yếu

### 1. Cách tiếp cận hiện tại

Chương trình đang sử dụng cận dưới:

\[
LB_{\text{edge}} = \max_{(u,v)\in E} w(u,v) + 1
\]

Cận dưới này được tính dựa trên cạnh có trọng số lớn nhất. Tuy nhiên, nó chỉ xét từng cạnh riêng lẻ mà chưa xét đến cấu trúc tổng thể của đồ thị.

### 2. Vấn đề

Trên các đồ thị có clique lớn, cận dưới này có thể thấp hơn nhiều so với span tối ưu.

Ví dụ, với clique gồm 10 đỉnh và tất cả cạnh có trọng số bằng 1:

- Cận dưới hiện tại: \(LB_{\text{edge}}=2\).
- Span tối ưu: \(K^*=10\), vì 10 đỉnh phải sử dụng 10 màu khác nhau.

### 3. Ảnh hưởng

Nếu sử dụng chiến lược tìm kiếm từ dưới lên (Bottom-up Linear Search), SAT solver phải lần lượt kiểm tra các giá trị span từ cận dưới đến khi tìm được nghiệm.

Điều này có thể tạo ra nhiều lần gọi SAT solver với các giá trị span không khả thi, làm tăng tổng thời gian giải.

### 4. Hướng cải thiện

Nghiên cứu các phương pháp tính cận dưới mạnh hơn:

- **Clique-based Lower Bound:** Khai thác clique để ước lượng số màu tối thiểu cần thiết.
- **Weighted Clique Lower Bound:** Xét cả trọng số cạnh trong clique.
- **Relaxation-based Lower Bound:** Khai thác LP/MIP relaxation để tìm cận dưới tốt hơn.

Mục tiêu là tìm được cận dưới gần span tối ưu hơn, đồng thời không tốn quá nhiều thời gian tính toán.