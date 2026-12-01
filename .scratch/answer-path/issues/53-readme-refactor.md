# 53: Viết lại README gốc: workflow, tiền xử lý dữ liệu, kết quả, tài liệu nên đọc

**What to build:** README gốc còn ghi "pipeline chưa làm", "no model selected". Viết lại để người mới hiểu nhanh:
- luồng tiền xử lý dữ liệu (raw → silver → gold → invariant gate → DuckDB) và luồng trả lời (metric query);
- kết quả: train PA 0,7323 (tự chấm có đáp án; ~0,75 khi phát lại với gate số 0), public test 0,335, private chưa có điểm;
- link tới các sơ đồ HTML có animation trong `docs/diagrams/` và ảnh thống kê dữ liệu trong `log/figures/`;
- danh sách tài liệu nên đọc.

Giữ các mục BTC bắt buộc (Approach, Models, Data, Build and run), vì README được chép vào `/code/README.md`.

**Acceptance criteria:**
- [x] Không có file mp4 trong repo: "sinh động" = 3 sơ đồ archify HTML, link tới chúng.
- [x] Mục Approach, Models, Data điền theo trạng thái thật (Qwen3-8B, revision ghim).
- [x] Ảnh PNG nhúng bằng đường dẫn tương đối, mọi link trỏ tới file có thật.

**Ghi chú:**
- 2026-12-01: user yêu cầu. Bỏ ảnh `summary_rows_pruned.png` vì nó đến từ bộ lọc dòng tổng cũ mà audit đã chỉ ra 99,6% dương tính giả.
