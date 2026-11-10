# Master Data Cleaning & Preprocessing Blueprint (30 Train SMEs)

> **Mục tiêu:** Định nghĩa quy trình chuẩn hóa và làm sạch dữ liệu tự động cho toàn bộ 30 doanh nghiệp của tập Train.
> **Thời gian tạo:** 2026-11-07 16:14:09  
> **Cấu trúc lưu trữ nguồn:** `data/train/train/data/` (128 tệp dữ liệu thực tế)

---

## 1. Bản Đồ Phân Loại 7 Archetype Dữ Liệu Của 30 SME

```mermaid
flowchart TD
    A["data/train/train/data/ (30 SMEs)"] --> B["1. Single Flat CSV (4 SMEs)"]
    A --> C["2. Relational Multi-CSV (3 SMEs)"]
    A --> D["3. Single Excel Workbook (4 SMEs)"]
    A --> E["4. Small Excel POS (9 SMEs)"]
    A --> F["5. Full Relational ERP (8 SMEs)"]
    A --> G["6. Hybrid Excel + CSV (1 SME)"]
    A --> H["7. SQLite Database (1 SME)"]
    
    B --> B1["biz_101, biz_110, biz_114, biz_125"]
    C --> C1["biz_111, biz_127, biz_129"]
    D --> D1["biz_107, biz_113, biz_116, biz_126"]
    E --> E1["biz_102..104, biz_109, biz_112, biz_115, biz_118, biz_121, biz_130"]
    F --> F1["biz_105, biz_106, biz_108, biz_117, biz_119, biz_120, biz_122, biz_128"]
    G --> G1["biz_124 (13 xlsx + 1 csv)"]
    H --> H1["biz_123 (pos.sqlite)"]
```

---

## 2. Bảng Tổng Hợp 30 Doanh Nghiệp & Kế Hoạch Cleaning Chuẩn Hóa

| Mã SME | Ngành Hàng | Archetype | Số File | Tổng Bảng/Sheet | Điểm Lưu Ý & Cleaning Rule Bắt Buộc |
|---|---|---|---:|---:|---|
| `biz_101` | Dữ liệu biz_101 | Single Flat CSV | 1 | 1 | Chuẩn hóa ngày/số |
| `biz_102` | Dữ liệu biz_102 | Small Excel POS (1-4 tables) | 2 | 19 | Chuẩn hóa ngày/số |
| `biz_103` | Dữ liệu biz_103 | Small Excel POS (1-4 tables) | 2 | 17 | Forward-fill ô gộp |
| `biz_104` | Dữ liệu biz_104 | Small Excel POS (1-4 tables) | 2 | 2 | Lọc dòng Tổng |
| `biz_105` | Dữ liệu biz_105 | Full Relational ERP (Excel) | 6 | 21 | Lọc dòng Tổng, Forward-fill ô gộp, Join khóa ngoại |
| `biz_106` | Dữ liệu biz_106 | Full Relational ERP (Excel) | 10 | 10 | Forward-fill ô gộp, Join khóa ngoại |
| `biz_107` | Dữ liệu biz_107 | Single Excel Workbook | 1 | 1 | Lọc dòng Tổng |
| `biz_108` | Dữ liệu biz_108 | Full Relational ERP (Excel) | 7 | 7 | Forward-fill ô gộp, Join khóa ngoại |
| `biz_109` | Dữ liệu biz_109 | Small Excel POS (1-4 tables) | 2 | 2 | Forward-fill ô gộp |
| `biz_110` | Dữ liệu biz_110 | Single Flat CSV | 1 | 1 | Chuẩn hóa ngày/số |
| `biz_111` | Dữ liệu biz_111 | Relational Multi-CSV | 5 | 5 | Join khóa ngoại |
| `biz_112` | Dữ liệu biz_112 | Small Excel POS (1-4 tables) | 3 | 17 | Forward-fill ô gộp |
| `biz_113` | Dữ liệu biz_113 | Single Excel Workbook | 1 | 1 | Chuẩn hóa ngày/số |
| `biz_114` | Dữ liệu biz_114 | Single Flat CSV | 1 | 1 | Chuẩn hóa ngày/số |
| `biz_115` | Dữ liệu biz_115 | Small Excel POS (1-4 tables) | 4 | 19 | Lọc dòng Tổng, Forward-fill ô gộp |
| `biz_116` | Dữ liệu biz_116 | Single Excel Workbook | 1 | 4 | Forward-fill ô gộp |
| `biz_117` | Dữ liệu biz_117 | Full Relational ERP (Excel) | 7 | 23 | Lọc dòng Tổng, Forward-fill ô gộp, Join khóa ngoại |
| `biz_118` | Dữ liệu biz_118 | Small Excel POS (1-4 tables) | 4 | 23 | Forward-fill ô gộp |
| `biz_119` | Dữ liệu biz_119 | Full Relational ERP (Excel) | 10 | 28 | Forward-fill ô gộp, Join khóa ngoại |
| `biz_120` | Dữ liệu biz_120 | Full Relational ERP (Excel) | 10 | 27 | Forward-fill ô gộp, Join khóa ngoại |
| `biz_121` | Dữ liệu biz_121 | Small Excel POS (1-4 tables) | 2 | 7 | Forward-fill ô gộp |
| `biz_122` | Dữ liệu biz_122 | Full Relational ERP (Excel) | 9 | 26 | Forward-fill ô gộp, Join khóa ngoại |
| `biz_123` | Dữ liệu biz_123 | SQLite Database | 1 | 17 | Chuẩn hóa ngày/số |
| `biz_124` | Dữ liệu biz_124 | Hybrid Excel + CSV | 13 | 13 | Forward-fill ô gộp |
| `biz_125` | Dữ liệu biz_125 | Single Flat CSV | 1 | 1 | Chuẩn hóa ngày/số |
| `biz_126` | Dữ liệu biz_126 | Single Excel Workbook | 1 | 1 | Chuẩn hóa ngày/số |
| `biz_127` | Dữ liệu biz_127 | Relational Multi-CSV | 5 | 5 | Join khóa ngoại |
| `biz_128` | Dữ liệu biz_128 | Full Relational ERP (Excel) | 8 | 25 | Forward-fill ô gộp, Join khóa ngoại |
| `biz_129` | Dữ liệu biz_129 | Relational Multi-CSV | 5 | 5 | Join khóa ngoại |
| `biz_130` | Dữ liệu biz_130 | Small Excel POS (1-4 tables) | 3 | 3 | Lọc dòng Tổng, Forward-fill ô gộp |

---

## 3. Khung 5 Bước Làm Sạch Dữ Liệu (The 5-Step Cleaning Pipeline)

Mỗi bảng dữ liệu khi load vào DuckDB / DataFrame cần tuân thủ đúng 5 bước:

```mermaid
sequenceDiagram
    participant Raw as Raw File (.xlsx/.csv)
    participant Loader as Smart Loader
    participant Cleaner as Data Cleaner
    participant DB as Clean DuckDB Schema
    
    Raw->>Loader: 1. Phát hiện Header Row (bỏ qua dòng tiêu đề công ty)
    Loader->>Cleaner: 2. Lọc bỏ dòng Tổng cộng / Cộng tiền ở cuối bảng
    Cleaner->>Cleaner: 3. Forward-Fill các cột bị Merge Cell (Mã đơn, Ngày, Khách)
    Cleaner->>Cleaner: 4. Chuẩn hóa Ngày (Serial 45658 / '1 thg 6 2025' -> YYYY-MM-DD)
    Cleaner->>Cleaner: 5. Ép kiểu Số (Xóa dấu chấm phẩy, currency 'đ' -> Float/Int)
    Cleaner->>DB: Đưa vào DuckDB View sạch sẵn sàng cho Text2SQL
```

1. **Step 1: Header Row Detection**
   - Không mặc định đọc `header=0`. Kiểm tra dòng 0 đến 3; dòng nào có số lượng chuỗi không rỗng lớn nhất và chứa các từ khóa cột quen thuộc (`Mã`, `Ngày`, `Tên`, `Số lượng`, `Giá`, `Thành tiền`) sẽ được chọn làm Header.
2. **Step 2: Summary Row Pruning**
   - Các dòng cuối có ô chứa "Tổng cộng", "Cộng tiền", "Tổng", "Total" hoặc có mã đơn hàng trống trong khi các cột tiền có số $	o$ **Lọc bỏ ngay lập tức**.
3. **Step 3: Forward-Fill Ô Gộp (Merged Cells)**
   - Theo Rulebook §7: Các ô trống ở các dòng sau của cùng một đơn hàng phải kế thừa giá trị từ dòng đầu tiên của đơn (áp dụng cho: `Mã hóa đơn`, `Ngày đặt`, `Mã khách hàng`, `Trạng thái đơn`).
4. **Step 4: Vietnamese Date Normalization**
   - Hỗ trợ cả 4 biến thể:
     - Số serial Excel: `45658` $	o$ `2025-01-01`
     - Chuỗi tiếng Việt: `1 thg 6 2025` $	o$ `2025-06-01`
     - Chuỗi dd/mm/yyyy: `15/08/2025` $	o$ `2025-08-15`
     - ISO YYYY-MM-DD: `2025-08-15`
5. **Step 5: Numeric & Currency Parsing**
   - Loại bỏ ký tự phân cách nghìn (`1.000.000` hoặc `1,000,000`), xóa bỏ ký hiệu đơn vị (`đ`, `VND`, `kg`, `chai`), thay thế dấu phẩy thập phân thành dấu chấm (`2,5` $	o$ `2.5`).
