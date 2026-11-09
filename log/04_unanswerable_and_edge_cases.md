# Log 04: Rà Soát Chi Tiết Nhóm Không Thể Trả Lời (`unanswerable`) & Edge Cases

> **Thời điểm khảo sát:** 2026-11-08 20:18:49  
> **Tổng số câu unanswerable trong Train:** 70 / 3,000 (2.33%)  
> **Hình ảnh biểu đồ:** `log/figures/05_unanswerable_reasons.png`

---

## 1. Phân Loại 5 Nhóm Nguyên Nhân Gây `unanswerable`

| Nhóm Nguyên Nhân | Số lượng câu | Tỷ lệ (%) | Dấu hiệu nhận diện |
|---|---:|---:|---|
| **Thực thể không tồn tại / Không đủ thông tin suy diễn** | **65** | **92.9%** | Hỏi thông tin tương lai so với `as_of_date`, hoặc hỏi cột không tồn tại |
| **Thiếu sổ kho / dữ liệu tồn kho** | **4** | **5.7%** | Hỏi thông tin tương lai so với `as_of_date`, hoặc hỏi cột không tồn tại |
| **Thiếu dữ liệu chi phí để tính lợi nhuận** | **1** | **1.4%** | Hỏi thông tin tương lai so với `as_of_date`, hoặc hỏi cột không tồn tại |

---

## 2. Bảng Ví Dụ Điển Hình Các Câu `unanswerable`

| ID Câu hỏi | Doanh nghiệp | Câu hỏi | as_of_date | Nguyên nhân cốt lõi |
|---|---|---|---|---|
| `q_03a446be8b75` | `biz_121` | trong thang 2/2025, ti le don huy la bao nhieu % | `2026-09-20` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_04128078842a` | `biz_118` | cửa hàng có mấy khách nhà ở đường Hai Bà Trưng | `2026-09-10` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_05a8b30443a1` | `biz_130` | trong so khach da mua hang thang 7/2026, bnhiu % mua tu 8 don tro len | `2026-08-29` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_147e7a072dc7` | `biz_106` | Tháng 2/2025 doanh thu thay đổi bao nhiêu % so với tháng liền trước? | `2026-09-14` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_1af6e691fc94` | `biz_106` | Ai là người lành nghề nhất trong số nhân viên? | `2026-09-14` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_22f59bab1075` | `biz_112` | Hết hôm nay trong kho còn bao nhiêu hộp Bánh croissant nguyên và bao nhiêu cái lẻ? | `2026-07-31` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_2306395cb34a` | `biz_112` | bn khach mua it nhat 14 don trong thang 12 nam 2025 | `2026-07-31` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_2407aef28946` | `biz_103` | Cho hỏi tổng tiền nhập hàng tháng này là bao nhiêu? | `2026-07-09` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_24ed0fa1deca` | `biz_103` | Cuối ngày 09/07/2026, tổng giá trị hàng còn trong kho tính theo giá vốn là bao nhiêu tiền? | `2026-07-09` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_360f8795ce6c` | `biz_106` | Hàng nào hết hạn trong 120 ngày tới, từ 14/09/2026 đến hết 12/01/2027, mà hiện vẫn còn tồn kho vậy? | `2026-09-14` | Thiếu sổ kho / dữ liệu tồn kho |
| `q_3ad4ff264376` | `biz_105` | check giùm khách hay khen nhân viên nào nhất | `2026-06-24` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_40f434f3920d` | `biz_121` | Khách nào chi nhiều tiền nhất cho cửa hàng trong tháng 2/2025? | `2026-09-20` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_4333ad0589a1` | `biz_117` | cho bảng 3 khách còn nợ nhìu nhất tính đến hết ngày 20/05/2026, kèm số tiền còn nợ | `2026-05-20` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_43953e1ca6ca` | `biz_112` | Bao nhiêu khách mua ít nhất 11 đơn trong tháng 10 năm 2025? | `2026-07-31` | Thực thể không tồn tại / Không đủ thông tin suy diễn |
| `q_46e6ca519588` | `biz_103` | dthu thang 2/2025 bnhiu | `2026-07-09` | Thực thể không tồn tại / Không đủ thông tin suy diễn |

---

## 3. Các Trường Hợp Biên (Edge Cases) Số Học Cần Lưu Ý

1. **Lợi nhuận âm / Tăng trưởng âm:**
   - Trong `rulebook`, nếu kết quả giảm hoặc lỗ, bắt buộc trả về **số âm** (`-12.5` hoặc `-500000`).
2. **Khách vãng lai (không tên / Khách lẻ):**
   - Không được xếp vào bất kỳ nhóm khách nào.
3. **Đơn hủy vs Đơn trả hàng:**
   - Đơn hủy = có trạng thái huỷ.
   - Đơn trả hàng = loại bỏ khỏi doanh thu kỳ đặt đơn, dù việc trả hàng diễn ra sau ngày đặt đơn hoặc sau `as_of_date`.
