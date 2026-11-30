# Architecture Decision Register (Nhật Ký Quyết Định Kỹ Thuật)

> **Dự án:** Zalo AI Challenge — DataMate  
> **Thư mục lưu trữ:** `log/decisions/`  
> **Cập nhật ngày:** 2026-11-07  
> **Mục tiêu:** Lưu trữ toàn bộ các quyết định kiến trúc, cơ chế xử lý dữ liệu, thiết kế schema và chiến lược tối ưu hóa điểm số để người dùng và các kỹ sư tra cứu.

---

## 1. Bảng Tổng Hợp Các Quyết Định Kiến Trúc (ADR Log)

| Mã ADR | Tiêu Đề Quyết Định | Trạng Thái | Ngày Quyết Định | Tác Động Cốt Lõi | Chi Tiết |
|---|---|:---:|:---:|---|:---:|
| **[ADR-001](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-001_hybrid_canonical_semantic_layer.md)** | **Kiến Trúc Lai 2 Tầng: Canonical Views + Bảng Mở Rộng Ngành** | **ACCEPTED** | 2026-11-07 | Chuẩn hóa 80% câu hỏi về 3 Views chính (`v_sales`, `v_order_items`, `v_products`), triệt tiêu 54.6% lỗi sai bộ lọc trạng thái và lỗi hallucinate tên cột. Đạt Accuracy cao nhất (kỳ vọng 85-92% PA). | [Xem ADR-001](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-001_hybrid_canonical_semantic_layer.md) |
| **[ADR-002](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-002_data_cleaning_and_header_pruning_pipeline.md)** | **Quy Trình 5 Bước Làm Sạch Dữ Liệu & Khử Dòng Rác "Cộng Ngày"** | **ACCEPTED** | 2026-11-07 | Tự động phát hiện Header lệch (Row 0-3), lọc bỏ tuyệt đối 429 dòng "Cộng ngày" (tránh nhân đôi doanh thu), forward-fill ô gộp, parse ngày VN & tiền tệ. | [Xem ADR-002](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-002_data_cleaning_and_header_pruning_pipeline.md) |
| **[ADR-003](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-003_pa_scoring_and_abstention_framework.md)** | **Chiến Lược Tối Ưu Điểm PA & Cơ Chế Từ Chối Trả Lời (Abstain Guard)** | **ACCEPTED** | 2026-11-07 | Chặn các câu nghi ngờ lỗi hoặc unanswerable để tránh bị phạt −1 điểm, chỉ trả lời khi xác suất đúng đồng thời $P(\text{correct}) > 0.5$. | [Xem ADR-003](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-003_pa_scoring_and_abstention_framework.md) |
| **[ADR-004](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-004_code_architecture_plan.md)** | **Kiến Trúc Code & Phân Rã Module Hệ Thống DataMate (`src/zalochallenge`)** | **ACCEPTED** | 2026-11-07 | Thiết kế cấu trúc 8 module chi tiết (`core`, `ingestion`, `semantic`, `reasoning`, `execution`, `postprocess`, `decision`, `cli`), định nghĩa Data Contracts, cơ chế Zero-Crash và lộ trình 4 Phase. | [Xem ADR-004](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-004_code_architecture_plan.md) |

---

## 2. Nguyên Tắc Cốt Lõi Chi Phối Mọi Quyết Định
1. **Quy tắc Hàm Điểm PA:** Điểm số được tính bằng $PA = \frac{\text{Correct} - \text{Wrong}}{N}$. Một câu sai bị phạt **−1 điểm** (nguy hiểm hơn việc từ chối trả lời `abstain` được **0 điểm**). Mọi quyết định đều hướng đến việc triệt tiêu lỗi sai thay vì cố đoán bừa.
2. **Quy tắc Tiền Xử Lý Bằng Code:** Những gì giải quyết được bằng logic code xác định (Deterministic Python/SQL) thì làm sạch ngay ở tầng dữ liệu, **không bắt LLM gánh vác** các việc như lọc dòng tổng hay chuyển đổi định dạng ngày.
3. **Quy tắc Zero-Copy DuckDB:** Sử dụng DuckDB SQL Views làm tầng trung gian giúp truy vấn tức thì (vài mili-giây), không tốn RAM và không làm biến đổi tệp tin gốc trên đĩa.
4. **Quy tắc Module Hóa Tuyệt Đối:** Mỗi module nhận đầu vào qua immutable types và trả ra kết quả xác định. Bất kỳ ngoại lệ nào cũng được xử lý suy giảm an toàn thành `abstain`.
