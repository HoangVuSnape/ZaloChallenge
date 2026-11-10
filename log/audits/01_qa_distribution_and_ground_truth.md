# Log 01: Khảo Sát & Thống Kê Phân Bố Câu Hỏi & Đáp Án Chuẩn

> **Thời điểm khảo sát:** 2026-11-08 20:18:49  
> **Phạm vi khảo sát:** 3,000 câu hỏi - đáp án tập Train và 1,000 câu hỏi tập Public Test.  
> **Hình ảnh biểu đồ:** `log/figures/01_answer_type_distribution.png`, `log/figures/02_questions_per_business.png`

---

## 1. Phân Bố Answer Types Trong Tập Train (N = 3,000)

| Answer Type | Số lượng câu hỏi | Tỷ lệ (%) | Đặc điểm giá trị & Định dạng |
|---|---:|---:|---|
| `number` | **1,884** | **62.80%** | Giá trị từ -62,275,893 đến 8,843,326,100 (Median: 548,766) |
| `percent` | **578** | **19.27%** | Tỷ lệ % từ -82.86% đến 391.30% (Median: 2.63%) |
| `list` | **193** | **6.43%** | Danh sách từ 1 đến 5 phần tử (thường là top mặt hàng hoặc tồn đơn vị) |
| `date` | **145** | **4.83%** | Định dạng chuẩn YYYY-MM-DD (122 ngày khác nhau) |
| `string` | **88** | **2.93%** | Tên sản phẩm, đối tác, danh mục (66 giá trị độc bản) |
| `unanswerable` | **70** | **2.33%** | Không đủ dữ liệu / vi phạm ngữ nghĩa (Chi tiết xem Log 04) |
| `boolean` | **23** | **0.77%** | True: 10 (43.5%), False: 13 (56.5%) |
| `table` | **19** | **0.63%** | Bảng biểu đa dòng/cột (dành cho câu hỏi bảng chi tiết) |

> [!IMPORTANT]
> **Phát hiện quan trọng về con số "80% câu hỏi là tính toán số liệu":**
> Thống kê thực tế cho thấy `number` chiếm **62.8%** và `percent` chiếm **19.3%** (tổng cộng tính toán số là **82.1%**).
> Còn lại hơn **25%** thuộc về các type khác: `unanswerable` (2.3%), `string` (2.9%), `boolean` (0.8%), `date` (4.8%), `list` (6.4%), `table` (0.6%). Tuyệt đối không được bỏ qua các type này vì mỗi câu sai đều bị **−1 điểm**!

---

## 2. Thống Kê Trường Alias (Tên Gọi Đồng Nghĩa)

- Tổng số câu có `alias`: **167** (5.57%)
- Phần lớn câu trả lời có alias nằm ở nhóm `string` (ví dụ: tên hàng hóa có viết tắt hoặc biến thể có dấu/không dấu).

---

## 3. Phân Bố Số Lượng Câu Hỏi Theo Doanh Nghiệp (SME)

- **Tập Train:** 30 doanh nghiệp (`biz_101` đến `biz_130`). Mỗi doanh nghiệp có **chính xác 100 câu hỏi** (100 * 30 = 3,000 câu).
- **Tập Public Test:** 14 doanh nghiệp (`dev_001` đến `dev_014`). Tổng cộng **1,000 câu hỏi**. Phân bố trung bình ~71 câu/SME.

---

## 4. Đặc Điểm Ngữ Pháp & Độ Dài Câu Hỏi

- Độ dài trung bình: **62.9 ký tự** (ngắn nhất: 18 ký tự, dài nhất: 200 ký tự).
- Số từ trung bình: **13.5 từ**.
- Các từ để hỏi phổ biến nhất:
  - "bao nhiêu": xuất hiện trong **1,447** câu hỏi.
  - "gì", "nào": xuất hiện trong **217** câu hỏi.
  - "không" (câu hỏi Có/Không): xuất hiện trong **43** câu hỏi.
