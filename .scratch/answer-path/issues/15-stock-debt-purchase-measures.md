# 15: Measure tồn kho, công nợ, nhập hàng, giá theo ngày

**What to build:** Trả lời được nhóm câu cần các bảng gold chưa có, khoảng 400 câu train. Các measure cần thêm:

- tồn kho, tách [đơn vị lớn, đơn vị cơ bản];
- công nợ: còn nợ, đã trả, nợ mới, số khách nợ, top khách nợ (dạng `table`);
- tiền nhập và giá nhập trung bình;
- đơn giá theo ngày, và cửa sổ N ngày quanh ngày tăng giá;
- số đợt giao;
- lô sắp hết hạn.

**Blocked by:** 02, 07; các bảng gold tồn kho, thanh toán, nhập hàng, lịch sử giá và giao hàng của effort gold-cleaning. Các bảng đó chưa có ticket; khi gold-cleaning mở ticket thì tách ticket này theo từng bảng.

**Status:** claimed

- [ ] Mỗi measure gắn với luật rulebook liên quan qua trường `rule` trong catalog.
- [ ] Đáp án `table` có cột đầu là tên entity, đúng format trong README cuộc thi.
- [ ] Mỗi measure có test trên gold tổng hợp.
- [ ] Số câu train có nhãn khớp tăng lên, không câu nào tụt.

## Comments

- 2026-11-12: làm **một phần**, chưa test.
  - Xong (dạng tổng trong kỳ, hợp với compiler hiện tại): `cube_purchases`, `cube_deliveries` (`gold_cubes.build_fact_cubes`); measure `tien_nhap`, `gia_nhap_binh_quan` (theo số lượng nhập, đơn vị nhập), `so_luong_nhap`, `so_phieu_nhap`, `so_dot_giao`, `gia_ban_ngay` (đơn giá một đơn vị cơ bản, trước chiết khấu dòng, kể cả đơn huỷ/trả); dimension `thoi_gian_nhap`, `mat_hang_nhap`, `nha_cung_cap`, `thoi_gian_giao`. Phiếu huỷ nhận từ trạng thái phiếu đã fold.
  - **Chưa làm**: tồn kho (kể cả `[đơn vị lớn, đơn vị cơ bản]`, giá trị tồn, hết hàng cuối ngày), công nợ (còn nợ, nợ thêm, trả nợ, top khách nợ dạng `table`, tuổi nợ), lô sắp hết hạn, cửa sổ N ngày quanh ngày tăng giá. Các measure này là **trạng thái tại cuối ngày X** (tính từ đầu dữ liệu, lấy bản ghi mới nhất theo mặt hàng/đơn rồi mới cộng), compiler hiện chỉ có tổng trong một khoảng. Cần thêm một kiểu tổng hợp "state as of" (và output `table`) trước khi khai báo các measure đó.
- 2026-11-13: tạm dừng phần còn lại; ưu tiên ticket 17 (hạn image 16/11).
  - Train theo nhóm: công nợ ~116 câu (number 68, table 19, list 25), cửa sổ giá ~90 câu (percent), tồn kho ~73 câu (number 47, list `[đơn vị lớn, lẻ]` 16), lô / hạn dùng ~22 câu.
  - Thiết kế dự kiến cho "trạng thái tại ngày X": mỗi cube trạng thái là một table macro DuckDB `<cube>_at(at)`; compiler gắn vào câu SQL bằng CTE `WITH <cube> AS (SELECT * FROM <cube>_at(DATE 'X'))`, X = cuối khoảng thời gian (hoặc `as_of_date`), không áp time filter. Phần dòng chảy (nợ thêm, trả nợ trong kỳ) là cube sự kiện thường. Cần thêm output `table` (cột đầu là tên entity) và list hai số.
  - Cửa sổ giá có thể đã diễn đạt được bằng `compare` + `preceding` trên `so_luong_ban` khi câu nêu ngày D; cần kiểm trên câu train trước khi viết toán tử riêng.
  - **Blocker dữ liệu**: gold của biz_124 (22 câu công nợ) không có `gold_payment`, `gold_order_line`, `gold_stock_balance`, `gold_purchase_line` dù có file nguồn; xem gold-cleaning 11.
- 2026-11-13 (phiên công nợ): **xong phần công nợ**, chưa commit.
  - Binding: `GoldBinding.payment_source` (grain `payment`); thiếu cột thời điểm thu thì lấy cột ngày duy nhất còn trống của sổ quỹ (`Thời gian` ở biz_106/109). Header `payment_time` thêm `ngay_gio_thu`, `thoi_gian_thu`... `gold_payment` dựng được ở biz_106/109/111/123/124/127/129.
  - Cube: `cube_debt` (mỗi đơn: phải trả, trả trong ngày mua, nợ thêm), `cube_debt_payments` (khoản trả sau ngày mua), cube trạng thái `cube_debt_state` = table macro `cube_debt_state_at(day_end)` (`state: true` trong metrics.yaml; compiler gọi macro ở ngày cuối của kỳ thay vì lọc thời gian).
  - Measure: `con_no` (top_k ra `table` khach_hang/so_tien_no qua `answer.ranked_table`), `so_khach_no`, `con_no_tuoi_0_7`, `con_no_tuoi_8_15`, `con_no_qua_7_ngay`, `con_no_qua_15_ngay`, `con_no_theo_tuoi` và `no_them_va_tra_no` (`agg: bundle`, đáp án list), `tra_no`, `no_them`. Dimension `khach_hang` dùng thẳng trên cube công nợ (cube mang đủ cột khách của cube_sales).
  - Kiểm: `tests/test_query_debt.py`; sweep query dựng bằng regex trên câu công nợ train (không qua model): 108/108 đúng ở 7 shop. Chưa chạy qua Qwen (endpoint Kaggle offline lúc làm).
  - Còn lại: tồn kho, lô / hạn dùng, cửa sổ giá.
