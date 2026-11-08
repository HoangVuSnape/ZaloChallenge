import sys
from pathlib import Path

f_path = Path(r"E:\Competitions\ZaloChallenge\docs\01_architecture\04_semantic_cube_and_metric_layer.md")
content = f_path.read_text(encoding="utf-8")

target = "### 2.3. Khối Công Nợ: `cube_debt`\n* Tích hợp Rulebook §4:\n  - Loại trừ đơn COD và bán qua sàn TMĐT (không coi là nợ).\n  - `tuoi_no = as_of_date - ngay_dat`.\n  - `tien_con_no = tong_tien_don - da_thanh_toan`.\n\n---"

addition = """### 2.3. Khối Công Nợ: `cube_debt`
* Tích hợp Rulebook §4:
  - Loại trừ đơn COD và bán qua sàn TMĐT (không coi là nợ).
  - `tuoi_no = as_of_date - ngay_dat`.
  - `tien_con_no = tong_tien_don - da_thanh_toan`.

### 2.4. Chiến Lược Xử Lý Các Doanh Nghiệp Quá Nhiều Bảng (10 – 28 Bảng/Sheets)

#### 2.4.1. Vấn Đề Thực Tế
Nhiều SME trong tập dữ liệu sở hữu số lượng bảng/sheet rất lớn:
* `biz_119`: 10 files, **28 sheets**
* `biz_120`: 10 files, **27 sheets**
* `biz_122`: 9 files, **26 sheets**
* `biz_128`: 8 files, **25 sheets**
* `biz_117`: 7 files, **23 sheets**
* `biz_118`: 4 files, **23 sheets**
* `biz_105`: 6 files, **21 sheets**
* `biz_102`: 2 files, **19 sheets**
* `biz_123`: 1 file SQLite, **17 bảng quan hệ**

Nếu đưa nguyên vẹn 20–28 bảng này vào prompt context cho LLM:
1. **Làm tràn Context Window:** Prompt bị phình to hàng ngàn tokens schema mô tả.
2. **Quá tải nhận thức (Cognitive Overload):** LLM không biết câu hỏi tháng nào phải query sheet nào (ví dụ hỏi tháng 5/2025 thì phải mò sheet `T05-2025`, hỏi cả năm thì phải tự viết UNION 12 sheets).
3. **Nguy cơ lỗi Fan-out:** Bắt LLM tự viết 3–4 câu lệnh JOIN phức tạp giữa các bảng rời rạc rất dễ gây ra sai sót nhân đôi số lượng hoặc sai điều kiện lọc.

#### 2.4.2. Bản Chất Kỹ Thuật: 70% Bảng Là Phân Mảnh Theo Thời Gian (Temporal Partitioning)
Khảo sát thực tế cấu trúc nội bộ cho thấy:
* Trong `biz_119`: Tệp `DanhSachHoaDon.xlsx` có tới **19 sheets** (`T01-2025` đến `T07-2026`). 19 sheets này **hoàn toàn cùng chung một schema**, chỉ là phần mềm POS chia nhỏ dữ liệu theo từng tháng để file Excel nhẹ hơn.
* Trong `biz_105`: Có 21 sheets, nhưng thực chất **17 sheets** nằm trong `SoBanHang_1.xlsx` và `SoBanHang_2026.xlsx` đều là sổ bán hàng các tháng từ 02/2025 đến 06/2026.

#### 2.4.3. Quy Trình 3 Bước Rút Gọn: Từ 28 Bảng Về Còn Đúng 1 View Giao Tiếp

```mermaid
flowchart TD
    Raw28["ĐẦU VÀO: 20 - 28 Sheet/File rời rạc<br/>(19 sheet tháng + 9 file danh mục)"]
    --> Step1["BƯỚC 1: Hợp Nhất Dọc Theo Thời Gian (Temporal Concat)<br/>Auto-UNION 19 sheet tháng thành đúng 1 bảng Fact"]
    
    Step1 --> StarSchema["BƯỚC 2: Mô Hình Hóa Hình Sao (Star Schema)<br/>Rút về còn 4-5 bảng chuẩn:<br/>• 2 Bảng Fact: fact_don_hang, fact_nhap_hang<br/>• 3 Bảng Dim: dim_san_pham, dim_khach, dim_quydoi"]
    
    StarSchema --> CubeView["BƯỚC 3: Dựng Sẵn 1 Khối Semantic View Duy Nhất<br/>(v_cube_sales trong DuckDB)<br/>• Đã tự động JOIN sẵn Fact + Dim<br/>• Đã tính sẵn doanh_thu_chuan & so_luong_co_ban"]
    
    CubeView --> LLM["LLM CHỈ NHÌN THẤY DUY NHẤT 1 VIEW<br/>• Không cần nhớ 28 sheets<br/>• Không cần viết lệnh JOIN phức tạp<br/>• Chỉ cần: SELECT ... FROM v_cube_sales WHERE ..."]
```

1. **Bước 1: Hợp nhất dọc theo thời gian (Temporal Auto-UNION):**
   - Mọi sheet/file có cùng schema và tên chứa tháng/năm (`T01-2025`, `02.2025`, `Thang 03 2025`, `_1`, `_2`) được code Polars tự động gom (`pl.concat`) lại thành **1 Bảng Duy Nhất** (ví dụ: 19 sheets của `biz_119` $\rightarrow$ `fact_hoa_don`; 17 sheets của `biz_105` $\rightarrow$ `fact_ban_hang`).
   - Tự động bổ sung cột `_source_sheet` và `_source_year` nếu dữ liệu gốc bị khuyết năm.
   - Kết quả: Giảm từ 28 bảng xuống còn 7–8 bảng logic.
2. **Bước 2: Phân loại vào Mô hình Hình Sao (Star Schema):**
   - **Fact Tables:** `fact_hoa_don`, `fact_hoa_don_chi_tiet`, `fact_nhap_hang`.
   - **Dimension Tables:** `dim_san_pham`, `dim_khach_hang`, `dim_quydoi`.
3. **Bước 3: Dựng sẵn View Tổng Hợp (`v_cube_sales`) Trong DuckDB:**
   - Hệ thống tự động chạy câu lệnh `CREATE VIEW v_cube_sales AS SELECT ...` đã JOIN sẵn Fact + Dim, tính sẵn doanh thu chuẩn và số lượng quy đổi.
   - **Kết quả đối với LLM:** LLM **không bao giờ nhìn thấy 28 sheets**, cũng **không cần viết 4 lệnh JOIN phức tạp**. LLM chỉ tương tác với **DUY NHẤT 1 VIEW SẠCH `v_cube_sales`**:
     ```sql
     -- Câu hỏi: "Tháng 5/2025 mặt hàng nào bán chạy nhất?"
     SELECT ten_san_pham 
     FROM v_cube_sales 
     WHERE thang = '2025-05' 
     ORDER BY so_luong_co_ban DESC 
     LIMIT 1;
     ```

---"""

if target in content:
    content = content.replace(target, addition)
    f_path.write_text(content, encoding="utf-8")
    print("Successfully added Section 2.4 to 04_semantic_cube_and_metric_layer.md!")
else:
    print("Target not found directly, checking partial replacement...")
    # Find position of '### 2.3. Khối Công Nợ: `cube_debt`'
    idx = content.find("### 2.3. Khối Công Nợ: `cube_debt`")
    if idx != -1:
        end_idx = content.find("## 3. Cơ Chế Định Tuyến Lai", idx)
        if end_idx != -1:
            content = content[:idx] + addition + "\n\n" + content[end_idx:]
            f_path.write_text(content, encoding="utf-8")
            print("Successfully updated via index replacement!")
        else:
            print("end_idx not found!")
    else:
        print("idx not found!")
