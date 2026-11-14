# 04: Entity linking trên gold

**What to build:** Câu hỏi nhắc tới sản phẩm, mã hàng, khách hàng hoặc nhóm hàng phải được lọc đúng theo giá trị nguyên văn trong gold. Cách nhắc có thể có dấu, không dấu hoặc viết tắt.

Cách làm:
- Code tất định đề xuất các entity candidate, mỗi candidate có điểm.
- Danh sách candidate trở thành `enum` của filter, nên LLM chỉ được chọn trong danh sách đó.

**Blocked by:** 02

**Status:** resolved

- [x] Index được dựng từ giá trị distinct của các cột chiều gold hiện có (tên và mã sản phẩm, khách, nhóm hàng). Mỗi giá trị truy được về provenance.
- [x] So khớp gồm: khớp chính xác, chuẩn hoá NFC, bỏ dấu (đ→d), n-gram hoặc fuzzy. Mã có số 0 đầu và mã chữ-số được so nguyên văn.
- [x] Hàm so khớp là hàm dùng chung, để ticket Phase 1 số 12 tái dùng được. Không dùng từ điển alias viết tay.
- [x] Metric query có `filters` gồm dimension và giá trị. Validator từ chối giá trị không nằm trong danh sách candidate.
- [x] Hard abstain kèm lý do khi không có candidate nào vượt ngưỡng, hoặc khi top-1 không cách top-2 đủ xa. Ngưỡng là tham số và chỉ fit trên train.
- [x] Có test qua `answer_question` cho các trường hợp:
  - tên gõ không dấu;
  - hai giá trị gần giống nhau;
  - mã có số 0 đầu;
  - cùng một giá trị xuất hiện ở hai cột.

## Answer

- Gói `src/datamate/linking/` dùng hàm `match_score` làm hàm so khớp chung (để Phase 1 ticket 12 tái dùng), cùng `EntityIndex`, `LinkParams` và `ambiguity`.
- Index dựng từ distinct values của các dimension khả dụng trên cube, kèm provenance dạng `cube.column`. Dimension có `code` (ví dụ `mat_hang.code: ma_san_pham`) được index thêm cột mã.
- Thứ tự so khớp: nguyên văn (1.0), sau khi fold (0.97), rồi fuzzy theo cửa sổ token (tối đa 0.95). Mã chỉ khớp nguyên văn, nên "007" không bao giờ khớp "7". Không có từ điển alias.
- Một giá trị nằm gọn trong một match dài hơn, có điểm ít nhất bằng nó, của cùng dimension thì bị loại ("Cà phê" nằm trong "Cà phê sữa").
- Metric query có `filters: [{dimension, value}]`. Schema dùng candidate làm enum, validator từ chối giá trị ngoài danh sách với lỗi `entity_not_linked`.
- Hard abstain `ambiguous_entity` khi có một giá trị khác cùng dimension, trên span chồng lấn, có điểm cách top-1 dưới `margin`. `min_score=0.7` và `margin=0.05` là giá trị tạm, sẽ fit trên train ở ticket 09/12.
- Filter trên dimension của master cube đi qua `key` của cube (`metrics.yaml`: `cube_products.key`, `cube_customers.key`).
- Dependency: `linking` thêm `core` (để dùng `fold`), `query` thêm `linking`. Test ranh giới và doc cấu trúc đã sửa trong cùng commit.
- Test: `tests/test_query_entities_ranking.py::TestEntityLinking`.
- Đo trên SME train thật: index 65–415 giá trị, dựng dưới 120 ms; candidates p50 5 ms, max 73 ms mỗi câu.
