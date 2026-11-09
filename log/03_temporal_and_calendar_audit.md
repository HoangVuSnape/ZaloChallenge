# Log 03: Khảo Sát Biểu Thức Thời Gian & Quy Tắc Lịch (Calendar)

> **Thời điểm khảo sát:** 2026-11-08 20:18:49  
> **Hình ảnh biểu đồ:** `log/figures/04_temporal_intent_distribution.png`

---

## 1. Thống Kê Các Mẫu Biểu Thức Thời Gian Trong Câu Hỏi (N = 4,000)

| Mẫu Thời Gian | Ví dụ trong câu hỏi | Train (3,000) | Public Test (1,000) | Tổng cộng |
|---|---|---:|---:|---:|
| **tháng này** | *"tháng này doanh thu bao nhiêu"* | 151 | 49 | **200** |
| **tuần rồi / tuần trước** | *"sp bán chạy nhất tuần rồi"* | 114 | 46 | **160** |
| **hôm nay** | *"hôm nay bán được mấy đơn"* | 189 | 63 | **252** |
| **hôm qua** | *"so với năm ngoái"* | 91 | 20 | **111** |
| **tháng trước** | *"so với năm ngoái"* | 58 | 30 | **88** |
| **quý này / quý trước** | *"so với năm ngoái"* | 59 | 23 | **82** |
| **năm nay / năm ngoái** | *"so với năm ngoái"* | 68 | 26 | **94** |
| **tháng X cụ thể** | *"tháng 5/2025 doanh thu bao nhiêu"* | 1,339 | 199 | **1,538** |
| **Tết / Lịch âm** | *"dịp Tết bán được bao nhiêu bia"* | 5 | 8 | **13** |
| **Ca làm việc** | *"doanh thu ca sáng hôm qua"* | 60 | 12 | **72** |
| **N ngày gần nhất** | *"7 ngày gần nhất khách nào mua nhiều nhất"* | 36 | 15 | **51** |

---

## 2. Đặc Tả Tệp Lịch `calendar.csv` & Vai Trò `as_of_date`

- **Dải thời gian trong `calendar.csv`:** Từ `2024-01-01` đến `2027-12-31` (1,461 ngày).
- **Cấu trúc trường:** `date`, `weekday`, `lunar_day`, `lunar_month`, `lunar_year`, `holiday`.
- **Dải ngày `as_of_date`:**
  - Train: Từ `2025-01-15` đến `2026-09-20`.
  - Public Test: Từ `2025-02-04` đến `2026-09-30`.

---

## 3. Các Quy Tắc Tính Mốc Thời Gian Chuẩn Theo Rulebook

1. **"Hôm nay", "Hôm qua":**
   - "Hôm nay" = chính xác ngày `as_of_date`.
   - "Hôm qua" = `as_of_date - 1 ngày`.
2. **"Tháng này":**
   - Theo ngày đặt đơn: từ ngày 1 của tháng thuộc `as_of_date` đến hết ngày cuối tháng.
3. **"Tuần rồi / Tuần trước":**
   - Tuần hoàn chỉnh liền trước tuần chứa `as_of_date` (từ Thứ Hai đến Chủ Nhật).
4. **"Dịp Tết", "Mùa Tết năm Y":**
   - Bắt đầu từ ngày dương của **23 tháng Chạp** (năm âm $Y-1$) đến hết ngày dương của **mùng 10 tháng Giêng** (năm âm $Y$).
5. **"Ca sáng", "Ca chiều":**
   - Ca sáng: `06:00` đến `13:59`.
   - Ca chiều: `14:00` đến `21:59`.
