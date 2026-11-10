# 📊 Thư mục `log/` — Kho Nhật ký, Báo cáo & Tài liệu Kiểm toán Hệ thống

> **Cẩm nang Tra cứu & Điều hướng Cấu trúc Thư mục `log/`**  
> *(Toàn bộ báo cáo và nhật ký đã được phân loại gọn gàng vào các thư mục chức năng, chỉ duy nhất file `README.md` này nằm ở gốc để hướng dẫn tra cứu)*

---

## 🗂️ 1. Bản đồ Tổng quan Cấu trúc Thư mục `log/`

```text
log/
├── README.md                              ⭐ [Bạn đang ở đây] Bản đồ tra cứu & giải thích ý nghĩa các thư mục
│
├── 📁 quality_reports/                    ⭐ Báo cáo kiểm định chất lượng dữ liệu tổng thể (Train & Public Test)
│   ├── data_quality_report.md             -> Báo cáo kiểm toán tổng thể 30 SME tập Train (30/30 PASS, 0 NaN, 0 FP)
│   ├── data_quality_report.json           -> Dữ liệu JSON kiểm định 30 SME Train (dành cho automation/CI)
│   ├── data_quality_report_public_test.md -> Báo cáo kiểm toán tổng thể 14 SME tập Public Test
│   └── data_quality_report_public_test.json
│
├── 📁 sme_quality_reports/                📄 Báo cáo kiểm định chất lượng chi tiết từng SME tập Train (biz_101 -> biz_130)
│   ├── data_quality_report_biz_101.md ... biz_130.md  (File Markdown chi tiết từng shop)
│   └── data_quality_report_biz_101.json ... biz_130.json
│
├── 📁 sme_quality_reports_public_test/    📄 Báo cáo kiểm định chất lượng chi tiết 14 SME tập Public Test (dev_001 -> dev_014)
│   ├── data_quality_report_dev_001.md ... dev_014.md
│   └── data_quality_report_dev_001.json ... dev_014.json
│
├── 📁 audits/                             🔬 Báo cáo khảo sát & kiểm toán dữ liệu nền tảng (EDA Audits 00 -> 07)
│   ├── 00_master_summary.md               -> Báo cáo tổng quan khám phá dữ liệu & Top 10 Gotchas
│   ├── 01_qa_distribution_and_ground_truth.md -> Thống kê phân bố 3,000 câu hỏi - đáp án
│   ├── 02_sme_data_and_schema_audit.md    -> Khảo sát 44 SME, bảng loại file, merged cells, header nhiều tầng
│   ├── 03_temporal_and_calendar_audit.md  -> Phân tích thời gian, âm dương lịch, mùa vụ Tết
│   ├── 04_unanswerable_and_edge_cases.md  -> Phân tích 70 câu unanswerable & các ca biên
│   ├── 05_rulebook_and_business_logic.md  -> Đối chiếu Rulebook và ma trận nghiệp vụ bán lẻ
│   ├── 06_temporal_data_outliers_audit.md -> Phân tích ngoại lệ ngày tháng & câu hỏi thời gian
│   ├── 07_csv_and_sql_deep_dive_audit.md  -> Khảo sát chi tiết 21 CSV và SQLite (pos.sqlite)
│   └── temporal_outliers_sample.csv       -> Dữ liệu mẫu trích xuất các điểm ngoại lệ thời gian
│
├── 📁 sme_deep_dive/                      🏢 Hồ sơ đặc thù dữ liệu & phân tích chuyên sâu 30 SME
│   ├── 00_master_matrix.md                ⭐ Bảng ma trận tổng hợp ngành hàng, loại file và quy ước của 30 SME
│   └── biz_101.md ... biz_130.md          (30 file phân tích cấu trúc từng file, cột, ô gộp của từng shop)
│
├── 📁 cleaning_reports/                   🧹 Kế hoạch và thực nghiệm pipeline làm sạch dữ liệu
│   ├── 00_master_cleaning_plan.md         -> Kế hoạch làm sạch dữ liệu tổng thể
│   ├── 01_single_flat_csv_smes.md         -> Khảo sát nhóm SME dùng 1 CSV phẳng
│   ├── 02_relational_csv_smes.md          -> Khảo sát nhóm SME dùng nhiều CSV quan hệ
│   ├── 03_single_excel_smes.md            -> Khảo sát nhóm SME dùng 1 Excel đơn
│   ├── 04_small_excel_pos_smes.md         -> Khảo sát nhóm SME dùng Excel POS nhỏ
│   ├── 05_relational_erp_excel_smes.md    -> Khảo sát nhóm SME dùng Excel ERP phức tạp
│   ├── 06_hybrid_and_sqlite_smes.md       -> Khảo sát nhóm SME dùng SQLite quan hệ
│   └── 08_cleaning_pipeline_verification.md -> Báo cáo xác thực thực nghiệm pipeline làm sạch
│
├── 📁 decisions/                          🏛️ Bản ghi quyết định kiến trúc hệ thống (Architecture Decision Records - ADRs)
│   ├── 00_decision_register.md            -> Mục lục & trạng thái các quyết định kiến trúc
│   ├── ADR-001_hybrid_canonical_semantic_layer.md
│   ├── ADR-002_data_cleaning_and_header_pruning_pipeline.md
│   ├── ADR-003_pa_scoring_and_abstention_framework.md
│   └── ADR-004_code_architecture_plan.md
│
├── 📁 figures/                            📈 Biểu đồ trực quan hóa số liệu phục vụ báo cáo & thuyết trình (.png)
│   ├── 01_answer_type_distribution.png    -> Phân bố dạng câu trả lời trong tập Train
│   ├── 02_questions_per_business.png      -> Số lượng câu hỏi theo từng doanh nghiệp
│   ├── 03_business_domains_and_files.png  -> Phân bố ngành hàng kinh doanh và định dạng tệp
│   ├── 04_temporal_intent_distribution.png -> Phân bố các ý định truy vấn thời gian
│   ├── 05_unanswerable_reasons.png        -> Phân loại lý do các câu hỏi không thể trả lời
│   └── summary_rows_pruned.png            -> Thống kê tỷ lệ các dòng tổng cộng bị loại bỏ
│
└── 📁 logs/                               ⚙️ Nhật ký thực thi mã nguồn runtime (System execution logs)
    ├── semantic_cube_execution.log        -> Log chạy dựng Semantic Cubes và nạp bảng vào DuckDB
    └── pruned_rows.log                    -> Nhật ký chi tiết 1,992 dòng tổng cộng bị loại bỏ
```

---

## 🎯 2. Ý Nghĩa & Mục Đích Từng Thư Mục Con

| Tên thư mục | Ý nghĩa & Vai trò trong dự án | Khi nào bạn cần mở thư mục này? |
| :--- | :--- | :--- |
| **[`quality_reports/`](quality_reports/)** | **Báo cáo kiểm định chất lượng tổng thể** | Khi cần xem báo cáo tổng kết nghiệm thu pipeline sau khi làm sạch (xác nhận 30/30 SME PASS, 0 NaN, 0 False Positives). |
| **[`sme_quality_reports/`](sme_quality_reports/)** | **Chi tiết kiểm toán 30 SME Train** | Khi muốn kiểm tra chi tiết bảng số liệu của một doanh nghiệp cụ thể (ví dụ: `biz_107` xác nhận case *"3 quả"* được phục hồi `3.0`). |
| **[`sme_quality_reports_public_test/`](sme_quality_reports_public_test/)** | **Chi tiết kiểm toán 14 SME Test** | Khi muốn kiểm tra kết quả tiền xử lý và chất lượng bảng của 14 doanh nghiệp thuộc tập Public Test (`dev_001` -> `dev_014`). |
| **[`audits/`](audits/)** | **Khảo sát nền tảng & phân tích khám phá (EDA)** | Khi cần đọc lại các phân tích căn cơ từ đầu dự án: phân bố QA, cấu trúc bảng, âm dương lịch, rulebook, ngoại lệ thời gian. |
| **[`sme_deep_dive/`](sme_deep_dive/)** | **Hồ sơ chuyên sâu từng doanh nghiệp** | Khi muốn tra cứu cấu trúc file, schema, ô gộp, đặc thù phần mềm POS/KiotViet/Sapo của một shop bất kỳ. |
| **[`cleaning_reports/`](cleaning_reports/)** | **Kế hoạch & thực nghiệm làm sạch** | Khi cần xem kế hoạch làm sạch phân theo từng nhóm định dạng file (CSV phẳng, Excel đơn, Excel ERP, SQLite). |
| **[`decisions/`](decisions/)** | **Quyết định kiến trúc (ADRs)** | Khi cần nắm bắt lý do kỹ thuật đằng sau các quyết định lớn: tại sao dùng DuckDB, tại sao dùng Semantic Cubes, tại sao dùng Abstain Framework. |
| **[`figures/`](figures/)** | **Biểu đồ & hình ảnh trực quan** | Khi cần lấy hình ảnh minh họa phân tích dữ liệu để đưa vào slide báo cáo hoặc tài liệu thuyết trình. |
| **[`logs/`](logs/)** | **Nhật ký runtime máy chạy** | Khi cần tra cứu log thực thi của engine hoặc kiểm tra từng dòng cụ thể bị bộ lọc loại bỏ (`pruned_rows.log`). |

---

## 💡 3. Tra Cứu Nhanh Theo Nhu Cầu

- 🔍 **Xem kết quả kiểm định tổng thể dữ liệu sạch:**  
  👉 Mở [`quality_reports/data_quality_report.md`](quality_reports/data_quality_report.md)
- 🔍 **Xem hồ sơ tổng hợp 30 doanh nghiệp (loại file, ngành hàng):**  
  👉 Mở [`sme_deep_dive/00_master_matrix.md`](sme_deep_dive/00_master_matrix.md)
- 🔍 **Xem phân tích câu hỏi và đáp án chuẩn:**  
  👉 Mở [`audits/01_qa_distribution_and_ground_truth.md`](audits/01_qa_distribution_and_ground_truth.md)
- 🔍 **Xem danh sách các dòng tổng cộng bị lọc bỏ:**  
  👉 Mở [`logs/pruned_rows.log`](logs/pruned_rows.log)
- 🔍 **Xem kiến trúc Semantic Cubes & Abstain:**  
  👉 Mở [`decisions/00_decision_register.md`](decisions/00_decision_register.md)
