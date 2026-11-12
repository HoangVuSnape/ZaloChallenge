# 15: Measure tồn kho, công nợ, nhập hàng, giá theo ngày

**What to build:** Trả lời được nhóm câu cần các bảng gold chưa có, khoảng 400 câu train. Các measure cần thêm:

- tồn kho, tách [đơn vị lớn, đơn vị cơ bản];
- công nợ: còn nợ, đã trả, nợ mới, số khách nợ, top khách nợ (dạng `table`);
- tiền nhập và giá nhập trung bình;
- đơn giá theo ngày, và cửa sổ N ngày quanh ngày tăng giá;
- số đợt giao;
- lô sắp hết hạn.

**Blocked by:** 02, 07; các bảng gold tồn kho, thanh toán, nhập hàng, lịch sử giá và giao hàng của effort gold-cleaning. Các bảng đó chưa có ticket; khi gold-cleaning mở ticket thì tách ticket này theo từng bảng.

**Status:** ready-for-agent

- [ ] Mỗi measure gắn với luật rulebook liên quan qua trường `rule` trong catalog.
- [ ] Đáp án `table` có cột đầu là tên entity, đúng format trong README cuộc thi.
- [ ] Mỗi measure có test trên gold tổng hợp.
- [ ] Số câu train có nhãn khớp tăng lên, không câu nào tụt.
