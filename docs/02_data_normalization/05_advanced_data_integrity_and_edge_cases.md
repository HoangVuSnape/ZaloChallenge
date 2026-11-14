---
id: "05_advanced_data_integrity_and_edge_cases"
title: "Advanced Data Integrity & Edge Case Specification — 6 Rủi ro Trọng yếu"
category: "data_normalization"
status: "approved"
last_updated: "2026-11-09"
author: "Antigravity Engineering"
role: "Senior Data Architect / Data Integrity Engineer"
source_ref: "Zalo AI Challenge — DataMate Track; Evaluation.md"
tags:
  - data-integrity
  - edge-cases
  - date-inference
  - hierarchy-of-truth
  - sheet-deduplication
  - entity-resolution
  - abstain-framework
---

# Advanced Data Integrity & Edge Case Specification

## 1. Bối cảnh & Mục tiêu (Context & Objective)

Sau khi hoàn thành việc chuẩn hóa cơ bản và loại bỏ các lỗi suy biến dữ liệu thô (như mất đơn vị số lượng bán lẻ tiếng Việt hoặc lỗi lọc nhầm boolean trong Polars), hệ thống bước vào giai đoạn kiểm soát các rủi ro ngữ nghĩa sâu (**Semantic Edge Cases**). 

Trong bài toán hỏi–đáp dữ liệu kế toán SME (Zalo AI Challenge — DataMate), thang điểm tính theo **Penalized Accuracy**:
$$PA = \frac{\text{Correct} - \text{Wrong}}{N}$$
Mỗi câu trả lời sai bị phạt **−1 điểm**, trả lời đúng được **+1 điểm**, và từ chối trả lời an toàn (`abstain`) được **0 điểm**. Do đó, các sai lệch tinh vi về định dạng ngày tháng, trùng lặp sheet tổng hợp, hay mâu thuẫn giữa `thành tiền` và `số lượng × đơn giá` sẽ làm giảm điểm số nghiêm trọng.

Tài liệu này đặc tả chi tiết **6 vùng rủi ro trọng yếu**, phân tích nguyên nhân gốc rễ và đề xuất giải pháp thuật toán cùng bộ quy chuẩn kiểm thử.

---

## 2. Đặc tả Chi tiết 6 Vùng Rủi ro Trọng yếu

### 2.1. Vùng 1: Xử lý Định dạng Ngày Tháng Mập mờ (Date Format Disambiguation)

#### Nguyên nhân gốc rễ
Các doanh nghiệp SME Việt Nam sử dụng đa dạng phần mềm kế toán (MISA, KiotViet, SAP, Excel nội bộ). Một số máy tính xuất file theo Locale `en-US` (`MM/DD/YYYY`), trong khi đa số dùng chuẩn Việt Nam (`DD/MM/YYYY`).
Khi gặp một chuỗi ngày dạng `03/05/2024`, nếu chỉ phân tích theo từng dòng đơn lẻ:
- Không thể phân biệt được là **ngày 3 tháng 5** hay **ngày 5 tháng 3**.
- Nếu suy đoán sai, toàn bộ các câu hỏi phân tích theo Quý, Tháng, Ngày trong tuần sẽ bị trả lời sai (-1 điểm).

#### Giải pháp Thuật toán: Cột Suy diễn Cấp độ Bảng (Column-Level Date Inference)
Không phân tích ngày độc lập từng dòng. Thuật toán quét toàn bộ các mẫu giá trị hợp lệ trong cột ngày của bảng:
1. Trích xuất hai nhóm số trước năm: `pos_1` và `pos_2` từ chuỗi `(\d{1,2})[/-](\d{1,2})[/-](\d{4})`.
2. Kiểm tra điều kiện biên:
   - Nếu tồn tại bất kỳ dòng nào có $\text{pos\_1} > 12$ (ví dụ: `25/03/2024`), định dạng của toàn bộ cột bắt buộc phải là **`DD/MM/YYYY`**.
   - Nếu tồn tại bất kỳ dòng nào có $\text{pos\_2} > 12$ (ví dụ: `03/25/2024`), định dạng của toàn bộ cột bắt buộc phải là **`MM/DD/YYYY`**.
3. **Quy tắc Fallback khi Mập mờ Toàn bộ**: Nếu toàn bộ giá trị trong cột đều có $\text{pos\_1} \le 12$ và $\text{pos\_2} \le 12$:
   - Mặc định ưu tiên theo chuẩn kế toán Việt Nam (`DD/MM/YYYY`).
   - Gắn cờ cảnh báo `is_date_ambiguous = True` để chuyển cho Tầng Abstain cân nhắc khi gặp câu hỏi nhạy cảm theo tháng.

---

### 2.2. Vùng 2: Phân cấp Nguồn Chân lý Tài chính (Hierarchy of Truth)

#### Nguyên nhân gốc rễ
Trong thực tế bán lẻ:
$$\text{Thành tiền} \ne \text{Số lượng} \times \text{Đơn giá}$$
Sự chênh lệch xuất phát từ:
- Chiết khấu thương mại, voucher giảm giá (Discount).
- Thuế giá trị gia tăng (VAT 8% hoặc 10%).
- Phí vận chuyển, phụ thu dịch vụ.
- Sai số làm tròn tiền tệ.

#### Quy tắc Phân cấp (Hierarchy of Truth)
Khi xây dựng Semantic View (`cube_sales`) và sinh câu truy vấn SQL:
1. **Primary Source of Truth (Doanh thu thực tế)**: Cột `thanh_tien` (đã qua ghi nhận kế toán) là chân lý số 1.
2. **Fallback**: Nếu cột `thanh_tien` bị `NULL` hoặc bằng `0`, nhưng `so_luong > 0` và `don_gia > 0`, hệ thống tính:
   $$\text{thanh\_tien\_inferred} = \text{so\_luong} \times \text{don\_gia}$$
3. **Ngưỡng dung sai làm tròn (Tolerance Threshold)**:
   - Nếu $|\text{thanh\_tien} - (\text{so\_luong} \times \text{don\_gia})| \le 1,000 \text{ VND}$: Coi là sai số làm tròn số học thông thường.
   - Nếu chênh lệch $> 1,000 \text{ VND}$: Phân loại khoản chênh lệch vào trường `chiet_khau_hoac_thue`, không tự ý ghi đè `thanh_tien`.

---

### 2.3. Vùng 3: Phân loại Vai trò Bảng & Khử Trùng lặp Đa Sheet (Sheet Duplication)

#### Nguyên nhân gốc rễ
Nhiều workbook Excel của SME chứa đồng thời:
- 1 sheet tổng hợp: `"Tổng hợp cả năm 2024"`, `"Báo cáo doanh thu"`, `"Lũy kế"`.
- 12 sheets con: `"Tháng 1"`, `"Tháng 2"`, ..., `"Tháng 12"`.
- Hoặc vừa có sheet chi tiết hóa đơn lẻ, vừa có sheet tổng kết theo ngày.
Nếu pipeline tự động hợp nhất (vertical union) tất cả các sheets có cùng cấu trúc vào `cube_sales`, doanh thu của SME sẽ bị **nhân đôi hoặc nhân ba**.

#### Giải pháp Thuật toán: Nhận diện & Cô lập Bảng Báo cáo Vĩ mô
1. **Phân loại vai trò bảng (Role Classification)**:
   - Các bảng chứa từ khóa: `tong_hop`, `bao_cao`, `luy_ke`, `dashboard`, `thong_ke`, `nam_202` (không chia tháng) được xếp vào vai trò **`AGGREGATE_REPORT`**.
   - Các bảng chia nhỏ theo kỳ (`T01_2025`, `thang_1`, `chi_tiet_ban_hang`) được xếp vào vai trò **`SALES_DETAIL`** hoặc **`SALES_FLAT`**.
2. **Nguyên tắc nạp vào Cube**:
   - `cube_sales` **chỉ kết nạp các bảng giao dịch vi mô (Fact Detail/Flat)**.
   - Bảng `AGGREGATE_REPORT` được giữ riêng làm bảng đối soát chéo (Reconciliation View), tuyệt đối không union vào bảng giao dịch để tránh double-counting.

---

### 2.4. Vùng 4: Xử lý Số âm Kế toán, Ngoặc đơn & Hàng Trả lại (Returns & Refunds)

#### Nguyên nhân gốc rễ
Kế toán sử dụng nhiều quy ước ghi số âm:
- Đặt trong ngoặc đơn: `(15,000)`, `(2 hộp)`.
- Dấu trừ ở cuối chuỗi: `15,000-`, `50.000,00-`.
- Kèm từ khóa nghiệp vụ: `"Khách trả lại"`, `"Hàng hoàn"`, `"Hủy đơn"`.

#### Giải pháp Thuật toán
1. **Mở rộng `VNNormalizer.parse_vn_number`**:
   - Hỗ trợ cả dấu trừ phía trước (`-15.000`), dấu trừ phía sau (`15.000-`), và ngoặc đơn kế toán (`(15.000)` $\rightarrow$ `-15000.0`).
   - Xử lý quy cách đóng gói có dấu âm: `(2 hộp)` $\rightarrow$ `-2.0`.
2. **Phân loại trạng thái giao dịch**:
   - Giao dịch **"Hủy"** (`cancelled`, `da huy`): Loại hoàn toàn khỏi doanh thu (`is_valid_revenue = FALSE`).
   - Giao dịch **"Trả hàng / Hoàn tiền"** (`return`, `tra hang`, `hoan tien`): Giữ lại với giá trị âm trong `cube_sales` để tính toán chính xác:
     $$\text{Doanh thu thuần} = \text{Doanh thu gộp} - \text{Hàng bán bị trả lại}$$

---

### 2.5. Vùng 5: Định danh Thực thể & Từ điển Từ đồng nghĩa Sản phẩm (Entity Resolution)

#### Nguyên nhân gốc rễ
Người dùng nhập liệu bán lẻ gõ tắt, gõ sai chính tả hoặc dùng biệt danh:
- `"Bia Heineken lon 330ml"` vs `"Bia Ken lon"` vs `"Heineken"` vs `"Ken bac"`.
- `"Mì Hảo Hảo tôm chua cay"` vs `"Mì HH tcc"` vs `"Hảo hảo chua cay"`.
- Lỗi gõ Telex hoặc bỏ dấu không đồng nhất.
Khi câu hỏi hỏi: *"Doanh số bán Bia Heineken là bao nhiêu?"*, câu lệnh SQL đơn giản `WHERE ten_sp ILIKE '%Heineken%'` sẽ bỏ sót toàn bộ các đơn hàng kế toán ghi tắt là `"Ken"`.

#### Giải pháp Thuật toán: Canonical Product Normalizer
1. **Chuẩn hóa Text**: Chuyển chữ thường, loại bỏ dấu tiếng Việt (nếu cần so khớp mờ), loại bỏ quy cách đóng gói (`330ml`, `lon`, `thùng`, `gói`).
2. **Bảng tra cứu Canonical Alias Dictionary**:
   - Thiết lập bảng ánh xạ các thương hiệu/từ viết tắt bán lẻ phổ biến tại Việt Nam.
3. **Đo độ tương đồng Jaccard / Token-Overlap**:
   - Đạt ngưỡng tin cậy $> 0.8$ thì tự động nhóm về cùng một `canonical_product_id`.

---

### 2.6. Vùng 6: Khung Ra Quyết định Từ chối Tối ưu Penalized Accuracy (Abstain Framework)

#### Nguyên nhân gốc rễ
Dưới thang điểm $PA = \frac{\text{Correct} - \text{Wrong}}{N}$:
- Đoán bừa khi không chắc chắn là nguyên nhân chính dẫn đến âm điểm.
- Nếu câu hỏi mơ hồ hoặc dữ liệu bị thiếu/xung đột, chọn `abstain` được **0 điểm**, tốt hơn nhiều so với đoán sai bị phạt **−1 điểm**.

#### Mô hình Toán học Quyết định (Decision Model)
Gọi:
- $c = P(\text{câu trả lời đúng hoàn toàn cả Type lẫn Value})$
- $u = P(\text{câu hỏi thuộc dạng Unanswerable})$

Kỳ vọng điểm số:
$$\mathbb{E}[\text{answer}] = 2c - (1 - u)$$
$$\mathbb{E}[\text{unanswerable}] = 2u - 1$$
$$\mathbb{E}[\text{abstain}] = 0$$

Quy tắc quyết định tối ưu:
$$\text{Action} = \arg\max\big(0, \; 2c - (1 - u), \; 2u - 1\big)$$

#### Cơ chế kích hoạt Cờ Cứng (Hard Abstain Flags)
Hệ thống phát lệnh `abstain` ngay lập tức khi gặp:
1. `DATE_AMBIGUOUS_CONFLICT`: Câu hỏi hỏi về một tháng cụ thể nhưng cột ngày trong dữ liệu bị mập mờ `DD/MM` vs `MM/DD` không thể giải quyết.
2. `TABLE_DISAGREEMENT`: Hai bảng trong cùng doanh nghiệp đưa ra hai con số doanh thu mâu thuẫn vượt quá dung sai.
3. `ENTITY_NOT_FOUND`: Tên sản phẩm trong câu hỏi không tìm thấy trong bất kỳ bảng nào và không khớp từ đồng nghĩa.

---

## 3. Quy chuẩn Kiểm thử Tự động (Verification Criteria)

Toàn bộ 6 vùng rủi ro trên phải được kiểm định bằng một test suite tự động chuyên biệt tại `tests/test_advanced_integrity_suite.py` với các tiêu chí:
1. **100% Pass** cho toàn bộ các ca kiểm thử biên (Edge Cases).
2. **Zero Regression**: Không làm ảnh hưởng hoặc thay đổi kết quả của 64 bài test sẵn có.
3. Tương thích hoàn toàn với lệnh chạy chuẩn `python -m unittest discover -s tests -v`.
