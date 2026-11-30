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
- 2026-11-14: từ scan full test (answer-path 25–30).
  - Measure nhập hàng và giao hàng (`gia_nhap_binh_quan`, `tien_nhap`, `so_dot_giao`) **không dùng được ở biz_105, biz_112, biz_117, biz_118, biz_120** dù có file nguồn (`SoNhapHang`, `SoGiaoHang`, `bang_ke_phieu_giao_hang`, `DanhSachNhapHang`): `build_gold` chưa dựng `gold_purchase*` / `gold_delivery`. Khi đó model chọn measure gần nghĩa và sai (−1): "giá nhập bình quân" → `gia_ban_ngay` (`q_144f8e62d410`, `q_f8adca719b61`, `q_d448adfd3cbe`), "đợt giao hàng" → `so_don` (`q_5d5a5ffd5606`, `q_b60ca2c9f083`, `q_da831cd15032`).
  - Cần thêm: dựng bảng gold nhập hàng, giao hàng; hoặc trước đó, chặn câu nêu khái niệm nhập/giao khi measure tương ứng không có (abstain thay vì −1).
- 2026-11-14: **nhập hàng và giao hàng: dựng gold, measure dùng được**.
  - `build_gold` dựng thêm `gold_purchase_line` và `gold_delivery` (trước đó chỉ khai báo trong `gold.yaml`, nên `cube_purchases` / `cube_deliveries` không bao giờ có).
  - `binding.choose_purchase_sources`:
    - dòng nhập là bảng có mã phiếu nhập (không có mã đơn), đạt grain `purchase_line`, có mặt hàng; bảng có giá đứng trước danh sách lô cùng phiếu;
    - phiếu nhập (ngày, nhà cung cấp, trạng thái, tổng tiền) ghép theo mã phiếu;
    - trong bảng nhập hàng, khái niệm bán hàng chung được đổi tên (`quantity` → `purchase_quantity`, `unit_price` → `purchase_unit_price`, `line_amount`, `unit`, `order_status`, `line_no`, `order_date`);
    - bảng chỉ có số liệu nhập mà "Số phiếu" bị hiểu là mã đơn: đổi thành mã phiếu nhập (biz_124);
    - phiếu nhập chỉ có một cột ngày ("Thời gian", không README): lấy làm ngày phiếu (biz_106, biz_109).
  - `binding.choose_delivery_source`; `gold_builder._delivery_sql` gom các dòng mặt hàng thành một dòng mỗi (đơn, lượt giao).
  - `vocabulary.yaml`: thêm tiêu đề cho `purchase_id`, `purchase_date`, `purchase_quantity`, `purchase_unit`, `purchase_unit_price`, `supplier`; `product_name` nhận "Product".
  - **Lỗi gold tìm thấy:** bộ lọc dòng tổng chỉ xét `quantity`, nên "Cống bê tông" ("cong ...") trong bảng giao hàng / sổ nhập bị coi là dòng "Cộng" và bị bỏ (biz_117, biz_118 thiếu 1–5 đợt mỗi tháng). Giờ xét mọi cột số lượng (`quantity`, `base_quantity`, `purchase_quantity`, `lot_quantity`).
  - Quét câu train (query dựng bằng regex, chạy trên gold): biz_117, biz_118 25/25; biz_106, 109, 123, 124 22/22 (một câu nhà cung cấp trả mã, đáp án có alias mã).
  - Test: `tests/test_gold_purchase_delivery.py` (4 test).
  - Quét lại toàn bộ 103 câu train nhập hàng / giao hàng trên code cuối: 96 đúng, 5 có đáp án `unanswerable` (shop không có dữ liệu giá nhập, measure cũng không có: đúng hành vi), 2 lệch do script quét (một câu trả mã NCC có trong alias; một câu "thangs 3/2025" script không đọc được kỳ, với kỳ đúng ra đúng đáp án). Trước khi sửa: 65 đúng, 22 câu không có measure.
  - Chưa làm: tồn kho (`stock_on_hand`, ~73 câu), lô / hạn dùng.
- 2026-11-14: **tồn kho: làm xong phần tồn cuối ngày hôm nay**.
  - `gold_stock_balance` từ báo cáo tồn (`binding.choose_stock_source`; thẻ kho có mã chứng từ không được lấy), ngày tồn là ngày "Dữ liệu có đến hết" của README (`GoldBinding.data_end_date`), không có thì ngày đơn cuối.
  - Shop không có báo cáo tồn nhưng có lô: tồn tại ngày cuối dữ liệu = lô nhập − số bán lấy từ lô + số khách trả về lô (`gold_sale_lot`, `gold_builder._stock_from_lots_sql`; README biz_121: "Hàng khách trả về lại lô đã bán").
  - `gold_unit_conversion` từ danh sách quy đổi và mục README "1 thùng = 24 lon".
  - Cube trạng thái `cube_stock` / `cube_stock_units` (`cube_stock_at(day)`, chỉ có dòng ở ngày của số tồn: ngày khác thì abstain); mặt hàng theo đúng `san_pham` của `cube_sales` nên filter `mat_hang` dùng được.
  - Measure: `ton_kho`, `gia_tri_ton_kho` (luật "Giá trị hàng tồn kho"), `ton_kho_theo_don_vi_lon` = `[ton_kho_chan, ton_kho_le]` (luật "Tồn theo đơn vị lớn"), dimension `don_vi_lon`.
  - Từ vựng: `big_unit` README neo `'^don vi lon'` (trước đó "hệ số: ... trong 1 đơn vị lớn" và "file chỉ có mặt hàng có đơn vị lớn" khớp nhầm `big_unit`), thêm tiêu đề cho `big_unit`, `factor_to_base`.
  - Quét train trên gold: tồn đơn vị cơ bản 31/31 câu có dữ liệu; dạng `[chẵn, lẻ]` 11/11 có dữ liệu (một câu script quét không tìm được đơn vị). 9 câu đáp án `unanswerable`: shop không có số tồn, measure không có.
  - Test: `tests/test_query_stock.py` (4), `TestStockFromLots` trong `tests/test_gold_purchase_delivery.py`.
  - Chưa làm: biz_123 (thẻ kho theo chứng từ), biz_124 (không có dòng bán nên không có `mat_hang`); tồn tại một ngày khác ngày cuối dữ liệu; lô / hạn dùng (~9 câu); nhiều đơn vị lớn cho một mặt hàng mà model không lọc `don_vi_lon` thì tổng sẽ sai.
