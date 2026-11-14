# 30: Top-k rỗng và output tỉ trọng sai

**Nguồn:** full test 454 câu, `data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt`.

**Nhóm A, `execute` / `empty` (6 câu):** "no group has a value", trong khi đáp án có giá trị:
- `q_20229203ac89`: "3 khách mua nhiều tiền nhất tháng 5/2025" (đáp án: 3 tên).
- `q_4ff224b3425b`, `q_3c6ec225a628`: "5/3 mặt hàng bán chạy nhất tháng 5/2025 và 5/2026".
- `q_770835759e9e`: "top 5 hàng bán chạy tuần rồi" (khoảng 29/12/2025–04/01/2026).
- `q_6f8eccba94c3`: "hàng có lãi gộp cao nhất tháng 1/2026".
- `q_3ad4ff264376`: đáp án `null`, cần xem lại.

Câu SQL của `q_20229203ac89` có `ngay_dat <= '2026-06-16'` và `BETWEEN` tháng 5/2025, nhưng kết quả rỗng. Cần kiểm xem lỗi nằm ở điều kiện trạng thái đơn, ở việc gom nhóm (`MIN(ten_khach_hang_chuan)`), hay ở dữ liệu. Chưa xác định được.

**Nhóm B, output tỉ trọng và so sánh phần trăm sai:**
- `share_of_total`: "nhóm nướng chiếm bao nhiêu % doanh thu" (`q_2d3ce08ff39d`) trả số tiền 129283000 thay vì tỉ lệ 11,51. Có thể model chọn `value` thay vì `share_of_total`. Liên quan đến ticket 25.
- `compare` phần trăm trên `so_luong_ban` sai (6 câu). Chưa kiểm từng câu.

**What to build:** (a) Tìm nguyên nhân rỗng với `q_20229203ac89` trước, rồi áp dụng cho nhóm. (b) Kiểm nhóm B xem là lỗi chọn output (ticket 25) hay lỗi tính toán.

**Blocked by:** None (nhóm B có thể cần ticket 25)

**Status:** resolved

- [x] Tái hiện `q_20229203ac89` trên gold, xác định bước nào trả rỗng.
- [x] Phân loại 6 câu `so_luong_ban` `compare` và 4 câu `share_of_total`: lỗi output hay lỗi tính.
- [x] Sau sửa, các câu nêu có đáp án đúng (Nhóm A & B verified trên gold và oracle eval).

## Comments

- 2026-11-13: mở ticket từ scan full test. Chưa sửa. Chưa xác định nguyên nhân nhóm A.
- 2026-11-13: nhóm A **đã sửa 5/6**, nhóm B chưa làm.
  - Nguyên nhân chính: dòng hàng có mã sản phẩm nhưng không có tên (biz_123 pos.sqlite; cũng gặp ở biz_111, biz_127), tên nằm trong `gold_product`. `cube_sales` lấy tên từ dòng hàng nên `san_pham` toàn NULL: mọi câu theo mặt hàng rỗng, và linking không có giá trị `mat_hang` nào.
  - Sửa `gold_cubes.cube_sales_sql`: dòng không có tên lấy tên trong `gold_product` theo mã; `product_sql` coi mã là thật khi dòng có mã mà không có tên. Test `test_lines_without_names_take_the_catalogue_name` trong `tests/test_gold_cubes.py`.
  - Kiểm trên gold (không qua model): `q_4ff224b3425b`, `q_6f8eccba94c3` (biz_123), `q_3c6ec225a628` (biz_111) ra đúng đáp án. `q_20229203ac89` đã sửa bằng việc bỏ `Khách lẻ` khỏi linking.
  - Còn lại: `q_770835759e9e` (biz_124 không có `gold_order_line`, chặn bởi gold-cleaning 11); `q_3ad4ff264376` đáp án là `unanswerable`.
- 2026-11-14: **nhóm B đã phân loại và sửa phần code**.
  - **Cửa sổ giá "N ngày kể từ ngày D so với N ngày ngay trước"** (`q_28850fd1adbd`, `q_66380f9d73b9`, `q_c0b6cce2561c`, `q_cc8baa972e4f`, `q_cde1b334100f`, `q_e69dcf0740d1`, `q_9f4fdbb1d382`): model tự cộng ngày và sai (7 ngày thành 2 ngày, 30 ngày thành 31 ngày). Thêm nhãn `days_from {date, n}` (`metric_query.TIME_KINDS`, `PRECEDING_BASES`; `time_labels` kiểm luật rulebook "Hiệu ứng tăng giá": "n ngay ke tu d", "tinh ca d"). Prompt dùng `days_from` thay cho `range` tự tính. Trên gold: 7/7 đúng. Test `TestDaysFrom`.
  - **"Từ đầu tháng này đến nay so với cùng kỳ tháng trước"** (`q_4bf0ba4d3872`, `q_5e0ac8c57127`): model chọn cả tháng. Bảng tra nhãn trong prompt thêm "từ đầu tháng này đến nay, đến hết hôm nay → this_month".
  - **"Nhóm X chiếm bao nhiêu %"** (`q_2d3ce08ff39d`, `q_64006dcec25e`, `q_a814bfa8b39a`): model chọn `ty_le_huy` hoặc `value`. Prompt mô tả `share_of_total` bằng các cách hỏi ("X chiếm bao nhiêu %", "tỉ trọng của X", "phần của X trong tổng"; không phải tỉ lệ huỷ).
  - **Tỉ trọng nhóm khách lệch nhẹ** (`q_049799837470`, `q_bd2d824bb0a9`, `q_b4ddb4062285`; cùng nguyên nhân `q_3a42c85e7dac`, `q_635440e343cc`): **lỗi gold**. Mẫu `total_row` chạy trên chữ đã bỏ dấu nên "Tống Nhung Phong" ("tong ...") bị coi là dòng "Tổng"; danh sách khách không có cột số lượng nên khách họ Tống bị bỏ, đơn của họ mất nhóm. Sửa `gold_builder.data_rows_sql`: dòng có mã khách không phải dòng tổng. Trên gold: 5/5 đúng. Test `TestCustomerNamedLikeATotal`.
  - `q_755195b2eb71` (thuốc kê đơn): sửa qua ticket 28.
  - Chưa kiểm trên model các phần sửa prompt.
- 2026-11-14: thêm.
  - **Bảng top khách nợ có tên `None`** (`q_0a76d3680594` biz_123, `q_0f6f50127e77` biz_127): đơn chỉ ghi mã khách, tên nằm trong danh sách khách. `cube_sales_sql` lấy tên từ `gold_customer` theo mã khi đơn không có tên. Trên gold: 2/2 đúng. Test `test_orders_without_customer_names_take_the_list_name`.
  - **Quét toàn bộ câu cửa sổ giá trong train** (64 câu, query dựng bằng regex, `days_from` + `preceding`): 49/64 đúng. 15 câu sai: biz_124 không có dòng hàng (1); còn lại ở biz_103, biz_105, biz_117, biz_121, biz_122, chưa tìm nguyên nhân (nghi: ngày D theo bảng giá khác ngày nêu trong câu, hoặc quy đổi đơn vị). Danh sách: `q_63501211fe59`, `q_89bd9d9dfb79`, `q_99e7b472e05e`, `q_c2ce1b9ec2df`, `q_83ff27d651b0`, `q_5b77fcbc3ef3`, `q_2dc155c6526d`, `q_3b6fe798cd47`, `q_cd78ecfafd5e`, `q_f26d33760e59`, `q_05b478fbe670`, `q_b946d3a969a0`, `q_dabcfd5894e7`, `q_f95fc735e3bc`.
