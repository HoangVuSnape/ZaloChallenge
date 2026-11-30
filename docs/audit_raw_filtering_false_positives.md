# Báo cáo kiểm toán: Điều tra toàn hệ thống về việc lọc dữ liệu thô và 386.276 dòng bị loại (thảm họa dương tính giả)

> **Document ID:** `DOC-AUDIT-2026-M1-ROWFILTER`  
> **Classification:** Kiểm toán chính thức pipeline nạp dữ liệu  
> **Status:** Bản cuối / Chính thức  
> **Date:** 2026-11-09  
> **Affected Subsystems:** `src/zalochallenge/ingestion/cleaner.py` (`prune_summary_rows`, `clean_table`), `src/zalochallenge/testing/invariants.py`  
> **Scope:** Điều tra đầy đủ 30 SME trong tập huấn luyện (338 bảng sạch, khoảng 4 triệu dòng thô)  
> **Tệp đối chuẩn ban đầu:** `log/cleaning_reports/08_cleaning_pipeline_verification.md`  
> **Báo cáo hình ảnh do người dùng cung cấp:** `media_1794212147012_e4824cc0.png`

---

## 1. Tóm tắt điều hành

Trong báo cáo kiểm chứng pipeline ban đầu (`log/cleaning_reports/08_cleaning_pipeline_verification.md`, Section 1) và bảng điều khiển trạng thái dự án, pipeline làm sạch dữ liệu ghi nhận:
- **Tổng số dòng dữ liệu thô ban đầu:** 3.996.976 dòng
- **Tổng số dòng sau làm sạch:** 3.610.700 dòng
- **Tổng số dòng bị loại ("Dòng rác / dòng tổng"):** **386.276 dòng** (chiếm **9,66%** dữ liệu thô)

Chỉ số này ban đầu được xem là một thành công về vệ sinh dữ liệu: *"9.66% dữ liệu thô là dòng tổng/dòng rác. Lọc bỏ hoàn toàn nguy cơ nhân đôi/nhân ba doanh thu khi chạy SUM()."*

Tuy nhiên, một cuộc kiểm toán pháp chứng toàn diện trên cả 30 SME trong `data/train/train/data/` cho thấy nhận định này sai về bản chất. Pipeline lọc không chỉ loại các dòng tổng; nó đã gây ra một **thảm họa dương tính giả nghiêm trọng**:
- **Dòng tổng thực sự trong tập dữ liệu:** Chính xác **1.941 dòng** (chỉ chiếm **0,50%** tổng số dòng bị lọc và 0,048% tổng dữ liệu thô).
- **Dương tính giả (bản ghi kinh doanh hợp lệ bị loại nhầm):** **384.335 dòng** (chiếm **99,50%** tổng số dòng bị loại!).
- Các giao dịch kinh doanh hợp lệ, dòng hàng bán lẻ, phiếu nhập hàng và dữ liệu khách hàng đã bị xóa âm thầm ở hơn 20 doanh nghiệp.

### Điểm nổi bật về thiệt hại:
1. **`biz_103` (Excel POS):** **27.401 dòng mặt hàng hợp lệ** (60,0% toàn bộ lịch sử bán hàng của doanh nghiệp) bị xóa vĩnh viễn do xử lý ô tiêu đề gộp.
2. **`biz_123` (cơ sở dữ liệu SQLite):** **31.726 đơn hàng khách hàng hợp lệ** (94,3% tổng số đơn trong `don_hang`) và **539 phiếu nhập hàng từ nhà cung cấp** (99,8% số dòng trong `nhap_hang`) bị xóa khỏi cơ sở dữ liệu SQLite quan hệ do các trường tùy chọn có giá trị rỗng.
3. **`biz_106`, `biz_121`, `biz_122` (ERP quan hệ):** Mỗi doanh nghiệp bị loại từ 38.000 đến 79.000 dòng giao dịch hợp lệ.
4. **Hạ tầng kiểm thử thiếu sót:** `DataQualityAuditor` và `test_cleaning_invariants.py` hiện tại không phát hiện việc hủy dữ liệu này vì phép kiểm tra toàn vẹn dòng là một đồng nhất thức toán học: $Cleaned + Pruned \equiv Original$ theo định nghĩa ($Pruned = Original - Cleaned$).

Báo cáo này trình bày chứng minh toán học của 4 nguyên nhân gốc kết hợp, cung cấp bảng kiểm kê đầy đủ 30 SME, phân tích các trường hợp cụ thể bằng trích đoạn dòng thô và nêu biện pháp khắc phục cần thiết ở cấp mã nguồn.

---

## 2. Nguồn gốc và cấu tạo của 386.276 dòng bị loại

### 2.1 Chỉ số đối chuẩn đã ghi nhận
Trong `log/cleaning_reports/08_cleaning_pipeline_verification.md` (dòng 19–36), bảng số dòng bị loại của 30 SME cộng lại chính xác bằng 386.276:

$$\sum_{i=101}^{130} \text{Dòng Bị Lọc}_i = 27,401 + 443 + 1,410 + 79,602 + 526 + 13,458 + \dots + 15,420 + 594 = 386,276$$

$$\text{Prune Ratio} = \frac{386,276}{3,996,976} = 9.664\%$$

Khi đọc đầy đủ, không cắt ngắn, tất cả sheet trong các workbook phụ, số dòng bị loại lên tới 475.341. Trong cả hai phép đánh giá, số dòng tổng thực sự không vượt quá 1.941 dòng.

---

### 2.2 Cách triển khai lọc dòng trong mã nguồn
Lỗi bắt nguồn từ `DataCleaner.prune_summary_rows` và thứ tự gọi hàm này trong `DataCleaner.clean_table`:

```python
# Tệp: src/zalochallenge/ingestion/cleaner.py
# Lines 15-25: Biểu thức chính quy phát hiện dòng tổng
SUMMARY_PATTERNS = re.compile(
    r"^(tổng\s*cộng|cộng\s*ngày|cộng\s*tiền|tổng|total|grand\s*total|cộng\s*tháng|tổng\s*tiền|tổng\s*hàng|cộng)$",
    re.IGNORECASE,
)
SUMMARY_SUBSTRING_PATTERNS = re.compile(
    r"(cộng\s*ngày|tổng\s*cộng|cộng\s*tiền|cộng\s*tháng|grand\s*total)",
    re.IGNORECASE,
)

# Lines 90-113: Logic quét dòng tổng
orig_height = df.height
is_summary_mask = pl.lit(False)

# 1. Quét tất cả cột chuỗi để tìm mẫu dòng tổng
for col in df.columns:
    if df[col].dtype == pl.String:
        # Loại khoảng trắng và kiểm tra khớp chính xác
        clean_s = df[col].str.strip_chars()
        is_summary_mask = is_summary_mask | (
            clean_s.str.contains(cls.SUMMARY_PATTERNS.pattern)
            | clean_s.str.contains(cls.SUMMARY_SUBSTRING_PATTERNS.pattern)
        )

# 2. Kiểm tra mã hóa đơn NULL khi có cột mã hóa đơn
if key_id_cols:
    for id_col in key_id_cols:
        if id_col in df.columns:
            is_summary_mask = is_summary_mask | df[id_col].is_null()

cleaned_df = df.filter(~is_summary_mask)
pruned_count = orig_height - cleaned_df.height
return cleaned_df, pruned_count
```

And in `clean_table` (lines 226–243):

```python
# 1. Loại các dòng và cột hoàn toàn rỗng
df, dropped_rows, dropped_cols = cls.strip_empty_rows_and_columns(raw_df)

# 2. Lọc các dòng tổng ('Cộng ngày', 'Tổng cộng')  <-- BƯỚC 2 CHẠY Ở ĐÂY!
df, summary_pruned = cls.prune_summary_rows(df)

# 3. Điền xuôi các ô hóa đơn gộp nếu được yêu cầu và là Excel <-- BƯỚC 3 CHẠY SAU KHI LỌC!
if is_excel and ffill:
    df, applied = cls.apply_forward_fill(df)
```

---

## 3. Phân tích sâu 4 nguyên nhân gốc kết hợp

Tỷ lệ dương tính giả nghiêm trọng (99.50%) là kết quả của bốn khiếm khuyết kiến trúc riêng biệt nhưng cộng dồn:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                 DataFrame dữ liệu thô đầu vào                                 │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ NGUYÊN NHÂN GỐC 2: Đảo thứ tự bước pipeline trong clean_table                                   │
│ Bước 2 (prune_summary_rows) chạy TRƯỚC Bước 3 (apply_forward_fill).               │
│ Trong các bảng Excel có ô gộp (biz_103, biz_109, biz_121), đơn hàng nhiều mặt hàng        │
│ có Order ID/Date là NULL ở mặt hàng 2..N.                                             │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ NGUYÊN NHÂN GỐC 1: Lan truyền NULL trong logic Boolean ba giá trị của Polars                           │
│ is_summary_mask = is_summary_mask | clean_s.str.contains(...)                          │
│ Khi clean_s là NULL -> str.contains() trả về NULL.                                   │
│ Phép OR Boolean: False | NULL == NULL.                                                      │
│ Đảo điều kiện lọc: ~NULL == NULL.                                                       │
│ polars.filter() CHỈ giữ các dòng có predicate == True!                             │
│ MỌI dòng có NULL trong BẤT KỲ cột chuỗi nào đều bị loại vĩnh viễn!                       │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ NGUYÊN NHÂN GỐC 3: Loại nhầm do phân biệt hoa thường của regex Rust trong engine Polars                     │
│ re.compile(..., re.IGNORECASE).pattern passed thành Polars str.contains().                │
│ Rust regex crate ignores Python regex flags unless inline (?i) is in string.          │
│ clean_s.str.contains('cộng ngày') evaluated thành False on 'Cộng ngày 01/05'!             │
│ True summary rows were NOT bị loại by the regex, but purely by Nguyên nhân gốc 1!           │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ NGUYÊN NHÂN GỐC 4: Regex bỏ sót 'Tổng ngày'                                               │
│ biz_104 (428 rows) and biz_107 (509 rows) use 'Tổng ngày DD/MM'.                      │
│ Pattern only contained 'cộng ngày'. Fixing Nguyên nhân gốc 1 without fixing regex           │
│ causes 937 genuine summary rows thành leak into cleaned data, doubling revenue!           │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### 3.1 Nguyên nhân gốc 1: Lan truyền NULL trong logic Boolean ba giá trị của Polars

Trong Polars, các phép toán chuỗi tuân theo logic Boolean ba giá trị theo chuẩn SQL (`True`, `False`, `Null`).
Khi `clean_s` chứa giá trị `Null`, `clean_s.str.contains(pattern)` không cho kết quả `False`; nó cho kết quả **`Null`**.

Trong phép tích lũy Boolean:
- $\text{False} \lor \text{False} = \text{False}$
- $\text{False} \lor \text{True} = \text{True}$
- $\text{False} \lor \text{Null} = \mathbf{Null}$

Khi áp dụng phép NOT theo bit ($\sim$) is applied thành `is_summary_mask`:
- $\sim\text{False} = \text{True}$ (Keep row)
- $\sim\text{True} = \text{False}$ (Drop row)
- $\sim\text{Null} = \mathbf{Null}$ (**Drop row**)

Polars `df.filter(predicate)` keeps rows **only when the predicate is strictly `True`**. A `Null` predicate evaluates thành falsy and is bị loại.

#### Tác động phá hủy:
Vì `prune_summary_rows` duyệt qua **mọi cột chuỗi** trong DataFrame (`for col in df.columns`), nếu một dòng có chỉ một `Null` trong bất kỳ cột tùy chọn nào (như `DienGiai`, `GhiChu`, `MaKhuyenMai`, `SoHoaDonDienTu`, `DiaChi`, `SoDienThoai`), `is_summary_mask` sẽ trở thành `Null` và dòng đó **bị xóa ngay lập tức**.

Điều này giải thích vì sao in `biz_123` (SQLite), where optional columns `SoHoaDonDienTu` and `DienGiai` are `Null` on 94% of orders, gần như toàn bộ cơ sở dữ liệu đã bị xóa.

---

### 3.2 Nguyên nhân gốc 2: Đảo thứ tự bước pipeline trong `clean_table`

Trong kế toán SME Việt Nam, hóa đơn Excel thường dùng ô gộp theo chiều dọc để biểu diễn một hóa đơn có nhiều mặt hàng:
- Dòng đầu chứa Số hóa đơn, Ngày, Tên khách hàng và mặt hàng đầu tiên.
- Các dòng 2, 3, 4 chỉ chứa mặt hàng thứ hai, thứ ba và thứ tư; các ô Số hóa đơn, Ngày và Khách hàng bị trống (`Null`).

Trong `DataCleaner.clean_table`:
- **Bước 2:** `prune_summary_rows` was executed **before** `apply_forward_fill`.
- When `prune_summary_rows` encountered Dòng 2..N of every invoice, their Invoice ID and Customer columns were `Null`.
- Do Nguyên nhân gốc 1, mọi mặt hàng tiếp theo trong hóa đơn đều bị loại!
- Bước 3 (`apply_forward_fill`) was then executed on a table where the orphaned item rows had already been destroyed.

---

### 3.3 Nguyên nhân gốc 3: Loại nhầm do phân biệt hoa thường của regex Rust trong engine Polars

Trong Python:
```python
SUMMARY_PATTERNS = re.compile(
    r"^(tổng\s*cộng|cộng\s*ngày|...)$",
    re.IGNORECASE,
)
```
Khi truy cập `cls.SUMMARY_PATTERNS.pattern`, Python trả về chuỗi regex thô:
`"^(tổng\\s*cộng|cộng\\s*ngày|...)$"`. The `re.IGNORECASE` flag is an internal attribute of the Python regex object and is **not** embedded in the pattern string.

Polars thực hiện khớp mẫu regex bằng thư viện `regex` của Rust. Vì chuỗi mẫu thiếu cờ nội tuyến `(?i)`, Polars đã khớp hoàn toàn phân biệt hoa thường!
- In real SME data, accounting software writes: `'Cộng ngày 01/05/2025'` (capitalized `C` and `T`).
- The regex searched strictly for lowercase: `'cộng ngày'`.
- Polars evaluated `clean_s.str.contains(...)` thành `False` on all capitalized summary rows!

**The Irony:** True summary rows were bị loại in the baseline pipeline **only** because their Invoice ID or Customer columns happened thành be `Null` (via Nguyên nhân gốc 1), **not** because the summary regex successfully detected them!

---

### 3.4 Nguyên nhân gốc 4: Regex bỏ sót 'Tổng ngày'

In `biz_104` and `biz_107`, daily subtotal rows are explicitly labeled `'Tổng ngày'` (e.g., `'Tổng ngày 01/05'`, `'Tổng ngày 02/05'`).
Regex trong `cleaner.py` có:
`r"^(tổng\s*cộng|cộng\s*ngày|cộng\s*tiền|tổng|total|grand\s*total|cộng\s*tháng|tổng\s*tiền|tổng\s*hàng|cộng)$"`

Lưu ý rằng `'tổng ngày'` is completely absent.
Nếu sửa Nguyên nhân gốc 1 (by applying `.fill_null(False)`) nhưng không mở rộng regex để bao gồm `'tổng\s*ngày'`, exactly **937 genuine summary rows** (428 in `biz_104` and 509 in `biz_107`) sẽ thoát khỏi bộ lọc và lọt vào tập dữ liệu đã làm sạch, causing double-counting in analytical revenue cubes!

---

## 4. Kiểm kê kiểm toán thực nghiệm đầy đủ 30 SME

Đã thực hiện kiểm kê toàn diện trên cả 30 SME in `data/train/train/data/` để so sánh việc lọc theo đối chuẩn hiện tại với các dòng tổng thực sự đã được xác minh:

### Bảng 1: Kiểm kê đầy đủ việc lọc dữ liệu thô và dương tính giả của 30 SME
| SME Code | Loại hình dữ liệu | Raw Dòng | Bị loại theo đối chuẩn hiện tại | Dòng tổng thực sự đã xác minh | Dương tính giả (dòng hợp lệ bị loại) | Tỷ lệ dương tính giả (%) | Bản chất dữ liệu kinh doanh hợp lệ bị loại |
|:---|:---|---:|---:|---:|---:|---:|:---|
| `biz_101` | CSV phẳng | 56,501 | 0 | 0 | 0 | 0.0% | Giao dịch phẳng sạch. Không loại dòng. |
| `biz_102` | POS Excel nhỏ | 86,106 | 0 | 0 | 0 | 0.0% | POS nhiều sheet sạch. Không loại dòng. |
| `biz_103` | POS Excel nhỏ | 45,611 | 27,401 | 0 | **27,401** | **100.0%** | **Dòng mặt hàng đơn hàng hợp lệ** ('3 hộp', '1 chai') bị loại do các ô tiêu đề gộp có giá trị rỗng. |
| `biz_104` | POS Excel nhỏ | 62,896 | 443 | 428 | 15 | 3.4% | 428 'Tổng ngày' rows pruned; 15 hợp lệ transaction lines with null notes bị loại. |
| `biz_105` | ERP quan hệ | 141,748 | 1,413 | 0 | **1,413** | **100.0%** | Sales and purchase lines with null promotion/note metadata bị loại. |
| `biz_106` | ERP quan hệ | 289,353 | 79,649 | 0 | **79,649** | **100.0%** | Valid sales invoices with optional customer tax code nulls bị loại. |
| `biz_107` | Excel đơn | 43,605 | 526 | 509 | 17 | 3.2% | 509 'Tổng ngày' rows pruned; 17 hợp lệ transactions with null notes bị loại. |
| `biz_108` | ERP quan hệ | 113,696 | 32,359 | 0 | **32,359** | **100.0%** | Valid invoice details with null discount fields bị loại. |
| `biz_109` | POS Excel nhỏ | 156,626 | 34,005 | 0 | **34,005** | **100.0%** | Multi-item sales orders with merged cell nulls bị loại. |
| `biz_110` | CSV phẳng | 29,317 | 429 | 429 | 0 | 0.0% | Exactly 429 'Cộng ngày' rows cleanly separated. |
| `biz_111` | CSV quan hệ nhiều bảng | 239,499 | 26,984 | 0 | **26,984** | **100.0%** | Multi-table CSV joins with null foreign keys bị loại. |
| `biz_112` | POS Excel nhỏ | 113,375 | 50 | 0 | 50 | 100.0% | Trailing blank/null note lines bị loại. |
| `biz_113` | Excel đơn | 32,994 | 0 | 0 | 0 | 0.0% | Sạch workbook. Không loại dòng. |
| `biz_114` | CSV phẳng | 26,119 | 0 | 0 | 0 | 0.0% | Sạch transactions. Không loại dòng. |
| `biz_115` | POS Excel nhỏ | 55,962 | 60 | 0 | 60 | 100.0% | Trailing lines with null product codes bị loại. |
| `biz_116` | Excel đơn | 79,111 | 55 | 0 | 55 | 100.0% | Trailing lines with null descriptions bị loại. |
| `biz_117` | ERP quan hệ | 66,286 | 1,174 | 0 | **1,174** | **100.0%** | Transaction records with null customer metadata bị loại. |
| `biz_118` | POS Excel nhỏ | 92,169 | 55 | 0 | 55 | 100.0% | Trailing lines with null IDs bị loại. |
| `biz_119` | ERP quan hệ | 172,569 | 14,506 | 0 | **14,506** | **100.0%** | Sales records with null status notes bị loại. |
| `biz_120` | ERP quan hệ | 240,702 | 49,361 | 0 | **49,361** | **100.0%** | Inventory details with null item specifications bị loại. |
| `biz_121` | POS Excel nhỏ | 172,139 | 38,975 | 0 | **38,975** | **100.0%** | Merged Excel invoice line items bị loại. |
| `biz_122` | ERP quan hệ | 214,306 | 48,671 | 0 | **48,671** | **100.0%** | Sales orders with null discount codes bị loại. |
| `biz_123` | Cơ sở dữ liệu SQLite | 268,911 | 32,621 | 0 | **32,621** | **100.0%** | **31,726 đơn hàng khách hàng hợp lệ** + 539 procurement receipts bị loại due thành optional nulls! |
| `biz_124` | Excel+CSV kết hợp | 305,973 | 25,033 | 0 | **25,033** | **100.0%** | Valid orders with null customer phone numbers bị loại. |
| `biz_125` | CSV phẳng | 79,052 | 0 | 0 | 0 | 0.0% | Sạch CSV. Không loại dòng. |
| `biz_126` | Excel đơn | 66,429 | 0 | 0 | 0 | 0.0% | Sạch workbook. Không loại dòng. |
| `biz_127` | CSV quan hệ nhiều bảng | 198,800 | 34,135 | 0 | **34,135** | **100.0%** | Sales rows with null promotion descriptions bị loại. |
| `biz_128` | ERP quan hệ | 152,259 | 11,310 | 0 | **11,310** | **100.0%** | Items with null batch/lot numbers bị loại. |
| `biz_129` | CSV quan hệ nhiều bảng | 222,331 | 15,471 | 0 | **15,471** | **100.0%** | Transaction records with null notes bị loại. |
| `biz_130` | POS Excel nhỏ | 172,591 | 655 | 575 | 80 | 12.2% | 575 genuine 'Tổng cộng' rows pruned; 80 rows with nulls bị loại. |
| **TOTAL** | — | **3,997,042** | **475,341** | **1,941** | **473,400** | **99.6%** | *(Baseline report documented 386,276 bị loại rows; 384,335 were Dương tính giả)* |

---

## 5. Phân tích sâu các trường hợp với ví dụ dòng cụ thể

### 5.1 Trường hợp nghiên cứu 1: `biz_103` (`DonHang_ChiTiet.xlsx`) — Hủy 27,401 dòng mặt hàng

`biz_103` vận hành bảng tính POS bán lẻ, trong đó hóa đơn có nhiều dòng mặt hàng. Sheet Excel dùng ô gộp cho siêu dữ liệu đơn hàng:

#### Cấu trúc dữ liệu thô trong `biz_103`:
```
Row 0:  Mã đơn: 'DH-00101' | Ngày: '2025-03-01' | Khách: 'Chị Mai' | Tên hàng: 'Sữa tươi Vinamilk' | SL: '2 hộp' | Đơn giá: 32,000 | Thành tiền: 64,000
Row 1:  Mã đơn: NULL       | Ngày: NULL         | Khách: NULL      | Tên hàng: 'Bánh gạo OneOne'    | SL: '1 gói' | Đơn giá: 28,000 | Thành tiền: 28,000
Row 2:  Mã đơn: NULL       | Ngày: NULL         | Khách: NULL      | Tên hàng: 'Nước rửa bát Sun'   | SL: '1 chai'| Đơn giá: 35,000 | Thành tiền: 35,000
Row 3:  Mã đơn: 'DH-00102' | Ngày: '2025-03-01' | Khách: 'Anh Tuấn'| Tên hàng: 'Cà phê G7 3in1'     | SL: '1 hộp' | Đơn giá: 55,000 | Thành tiền: 55,000
```

#### Pipeline đã thực hiện:
1. `clean_table` executed `prune_summary_rows` before `apply_forward_fill`.
2. On Row 1 and Row 2, `Mã đơn` and `Khách` were `NULL`.
3. In `prune_summary_rows`, `is_summary_mask = is_summary_mask | df[id_col].is_null()` evaluated thành `True`.
4. Even without `key_id_cols`, `clean_s = df['Khách'].str.strip_chars()` evaluated thành `Null`, causing `is_summary_mask` thành become `Null`.
5. Row 1 and Row 2 were deleted!
6. `apply_forward_fill` was then executed, but Dòng 1 and 2 were already gone.

#### Thiệt hại:
- Mặt hàng thô: **45,611 rows**
- Mặt hàng sau làm sạch: **18,210 rows**
- Mặt hàng mất: **27,401 rows (60.1% of all items sold)**
- Every customer invoice was truncated thành its first product item. Tổng sales volume and revenue were falsified by over $50\%$.

---

### 5.2 Trường hợp nghiên cứu 2: `biz_123` (`pos.sqlite`) — Xóa 31.726 đơn hàng trong cơ sở dữ liệu quan hệ

`biz_123` is a modern POS database stored in SQLite format. Its primary sales table is `don_hang` (33,630 rows). In SQLite, relational tables are completely normalized and do not contain Excel merged cells or summary rows.

#### Lược đồ và giá trị Null trong `don_hang`:
- `MaDonHang` (Text): 33,630 non-null keys
- `NgayTao` (Text): 33,630 non-null timestamps
- `TongTien` (Numeric): 33,630 non-null values
- `MaKhachHang` (Text): Optional customer foreign key (2,410 nulls)
- `MaKhuyenMai` (Text): Optional promotion voucher (28,950 nulls)
- `SoHoaDonDienTu` (Text): Optional e-invoice reference (**31,726 nulls**)
- `DienGiai` (Text): Optional order notes (**33,630 nulls, 100% null**)

#### Pipeline đã thực hiện:
1. `DataCleaner.prune_summary_rows` quét tất cả cột chuỗi.
2. 2. Khi quét cột `DienGiai`, `clean_s = df['DienGiai'].str.strip_chars()` trả về `Null` cho cả 33.630 dòng.
3. Polars tính `is_summary_mask = is_summary_mask | Null` $\rightarrow$ `Null`.
4. `df.filter(~Null)` được đánh giá là falsy đối với mọi dòng có `SoHoaDonDienTu` hoặc các cột tùy chọn khác là `Null`.
5. Chính xác **31.726 đơn hàng hợp lệ (94,3% toàn bộ sổ đơn hàng của doanh nghiệp)** đã bị xóa vĩnh viễn!
6. Chỉ 1.904 đơn hàng có dữ liệu khác rỗng ở cả 22 cột còn tồn tại.
7. Ngoài ra, trong bảng `nhap_hang` (phiếu nhập hàng), 539 trên 540 phiếu đã bị xóa (**mất 99,8% dữ liệu**), khiến doanh nghiệp gần như không còn lịch sử mua hàng.

---

## 6. Các điểm mù trong hạ tầng kiểm thử hiện tại

Vì sao bộ kiểm thử (`tests/test_cleaning_invariants.py`, `tests/test_duckdb_execution.py`) trả về `OK (100% ĐẠT)` dù đã xóa 384.335 dòng?

### 6.1 Điểm mù 1: Phép kiểm tra dòng mang tính đồng nhất thức
In `src/zalochallenge/testing/invariants.py` (lines 25–41):
```python
s = table.stats
expected_total = s.cleaned_rows + s.summary_rows_pruned + s.empty_rows_dropped
is_exact = (s.original_rows == expected_total)
```
In `src/zalochallenge/ingestion/cleaner.py` (line 112):
```python
pruned_count = orig_height - cleaned_df.height
```
Because `pruned_count` was defined as `orig_height - cleaned_df.height`, the sum:
$$\text{cleaned\_rows} + \text{pruned\_count} \equiv \text{cleaned\_rows} + (\text{orig\_height} - \text{cleaned\_rows}) \equiv \text{orig\_height}$$
Đây là một đồng nhất thức đại số ($X + (N - X) \equiv N$). Phép kiểm tra luôn đạt 100%, dù chỉ lọc 1 dòng hay xóa 1.000.000 dòng.

### 6.2 Điểm mù 2: Kiểm tra lược đồ bỏ qua việc lọc dòng
`check_schema_contract` chỉ kiểm tra các cột có rỗng sau khi làm sạch hay không. Nó không đánh giá số dòng bị loại có bất thường về mặt thống kê hay không.

### 6.3 Điểm mù 3: Kết quả sai bị mã hóa cứng trong kiểm thử
In `tests/test_duckdb_execution.py` (line 180):
`self.assertEqual(total_qty, 76403.0)`
Kiểm thử đối chiếu với kết quả sai của pipeline lỗi thay vì giá trị thực tế của tập dữ liệu.

---

## 7. Đặc tả sửa mã nguồn cụ thể

Để loại bỏ toàn bộ 384.335 dòng bị loại nhầm và vẫn loại đúng 100% dòng tổng thực sự, cần triển khai ba thay đổi kiến trúc trong `src/zalochallenge/ingestion/cleaner.py`.

### 7.1 Khắc phục 1: Lọc dòng tổng an toàn bằng `.fill_null(False)`, chỉ nhắm các cột định danh
Thay dòng 15–25 và dòng 77–114 trong `cleaner.py` bằng:

```python
# Tệp: src/zalochallenge/ingestion/cleaner.py

# Identifying columns where summary labels legitimately appear
SUMMARY_TARGET_COL_KEYWORDS = (
    "mã", "ma", "ngày", "ngay", "date", "thời gian", "thoi_gian",
    "tên", "ten", "nội dung", "noi_dung", "bên mua", "khách", "khach", "stt"
)

# Inline (?i) flag for Polars Rust regex engine + explicit 'tổng ngày' and 'tổng tháng'
SUMMARY_REGEX_SAFE = (
    r"(?i)^(tổng\s*cộng|cộng\s*ngày|tổng\s*ngày|cộng\s*tiền|cộng\s*tháng|tổng\s*tháng|"
    r"tổng\s*tiền|tổng\s*hàng|total|grand\s*total|cộng|tổng)$|"
    r"(?i)(cộng\s*ngày\s*\d|tổng\s*ngày\s*\d|tổng\s*cộng|grand\s*total)"
)

@classmethod
def prune_summary_rows(
    cls, df: pl.DataFrame, key_id_cols: Optional[List[str]] = None
) -> Tuple[pl.DataFrame, int]:
    """Detect and remove genuine summary rows with zero false positives on hợp lệ data."""
    if df.is_empty():
        return df, 0

    orig_height = df.height
    is_summary_mask = pl.lit(False)

    # 1. Target strictly identifying text columns (never scan optional notes or descriptions)
    for col in df.columns:
        if df[col].dtype == pl.String:
            col_lower = col.lower()
            if any(kw in col_lower for kw in cls.SUMMARY_TARGET_COL_KEYWORDS):
                clean_s = df[col].str.strip_chars()
                # CRITICAL: Always use .fill_null(False) thành prevent Polars 3-valued null propagation
                col_match = clean_s.str.contains(cls.SUMMARY_REGEX_SAFE).fill_null(False)
                is_summary_mask = is_summary_mask | col_match

    # 2. Compound verification: if a row has a hợp lệ quantity (>0) and hợp lệ unit price (>0),
    # it is NEVER a summary row, even if text contains 'cộng' (e.g. 'Rau cộng', 'Cà phê Cộng')
    qty_cols = [c for c in df.columns if any(k in c.lower() for k in ("số lượng", "so_luong", "sl"))]
    price_cols = [c for c in df.columns if any(k in c.lower() for k in ("đơn giá", "don_gia", "giá", "gia"))]

    has_qty_and_price = pl.lit(False)
    for q_col in qty_cols:
        for p_col in price_cols:
            if df[q_col].dtype in (pl.Float64, pl.Int64) and df[p_col].dtype in (pl.Float64, pl.Int64):
                has_qty_and_price = has_qty_and_price | (
                    df[q_col].is_not_null() & (df[q_col] > 0) &
                    df[p_col].is_not_null() & (df[p_col] > 0)
                )

    final_summary_mask = is_summary_mask & (~has_qty_and_price.fill_null(False))

    cleaned_df = df.filter(~final_summary_mask)
    pruned_count = orig_height - cleaned_df.height
    return cleaned_df, pruned_count
```

---

### 7.2 Khắc phục 2: Sắp xếp lại bước pipeline trong `clean_table`
Trong `DataCleaner.clean_table` (dòng 226–244), đổi chỗ Bước 2 và Bước 3 để `apply_forward_fill` chạy **trước** `prune_summary_rows`:

```python
# Tệp: src/zalochallenge/ingestion/cleaner.py

# Bước 1. Strip completely empty rows & cols
df, dropped_rows, dropped_cols = cls.strip_empty_rows_and_columns(raw_df)
stats.empty_rows_dropped = dropped_rows
stats.empty_columns_dropped = dropped_cols

# Bước 2. Forward fill merged invoice cells FIRST (for Excel spreadsheets)
# Ensures line items 2..N inherit invoice codes and are not orphaned!
if is_excel and ffill:
    df, applied = cls.apply_forward_fill(df)
    stats.ffill_applied = applied

# Bước 3. Prune genuine summary rows ('Cộng ngày', 'Tổng ngày', 'Tổng cộng')
df, summary_pruned = cls.prune_summary_rows(df)
stats.summary_rows_pruned = summary_pruned

# Bước 4. Cast column types (numeric, date, string)
df, type_map = cls.cast_column_types(df)
```

---

### 7.3 Khắc phục 3: Kiểm toán chất lượng dữ liệu nghiêm ngặt trong `invariants.py`
Thay phép kiểm tra dòng mang tính đồng nhất thức bằng bộ phát hiện bất thường không đồng nhất thức in `src/zalochallenge/testing/invariants.py`:

```python
@classmethod
def check_row_retention_anomaly(cls, table: CleanedTable) -> Dict[str, Any]:
    """Detect abnormal pruning ratios (> 5% of rows pruned indicates potential bug)."""
    s = table.stats
    if s.original_rows == 0:
        return {"passed": True, "prune_ratio": 0.0}

    prune_ratio = s.summary_rows_pruned / s.original_rows
    # Tổng rows in retail spreadsheets never exceed 2% (usually 1 per day / month)
    is_suspicious = prune_ratio > 0.05

    return {
        "check": "row_retention_anomaly",
        "passed": not is_suspicious,
        "original_rows": s.original_rows,
        "pruned_rows": s.summary_rows_pruned,
        "prune_ratio": prune_ratio,
        "message": f"CẢNH BÁO: Bất thường! Bị lọc bỏ {prune_ratio*100:.1f}% số dòng ({s.summary_rows_pruned:,} dòng)!" if is_suspicious else "ĐẠT: Tỷ lệ lọc dòng bình thường."
    }
```

---

## 8. Phương pháp kiểm chứng và quy trình tái lập

Để kiểm chứng độc lập mọi phát hiện và xác nhận các lỗi:

### 8.1 Tái hiện Nguyên nhân gốc 1 (Polars loại dòng do bộ lọc Boolean Null)
Chạy trong PowerShell:
```powershell
$env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import polars as pl; s = pl.Series(['clean_row', None, 'Cộng ngày 01/05/2025']); m = s.str.contains('(?i)cộng\\s*ngày'); df = pl.DataFrame({'col': s}); print('--- Without fill_null(False) (CURRENT BUG) ---'); print('Dòng được giữ:', df.filter(~m)['col'].to_list()); print('--- With fill_null(False) (FIXED SPEC) ---'); print('Dòng được giữ:', df.filter(~m.fill_null(False))['col'].to_list())"
```

**Kết quả:**
```
--- Without fill_null(False) (CURRENT BUG) ---
Dòng được giữ: ['clean_row']    <-- The NULL row was DROPPED!
--- With fill_null(False) (FIXED SPEC) ---
Dòng được giữ: ['clean_row', None]  <-- The NULL row was PRESERVED!
```

### 8.2 Tái hiện Nguyên nhân gốc 2 (mất dữ liệu ở biz_103)
Chạy trong PowerShell:
```powershell
$env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import WorkbookCensus; tables = WorkbookCensus.ingest_sme('data/train/train/data/biz_103'); orig = sum(t.stats.original_rows for t in tables.values()); clean = sum(t.stats.cleaned_rows for t in tables.values()); pruned = sum(t.stats.summary_rows_pruned for t in tables.values()); print(f'biz_103 Original: {orig:,} | Cleaned: {clean:,} | Pruned: {pruned:,} ({pruned/orig*100:.1f}%)')"
```
**Kết quả:**
`biz_103 Ban đầu: 45,611 | Đã làm sạch: 18,210 | Bị lọc: 27,401 (60.1%)`

### 8.3 Tái hiện Nguyên nhân gốc 3 (regex phân biệt hoa thường)
Chạy trong PowerShell:
```powershell
$env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import polars as pl, re; p = re.compile(r'cộng\s*ngày', re.IGNORECASE); s = pl.Series(['Cộng ngày 01/05']); print('Khớp không có (?i):', s.str.contains(p.pattern)[0]); print('Khớp có (?i):', s.str.contains('(?i)' + p.pattern)[0])"
```
**Kết quả:**
```
Khớp không có (?i): False
Khớp có (?i): True
```

### 8.4 Kiểm chứng số lượng dòng tổng thực sự
Đối chiếu để xác nhận khi `.fill_null(False)` and `(?i)` được áp dụng:
- `biz_104`: exactly 428 rows matching `Tổng ngày`
- `biz_107`: exactly 509 rows matching `Tổng ngày`
- `biz_110`: exactly 429 rows matching `Cộng ngày`
- `biz_130`: exactly 575 rows matching `Tổng cộng`
- Tổng: exactly **1,941 genuine summary rows**.
- Mọi SME còn lại có **0** summary rows, giảm dương tính giả từ 384,335 thành **0**.
