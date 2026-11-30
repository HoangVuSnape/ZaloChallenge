# Log 06: Báo Cáo Phân Tích Dữ Liệu Ngoại Lệ Thời Gian (Temporal Data Outliers Audit)

> **Phạm vi khảo sát:** Toàn bộ 4,000 câu hỏi (3,000 Train + 1,000 Public Test)  
> **Khớp 11 mẫu cơ bản (Log 03):** 1,965 câu Train (65.5%) | 430 câu Public Test (43.0%)  
> **Tổng số Outliers chưa gom nhóm:** **1,035 câu Train (34.5%)** | **570 câu Public Test (57.0%)**  
> **File CSV chi tiết từng câu ngoại lệ:** [`log/temporal_outliers_sample.csv`](file:///e:/Competitions/ZaloChallenge/log/temporal_outliers_sample.csv)

---

## 1. Bảng Thống Kê Phân Rã Toàn Diện 1,605 Câu Outliers (Train + Test)

| Nhóm Dị Biệt / Ngoại Lệ (Outlier Group) | Train (1,035) | Public Test (570) | Tổng cộng (1,605) | Tỷ lệ / 4,000 (%) |
|---|---:|---:|---:|---:|
| **Tháng không dấu / viết tắt (thang 7/2026)** | 528 | 104 | **632** | 15.8% |
| **Ngày cụ thể (DD/MM/YYYY)** | 248 | 61 | **309** | 7.7% |
| **Năm / Quý cụ thể (năm 2025, quý 3)** | 133 | 33 | **166** | 4.2% |
| **Từ lóng ngày (hnay, bua qua, hoom nay)** | 92 | 19 | **111** | 2.8% |
| **Khoảng ngày (từ ngày... đến ngày)** | 81 | 17 | **98** | 2.5% |
| **Giờ giấc / Buổi / Ca không dấu** | 10 | 8 | **18** | 0.4% |
| **Hoàn toàn không có mốc thời gian (All-time / Static)** | 121 | 357 | **478** | 11.9% |

*(Lưu ý: Một câu hỏi có thể mang từ 2 đặc điểm ngoại lệ trở lên, ví dụ vừa có "thang 7" vừa có "ngày 15")*

---

## 2. Chi Tiết Từng Nhóm Outliers Kèm Ví Dụ Thực Tế

### 📌 Nhóm 1: Tháng Không Dấu / Viết Tắt (528 câu Train, 104 câu Test)
Người dùng chat không dấu telex hoặc dùng quy ước viết tắt phổ biến:
- `[biz_101]` *"thang 7/2026 co bao nhiu don co dthu tu 55.000 dong tro len"*
- `[biz_102]` *"trong thang 10/2025, ti le don huy la bnhiu %"*
- `[biz_103]` *"thang 6/2025 hang nao chay nhat"*

### 📌 Nhóm 2: Ngày Cụ Thể DD/MM/YYYY (248 câu Train, 61 câu Test)
Các câu hỏi chốt ngày cụ thể mà không có từ khóa "tháng":
- `[biz_107]` *"doanh thu ngày 15/06/2025 là bao nhiêu"*
- `[biz_108]` *"ngày 01-08-2025 có mấy khách mua hàng"*

### 📌 Nhóm 3: Từ Lóng Ngày & Lỗi Bộ Gõ Telex (92 câu Train, 19 câu Test)
Các câu viết tắt văn phong tin nhắn hoặc lỗi phím telex:
- `[biz_104]` *"check gium hnay cua hang co bao nhiu don"* (`hnay` = hôm nay)
- `[biz_105]` *"bua qua dthu duoc bao nhieu"* (`bua qua` = hôm qua)
- `[biz_106]` *"soos đơn hoom nay là bao nhiêu"* (`hoom nay` = hôm nay)

### 📌 Nhóm 4: Hoàn Toàn Không Có Mốc Thời Gian (121 câu Train, 357 câu Test)
Chiếm tới **62.6% số câu outlier ở Public Test**! Đây là các câu hỏi all-time về danh mục, công nợ hoặc cơ cấu nhân sự:
- `[biz_109]` *"cửa hàng có mấy khách nhà ở đường Hai Bà Trưng"*
- `[biz_110]` *"khách hàng nào có tổng dư nợ cao nhất"*
- `[biz_111]` *"sản phẩm nào có số lượng tồn kho nhiều nhất"*

---

## 3. Khuyến Nghị Xử Lý Cho Pipeline Chuẩn Hóa

1. **Text Normalizer Layer:**
   - Thay thế các từ lóng: `hnay` -> `hôm nay`, `bua qua`/`bữa qua` -> `hôm qua`, `hoom nay` -> `hôm nay`.
   - Bổ sung pattern không dấu: `r"\bthang\s*(\d(1, 2))"` -> parse thành tháng tương ứng.
2. **Default All-time Policy:**
   - Đối với nhóm **Hoàn toàn không có mốc thời gian** (121 câu Train, 357 câu Test), Semantic Cube sẽ tự động truy vấn trên toàn bộ lịch sử (không áp filter thời gian `WHERE ngay_tao_don = ...`).
