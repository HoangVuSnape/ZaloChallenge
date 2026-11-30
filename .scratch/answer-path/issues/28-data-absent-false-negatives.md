# 28: Trả unanswerable vì gold thiếu bảng, trong khi đáp án có giá trị

**Nguồn:** full test 454 câu, `data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt`. Nhóm `wrong_unanswerable` (`data_absent`): 17 câu. Đáp án đúng là một số, danh sách hoặc tên.

**Các câu:** `q_00195e1e4049`, `q_0f6233b739e9`, `q_40de33fe6cdc`, `q_7aab9df093c7`, `q_028dcfb561ea`, `q_2c664c3eaf2c`, `q_73a245d4339b`, `q_8f39454cd859`, `q_994960428219`, `q_9c276b8f8ba6`, `q_dcab2f85301d`, `q_e3047e65e537`, `q_ed9ac953351f`, `q_2dda154fcb5a`, `q_937450753289`, `q_4d8da48b964e`, và `q_ada6457c9ccc` (đã sửa).

**Nguyên nhân quan sát được:** `data_absent` báo thiếu các khái niệm như `active_ingredient`, `big_unit`, `price_new`/`price_old`, `purchase_total`, `stock_date`, `delivery_date`, `expense_amount`. Các khái niệm này thuộc phạm vi ticket 15 (tồn kho, nhập hàng, giá, công nợ), và ticket 15 ghi là chưa xong. Gold-cleaning 11 cũng ghi các bảng nguồn có file nhưng gold chưa dựng.

**Cần kiểm trước khi kết luận:** với từng khái niệm, xác nhận cột có trong file nguồn của shop hay không. Một số khái niệm có thể bị báo thiếu do từ khoá (như trường hợp `Người bán` đã sửa), không phải do dữ liệu thiếu.

**What to build:** Với mỗi khái niệm báo `data_absent` mà file nguồn có cột, thêm từ khoá cho binding. Với khái niệm không có trong nguồn, ghi rõ để không cố trả lời.

**Blocked by:** 15 (cho phần tồn kho, nhập hàng, giá, công nợ); gold-cleaning 11.

**Status:** claimed

- [ ] Bảng: mỗi khái niệm báo thiếu → có cột trong nguồn không (theo shop).
- [ ] Từ khoá đúng được thêm vào `vocabulary.yaml`, có test cho từng cột mới.
- [ ] Số câu `wrong_unanswerable` do `data_absent` giảm trên full test.

## Comments

- 2026-11-13: mở ticket từ scan full test. Chưa sửa.
- 2026-11-13: tìm thấy một nguyên nhân cụ thể, chưa sửa.
  - Nhà thuốc biz_120, biz_122 (có thể cả biz_121, biz_123, biz_124): `Hoạt chất` và `Thuốc kê đơn` nằm ở file riêng `DanhSachThuoc.xlsx` (khoá `Mã hàng` / `Mã SKU`), README mô tả đúng hai cột này. Gold sản phẩm chỉ lấy từ `DanhSachSanPham`, không ghép nguồn thứ hai cùng grain sản phẩm, nên `active_ingredient` và `prescription_flag` bị báo thiếu.
  - Ảnh hưởng: các câu "thuốc có hoạt chất X", "thuốc kê đơn chiếm bao nhiêu %" (`q_00195e1e4049`, `q_0f6233b739e9`, `q_d201f461ba84`, `q_9ecf3882dbe4`, `q_a8978d09f36e`, `q_b6d86f76cfc9`, `q_2dad0faf7600`, `q_16cc3fc77158`, `q_da501a232d0c`).
  - Cần: gold builder ghép thuộc tính sản phẩm từ nhiều nguồn cùng khoá sản phẩm (thuộc phạm vi gold-cleaning).
  - Đã sửa riêng: `Người bán` → `employee` (biz_109, `q_ada6457c9ccc`).
- 2026-11-14: **sửa phần nhà thuốc**.
  - `binding.choose_product_attribute_sources`: nguồn khác danh mục chính, có `product_key`, chỉ chứa khái niệm của `gold_product` và thêm khái niệm danh mục chưa có (DanhSachThuoc: `active_ingredient`, `prescription_flag`). Báo cáo tồn kho (`stock_on_hand`) và dòng nhập hàng không được ghép.
  - `gold_builder._merge_product_attributes`: điền các cột đó vào `gold_product` theo mã hàng (dòng đầu tiên theo thứ tự file), không ghi đè giá trị danh mục đã có.
  - biz_120, biz_121, biz_122: `hoat_chat`, `ke_don` có dữ liệu (63/80 sản phẩm có hoạt chất, đúng với README: trống với thực phẩm chức năng, vật tư). Không còn báo thiếu `active_ingredient`, `prescription_flag`.
  - Kiểm trên gold (không qua model), 7/7 đúng: `q_d201f461ba84`, `q_2dad0faf7600`, `q_16cc3fc77158`, `q_9ecf3882dbe4`, `q_a8978d09f36e`, `q_da501a232d0c`, `q_b6d86f76cfc9`.
  - Test `TestCatalogueAttributesFromASecondList` trong `tests/test_gold_master.py`.
  - Còn lại: các khái niệm tồn kho, giá cũ/mới, nhập hàng (ticket 15); `q_00195e1e4049`, `q_0f6233b739e9` (biz_123/124, chưa kiểm).
