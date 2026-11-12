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
