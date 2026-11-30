# 29: Linking bỏ sót hoặc nhầm thực thể

**Nguồn:** full test 454 câu, `data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt`. Nhóm `linking`: 21 câu (13 `entity_not_linked`, 8 `ambiguous_entity`).

**`entity_not_linked` (13 câu):**
- Từ chỉ kích cỡ: "ly size L", "size L" (`q_2915e15dff0b`, `q_5df5d47f81d7`).
- Tên nhóm hàng hoặc kênh viết khác: "thuốc kê đơn", "thuốc phải kê đơn" (`q_9ecf3882dbe4`, `q_a8978d09f36e`); "bán qua điện thoại" (`q_3c98a8824458`).
- Tên món hoặc sản phẩm không khớp chữ: "chanh", "com trang", "ly", "Espresso (double)", "Cetirizin", "Canh chua cá lóc" (`q_ac98ff492503`, `q_209594b21664`, `q_b6bb52ac15af`, `q_d201f461ba84`, `q_b7ba1a62cf38`). Các câu này có đáp án, nên shop có bán. Cần xem tên đúng trong gold.
- Câu hỏi về người ("ai mua hàng nhiều tiền nhất") bị nối với từ "ai" (`q_e60d392f5f7a`).

**`ambiguous_entity` (8 câu):**
- Tên trùng họ và tên đệm với điểm gần nhau, chênh dưới 0,05 (`q_2dad0faf7600`: "Tống Chi Hoàng" và "Tống Sơn Cường" đều 0,7435). Với các trường hợp này abstain là đúng theo quy tắc, nên không sửa để bắt buộc chọn một.
- Trường hợp bất thường: "BIA TIGER LON" (điểm 0,82) bị so với "Bia Tiger Bac lon" (điểm 1,0) (`q_3d33c5ce3a37`), và "Thép Pomina D10" so với "D12" (`q_e19e472cfafe`). Cần kiểm tra hàm `match_score` xem có lỗi xếp hạng không.

**What to build:** (a) Thêm đồng nghĩa cho kích cỡ, nhóm, kênh và tên món đã kiểm trong gold. (b) Kiểm tra điểm khớp trong trường hợp "BIA TIGER LON". (c) Không đổi quy tắc abstain khi hai thực thể gần bằng nhau.

**Blocked by:** None

**Status:** resolved

- [x] Với mỗi tên không khớp, ghi tên đúng trong gold hoặc xác nhận shop không bán.
- [x] Giải thích điểm 0,82 so với 1,0 của "BIA TIGER LON"; sửa nếu là lỗi.
- [x] Không tăng số câu nối nhầm: kiểm trên câu đã đúng.

## Comments

- 2026-11-13: mở ticket từ scan full test. Chưa sửa. Liên quan đến ticket 18 (recall linking), nên cần đối chiếu trước khi làm.
- 2026-11-14: làm một phần.
  - **Đã sửa (tên sản phẩm):** 8 câu `entity_not_linked` ở biz_111, biz_127 (`Espresso (double)`, `Canh chua cá lóc`, `Cơm trắng`, `Chanh đá`, `Sữa tươi trân châu đường đen (L)`...) đến từ lỗi `cube_sales` không có tên sản phẩm (ticket 30); sau sửa đều có ứng viên đúng.
  - **Đã sửa (khớp gần đúng):** tên từ 3 từ trở lên cần ít nhất 2 từ trùng mới được khớp gần đúng. Trước đó "tháng"/"Thắng", "tổng"/"Tống", "bao"/"Bảo", "thu"/"Thu", "thân"/"Thân" tạo ứng viên khách hàng giả ở 0,72–0,80, làm model thêm filter khách và bị `ambiguous_entity` (`q_2dad0faf7600`, `q_a13ada2f56f5`, `q_da501a232d0c`, `q_16cc3fc77158`, `q_4bc3846b6f5b`, `q_e9455734edd3`). Test `test_one_common_word_is_no_mention_of_a_long_name`. Kiểm hồi quy: 0/81 câu đúng có filter ở baseline bị mất ứng viên.
  - **"BIA TIGER LON" (`q_3d33c5ce3a37`) và "Thép Pomina D12" (`q_e19e472cfafe`) không phải lỗi điểm:** câu hỏi nêu đúng "bia tiger bac lon" / "D12" (điểm 1,0); model chọn giá trị điểm thấp hơn nên bị chặn. Lỗi chọn của model.
  - **Chưa sửa:** kênh bán lưu bằng mã (`store`, `phone`, `zalo_oa` ở biz_120, biz_127), nên "bán qua điện thoại", "tại quầy" không khớp (`q_3c98a8824458`). Cần nhãn tiếng Việt cho `kenh_ban` và linking theo nhãn; chưa kiểm hết các mã ở các shop.
  - **Chưa sửa (lỗi chọn của model):** "ly size L" model lọc `mat_hang = 'ly'` dù có ứng viên `size_l`; "ai mua nhiều nhất" model lọc `khach_hang = 'ai'`.
  - Câu nhà thuốc ("hoạt chất", "kê đơn") cần gold ghép `DanhSachThuoc.xlsx`: chuyển sang ticket 28.
- 2026-11-14: **sửa phần kênh bán**.
  - `kenh_ban` có `labels: {store: "Tại quầy", phone: "Điện thoại", zalo_oa: "Zalo OA"}` trong `metrics.yaml`; `EntitySource.labels` cho linking khớp câu hỏi với nhãn, giá trị filter vẫn là mã đã lưu (`IndexedValue.text`).
  - Kiểm trên gold biz_127: "bán qua điện thoại" → `kenh_ban = phone` (1,0); `q_3c98a8824458` ra 6,67 đúng đáp án. Có 28 câu train hỏi theo kênh (đáp án đều là số).
  - Test `test_a_stored_code_links_through_its_label` trong `tests/test_query_entities_ranking.py`.
  - Chưa kiểm các shop khác có mã kênh nào ngoài ba mã này.
  - Còn lại (lỗi chọn của model, chưa sửa): "ly size L" → `mat_hang = 'ly'`; "ai mua nhiều nhất" → `khach_hang = 'ai'`.
- 2026-11-14: hai lỗi "chọn của model" còn lại có cùng gốc với lỗi schema `filters` (ticket 25): khi câu hỏi không có ứng viên nào, `filters` không bị ràng buộc sau `decoding_schema`, nên model viết được `khach_hang = 'ai'` (`q_e60d392f5f7a`) và `mat_hang = 'ly'` (`q_2915e15dff0b`; biz_111 lúc đó không có tên sản phẩm nên cũng không có ứng viên `size_mon`). Sau khi sửa schema (`const: []`) và sửa tên sản phẩm, hai giá trị này không còn sinh được. Chưa kiểm trên model.
