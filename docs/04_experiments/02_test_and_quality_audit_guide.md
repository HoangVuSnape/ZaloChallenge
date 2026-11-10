---
id: "02_test_and_quality_audit_guide"
title: "Test & Quality Audit Guide — Hướng Dẫn Chạy Kiểm Thử Bất Biến & Audit Dữ Liệu Độc Lập"
category: "experiments"
status: "active"
last_updated: "2026-11-08"
author: "Antigravity Pair"
model: "gemini-3.8-flash"
role: "Quality Assurance & Evaluation Engineer"
source_ref: "src/zalochallenge/testing/invariants.py; test_code/test_cleaning_invariants.py; scripts/audit_cleaning_quality.py"
tags:
  - test-guide
  - data-invariants
  - quality-audit
  - standalone-testing
---

# Test & Quality Audit Guide — Hướng Dẫn Chạy Kiểm Thử Dữ Liệu Độc Lập

## 1. Mục Tiêu & Nguyên Tắc Hoạt Động (Objective & Principles)

Tài liệu này hướng dẫn chi tiết cách chạy **Bộ kiểm thử bất biến và rà soát chất lượng dữ liệu (Data Invariants & Quality Auditor)**.

> [!IMPORTANT]
> **Nguyên tắc cốt lõi: 100% ĐỘC LẬP — KHÔNG NHÚNG VÀO RUNTIME PIPELINE**
> Toàn bộ các lệnh test này được thiết kế để lập trình viên tự chạy kiểm tra chất lượng (developer auditing) trước khi xuất dữ liệu sang tầng DuckDB. 
> Khi hệ thống chạy thi đấu thật (Production Inference), pipeline sẽ chạy thẳng để đạt tốc độ tối đa (0% latency overhead), không bị tiêu hao tài nguyên bởi các hàm kiểm tra này.

---

## 2. Thiết Lập Môi Trường (Environment Setup)

Kích hoạt môi trường ảo Python của dự án trên terminal PowerShell (Windows):

```powershell
# Di chuyển về thư mục gốc của dự án
cd E:\Competitions\ZaloChallenge

# Sử dụng Python trong virtualenv (.venv)
$PYTHON = ".\.venv\Scripts\python.exe"
```

---

## 3. Các Cách Chạy Kiểm Thử (How to Run Tests)

### Cách 1: Chạy CLI Quality Auditor Cho 1 SME Cụ Thể (Chạy Nhanh ~0.5s)
Dùng khi bạn vừa chỉnh sửa logic clean của một doanh nghiệp và muốn kiểm tra ngay:

```powershell
# Cú pháp:
& .\.venv\Scripts\python.exe scripts/audit_cleaning_quality.py --sme <mã_sme>

# Ví dụ kiểm tra biz_110 (bẫy 429 dòng Cộng ngày):
& .\.venv\Scripts\python.exe scripts/audit_cleaning_quality.py --sme biz_110

# Ví dụ kiểm tra biz_107 (bẫy dính chữ '1 ly', ngày serial float):
& .\.venv\Scripts\python.exe scripts/audit_cleaning_quality.py --sme biz_107

# Ví dụ kiểm tra biz_112 (bẫy header lệch dòng 3):
& .\.venv\Scripts\python.exe scripts/audit_cleaning_quality.py --sme biz_112
```

**Mẫu kết quả trả về khi ĐẠT (PASS):**
```text
=====================================================================================
      DATA CLEANING INVARIANTS & QUALITY AUDITOR (STANDALONE CHECKER)
=====================================================================================

Audit SME: biz_110 | Kết quả: PASS | Thời gian: 0.55s
Tổng dòng gốc: 29,317 | Sạch: 28,888 | Dòng rác loại bỏ: 429 | Rò rỉ rác: 0

Chi tiết từng bảng:
Tên bảng                            | Gốc      | Sạch     | Pruned  | Rò rỉ  | Status
--------------------------------------------------------------------------------
danh_sach_hoa_don                   | 29317    | 28888    | 429     | 0      | ✅ PASS
```

---

### Cách 2: Quét Kiểm Định Toàn Bộ 30 SME Tập Train (~15 - 20s)
Dùng trước khi release hoặc đóng gói Docker để đảm bảo không có bất kỳ bảng nào trong số 339 bảng bị rò rỉ rác hoặc mất dòng:

```powershell
& .\.venv\Scripts\python.exe scripts/audit_cleaning_quality.py --all
```

**Ý nghĩa các cột trong bảng kết quả tổng hợp:**
* `SME`: Mã doanh nghiệp (`biz_101` $\rightarrow$ `biz_130`).
* `Bảng`: Số lượng bảng/sheet dữ liệu của shop đó.
* `Dòng gốc`: Tổng số dòng đọc được từ raw file gốc.
* `Dòng sạch`: Số dòng thực tế sau khi clean (sẽ nạp vào DuckDB).
* `Pruned`: Số dòng rác / dòng tổng ("Cộng ngày", "Tổng cộng") đã bóc tách.
* `Rò rỉ`: Số dòng rác còn sót lại trong bảng sạch (**Bắt buộc phải = 0**).
* `Status`: `✅ PASS` (Đạt chuẩn) hoặc `❌ FAIL` (Cần kiểm tra lại).

---

### Cách 3: Chạy Bộ Unit Test Tự Động (`unittest`)
Dùng để kiểm tra các trường hợp toán học nhạy cảm (bảo toàn số tiền từng đồng, kiểm tra header offset, regex ngày ISO):

```powershell
& .\.venv\Scripts\python.exe -m unittest test_code/test_cleaning_invariants.py -v
```

**Kết quả kỳ vọng:**
```text
test_biz_105_group_header_offset (test_code.test_cleaning_invariants.TestCleaningInvariants) ... ok
test_biz_107_unit_separation_and_dates (test_code.test_cleaning_invariants.TestCleaningInvariants) ... ok
test_biz_110_summary_row_pruning_and_mass_conservation (test_code.test_cleaning_invariants.TestCleaningInvariants) ... ok
test_biz_112_header_offset_detection (test_code.test_cleaning_invariants.TestCleaningInvariants) ... ok

----------------------------------------------------------------------
Ran 4 tests in 17.582s

OK (100% PASS)
```

---

## 4. Giải Thích 4 Bất Biến Kiểm Tra (What Is Being Tested?)

1. **Bất biến bảo toàn số dòng (Row Accountability):**
   $$\text{Dòng gốc} = \text{Dòng sạch} + \text{Dòng tổng bị loại} + \text{Dòng trống bỏ qua}$$
   Đảm bảo không xảy ra hiện tượng mất dòng không rõ nguyên nhân.
2. **Bảo toàn giá trị tuyệt đối (Mass Conservation):**
   Kiểm tra tổng tiền bán hàng của các đơn thật ngày `2025-05-01` trong `biz_110` đúng bằng $5.786.000$ đ (trùng khớp với số liệu kế toán chốt, loại bỏ bẫy nhân đôi).
3. **Chặn rò rỉ dòng rác (Zero Leakage):**
   Quét regex toàn bộ các cột văn bản để chắc chắn không còn sót bất kỳ dòng nào chứa `"Cộng ngày"`, `"Tổng cộng"`, `"Grand Total"`.
4. **Chuẩn hóa Ngày & Số liệu:**
   - Ngày tháng phải 100% là chuẩn ISO `YYYY-MM-DD`.
   - Cột tiền và số lượng không còn dính các ký tự chữ cái (`đ`, `k`, `ly`, `chai`, `hộp`).

---

## 5. Xử Lý Khi Có Test Bị Báo Lỗi (`❌ FAIL`)

Nếu một SME bị báo `❌ FAIL`:
1. Chạy chi tiết bảng của SME đó:
   ```powershell
   & .\.venv\Scripts\python.exe scripts/audit_cleaning_quality.py --sme <sme_id>
   ```
2. Mở file notebook trực quan [`notebook/05_visualize_before_after_cleaning.ipynb`](file:///e:/Competitions/ZaloChallenge/notebook/05_visualize_before_after_cleaning.ipynb) để xem 10 dòng trước và sau của trường hợp đó.
3. Kiểm tra xem cột rò rỉ rác có chứa từ khóa mới chưa nằm trong bộ lọc của [`cleaner.py`](file:///e:/Competitions/ZaloChallenge/src/zalochallenge/ingestion/cleaner.py) hay không.
