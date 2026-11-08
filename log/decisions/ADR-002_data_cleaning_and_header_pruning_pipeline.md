# ADR-002: Quy Trình 5 Bước Làm Sạch Dữ Liệu & Khử Dòng Rác "Cộng Ngày"

> **Mã:** ADR-002  
> **Trạng thái:** ACCEPTED  
> **Ngày phê duyệt:** 2026-11-07  
> **Người đề xuất:** Antigravity AI  
> **Phạm vi tác động:** Data Ingestion Engine, Excel/CSV Parser, DuckDB Loading Layer  

---

## 1. Bối Cảnh & Vấn Đề (Context & Problem)

Khảo sát thực tế trên toàn bộ 44 doanh nghiệp phát hiện 3 bẫy dữ liệu vật lý có thể phá hỏng kết quả truy vấn SQL:
1. **Bẫy dòng "Cộng ngày" xen kẽ:** Trong `biz_110/danh_sach_hoa_don.csv`, có **429 dòng** có `Bên mua: 'Cộng ngày DD/MM/YYYY'` không có mã đơn hàng. Nếu `SUM(TongTien)` thông thường, doanh thu bị nhân đôi từ 41.7 tỷ lên 83.3 tỷ!
2. **Bẫy dòng Header bị lệch (Offset Headers):** Hàng chục file Excel (`biz_112`, `biz_105`, `biz_115`...) có dòng 0 là tiêu đề công ty hoặc kỳ báo cáo, dòng 1 trống, dòng 2 mới là cột thật. Nếu đọc mặc định `header=0`, toàn bộ cột bị đặt tên thành `__UNNAMED__`.
3. **Bẫy hỗn hợp chuỗi và số:** Cột số lượng chứa `'1 ly'`, `'1 hộp'`, cột tiền chứa `'45,000.0000'` hoặc `'25.000đ'`.
4. **Bẫy ngày tháng đa định dạng:** Chứa cả Excel serial (`45658`), chuỗi tiếng Việt (`1 thg 6 2025`), và `dd/mm/yyyy`.

---

## 2. Quyết Định Được Lựa Chọn (Decision)

**Thiết lập Pipeline 5 Bước Tiền Xử Lý Bắt Buộc (The 5-Step Ingestion & Cleaning Pipeline) trước khi đưa dữ liệu vào DuckDB.**

```mermaid
flowchart TD
    A["Raw File (.xlsx / .csv)"] --> B["Bước 1: Header Row Detection (Quét dòng 0-3 tìm cột chuẩn)"]
    B --> C["Bước 2: Summary Row Pruning (Lọc sạch dòng 'Cộng ngày', 'Tổng cộng')"]
    C --> D["Bước 3: Merged Cell Forward-Fill (Kế thừa Mã đơn, Ngày theo Rulebook §7)"]
    D --> E["Bước 4: Date Parsing Engine (Quy đổi Serial / Tiếng Việt -> YYYY-MM-DD)"]
    E --> F["Bước 5: Numeric Sanitization (Loại bỏ đ, VND, dấu phẩy -> DOUBLE/BIGINT)"]
    F --> G["Clean DuckDB Physical Table"]
```

### Chi Tiết Kỹ Thuật Từng Bước

1. **Bước 1: Tự Động Nhận Diện Dòng Header (Header Detection)**
   - Quét qua 5 dòng đầu tiên. Đếm số lượng từ khóa kế toán quen thuộc (`mã`, `ngày`, `hàng`, `đơn`, `tiền`, `số lượng`, `trạng thái`).
   - Dòng nào đạt $\ge 3$ từ khóa sẽ được chọn làm Header thật. Toàn bộ các dòng phía trên bị cắt bỏ.
2. **Bước 2: Khử Dòng Rác & Dòng Tổng Kết (Pruning Filters)**
   - Với CSV như `biz_110`: Bắt buộc thêm bộ lọc `WHERE "Mã bill" IS NOT NULL`.
   - Với Excel: Kiểm tra 3 dòng cuối bảng; loại bỏ các dòng có ô chứa `"Tổng cộng"`, `"Cộng tiền"`, `"Total"` hoặc có mã chứng từ trống trong khi các cột tiền có số.
3. **Bước 3: Forward-Fill Ô Bị Gộp (Merged Cells)**
   - Theo Rulebook §7: Các ô trống ở các dòng sau của cùng một đơn hàng phải kế thừa giá trị từ dòng đầu tiên của đơn (áp dụng cho: `Mã đơn`, `Ngày`, `Mã khách hàng`, `Trạng thái`).
4. **Bước 4: Chuẩn Hóa Ngày Tháng Toàn Năng (Universal Date Normalizer)**
   - Regex phân loại:
     - Dạng số nguyên 5 chữ số (`45658`): `datetime(1899, 12, 30) + timedelta(days=val)` $\to$ `2025-01-01`.
     - Dạng tiếng Việt (`1 thg 6 2025`): regex `(\d+)\s+thg\s+(\d+)\s+(\d{4})` $\to$ `YYYY-MM-DD`.
     - Dạng `dd/mm/yyyy` $\to$ `YYYY-MM-DD`.
5. **Bước 5: Chuẩn Hóa Số Liệu & Tiền Tệ (Numeric Sanitizer)**
   - Tách chuỗi số khỏi đơn vị: `'1 ly'` $\to$ lấy số `1.0`.
   - Loại bỏ ký tự phân cách nghìn (`.`, `,`) và ký hiệu tiền tệ (`đ`, `VND`).

---

## 3. Vì Sao Quyết Định Này Cần Thiết (Rationale)
- Tránh việc LLM phải viết các câu lệnh SQL Regex cực kỳ phức tạp và dễ lỗi (`REGEXP_REPLACE`, `STRPTIME`).
- Dữ liệu trong DuckDB sau khi qua 5 bước là dữ liệu sạch 100%, sẵn sàng cho các hàm tính toán cơ bản `SUM`, `AVG`, `COUNT`.
- Bảo đảm tính tái lập (Reproducibility) và chạy ngoại tuyến hoàn toàn trên Docker.
