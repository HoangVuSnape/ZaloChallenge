# 07: Toán tử bổ sung — share of total, đếm có ngưỡng, xu hướng, lọc giá trị đơn

**What to build:** Trả lời được bốn dạng câu:

- "món X chiếm bao nhiêu % doanh thu";
- "bao nhiêu khách mua từ N đơn trở lên";
- "doanh thu có tăng đều qua các tháng không";
- "bao nhiêu đơn có giá trị từ 55k trở lên".

**Blocked by:** 05

**Status:** ready-for-agent

- [ ] `share_of_total`: tử số lọc theo entity hoặc nhóm, mẫu số là toàn bộ cùng kỳ; kết quả kiểu `percent`.
- [ ] `having_count`: đếm số thành viên của một dimension (khách, ngày, sản phẩm) có measure đạt ngưỡng.
- [ ] `is_monotonic`: lấy chuỗi measure theo hạt thời gian, trả `boolean` cho tăng đều hoặc giảm đều.
- [ ] `value_filters`: lọc theo giá trị cấp đơn (tổng tiền đơn ≥ ngưỡng) trước khi đếm hoặc cộng.
- [ ] Validator từ chối các kết hợp toán tử không cho phép.
- [ ] Mỗi toán tử có test trên gold tổng hợp, so với đáp án tính tay.
