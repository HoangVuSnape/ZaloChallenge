# Log 00: Báo Cáo Tổng Quan & Cẩm Nang Rà Soát Dữ Liệu Toàn Diện (Master Summary)

> **Dự án:** Zalo AI Challenge — DataMate  
> **Cập nhật ngày:** 2026-11-08 20:18:49  

---

## 1. Executive Dashboard (Chỉ Số Then Chốt)

```mermaid
pie title Phân bố Answer Types trong Train (N=3000)
    "number" : 1884
    "percent" : 578
    "unanswerable" : 70
    "string" : 88
    "boolean" : 23
    "date" : 145
    "list" : 193
    "table" : 19
```

| Chỉ số | Giá trị Train | Giá trị Public Test | Tổng cộng |
|---|---:|---:|---:|
| **Số doanh nghiệp (SME)** | 30 | 14 | **44** |
| **Tổng số câu hỏi** | 3,000 | 1,000 | **4,000** |
| **Số tệp tin dữ liệu** | 158 tệp (184.5 MB) | 95 tệp (104.1 MB) | **253 tệp (288.6 MB)** |
| **Tỷ lệ file Excel (`.xlsx`)** | 67.7% | 73.7% | **70.0%** |
| **Tỷ lệ file CSV (`.csv`)** | 12.7% | 10.5% | **11.9%** |
| **Số SME dùng SQLite (`.sqlite`)** | 1 (`biz_130`) | 1 (`dev_014`) | **2** |
| **Tỷ lệ unanswerable** | **2.33%** | Chưa công bố nhãn | — |

---

## 2. Điều Hướng Các Báo Cáo Chi Tiết Trong Thư Mục `log/`

- 📄 [`log/01_qa_distribution_and_ground_truth.md`](file:///e:/Competitions/ZaloChallenge/log/01_qa_distribution_and_ground_truth.md): Thống kê 3,000 nhãn train, phân tích min/max/median, alias, độ dài câu hỏi.
- 📄 [`log/02_sme_data_and_schema_audit.md`](file:///e:/Competitions/ZaloChallenge/log/02_sme_data_and_schema_audit.md): Danh mục 44 SME, bảng loại file, phát hiện merged cells, header nhiều tầng, dòng tổng cộng.
- 📄 [`log/03_temporal_and_calendar_audit.md`](file:///e:/Competitions/ZaloChallenge/log/03_temporal_and_calendar_audit.md): Phân tích mốc thời gian, âm dương lịch, mùa Tết, quy ước tuần/tháng.
- 📄 [`log/04_unanswerable_and_edge_cases.md`](file:///e:/Competitions/ZaloChallenge/log/04_unanswerable_and_edge_cases.md): 5 nhóm nguyên nhân gây unanswerable, các case số học biên.
- 📄 [`log/05_rulebook_and_business_logic.md`](file:///e:/Competitions/ZaloChallenge/log/05_rulebook_and_business_logic.md): Bảng đối chiếu rulebook, các ngành mới (Sửa xe, Mẹ và bé, Điện thoại) và định nghĩa xếp hạng mới.

---

## 3. Top 10 Bẫy Dữ Liệu (Gotchas) Sống Còn Cần Nhớ

1. **Bẫy "80% là tính toán số":** Đừng bỏ quên các câu `unanswerable`, `string`, `boolean`, `date`, `list`, `table` vì mỗi câu sai đều bị **−1 điểm**.
2. **Bẫy Dòng Tổng Cộng (Summary Row):** Nhiều file Excel có dòng "Tổng cộng" ở cuối bảng, nếu SUM không lọc dòng này kết quả sẽ bị nhân đôi.
3. **Bẫy Ô Bị Gộp (Merged Cells):** Hàng chục file Excel bị merge cell, phải forward-fill ô trống theo đúng quy ước của Rulebook.
4. **Bẫy Đơn Trả Hàng (Return Order):** Đơn trả hàng sau kỳ vẫn bị loại khỏi doanh thu kỳ đặt đơn.
5. **Bẫy Khách Vãng Lai:** Đơn không ghi tên khách không thuộc nhóm nào, không được tính vào nhóm khách lẻ khi xếp hạng.
6. **Bẫy Khung Giờ Cao Điểm:** Chỉ trả về **giờ bắt đầu** (ví dụ `14`), type là `number`, không trả về chuỗi "14:00 - 15:00".
7. **Bẫy Topping F&B:** Món và topping là 2 mặt hàng bán riêng biệt dù ghi chung 1 ô.
8. **Bẫy Số Serial Ngày Excel:** Giá trị số như `45658` thực chất là ngày `2025-01-01` (Excel serial date).
9. **Bẫy Phân Cách Số Kiểu Việt Nam:** `1.000.000` là một triệu, còn `2,5` là hai phẩy năm.
10. **Bẫy Rulebook Test Đổi Mới:** Test set có thêm 3 ngành chuyên biệt (Sửa xe, Mẹ và bé, Cửa hàng điện thoại) với quy tắc riêng.
