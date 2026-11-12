# 07: Toán tử bổ sung — share of total, đếm có ngưỡng, xu hướng, lọc giá trị đơn

**What to build:** Trả lời được bốn dạng câu:

- "món X chiếm bao nhiêu % doanh thu";
- "bao nhiêu khách mua từ N đơn trở lên";
- "doanh thu có tăng đều qua các tháng không";
- "bao nhiêu đơn có giá trị từ 55k trở lên".

**Blocked by:** 05

**Status:** resolved

- [x] `share_of_total`: tử số lọc theo entity hoặc nhóm, mẫu số là toàn bộ cùng kỳ; kết quả kiểu `percent`.
- [x] `having_count`: đếm số thành viên của một dimension (khách, ngày, sản phẩm) có measure đạt ngưỡng.
- [x] `is_monotonic`: lấy chuỗi measure theo hạt thời gian, trả `boolean` cho tăng đều hoặc giảm đều.
- [x] `value_filters`: lọc theo giá trị cấp đơn (tổng tiền đơn ≥ ngưỡng) trước khi đếm hoặc cộng.
- [x] Validator từ chối các kết hợp toán tử không cho phép.
- [x] Mỗi toán tử có test trên gold tổng hợp, so với đáp án tính tay.

## Answer

- `output: share_of_total`: tử số là query có `filters` hoặc `value_filters`; mẫu số là cùng measure, cùng kỳ, không filter (cả shop, gồm cả đơn vãng lai, §1). Kết quả là `percent`. Chỉ nhận measure cộng được (`sum | count | count_distinct`). Mẫu số bằng 0 thì abstain `zero_base`.
- `output: having_count` với `group_by` và `having: {op: ">=" | ">" | "=", threshold, as_share}`: đếm số thành viên có measure đạt ngưỡng. `as_share` cho tỉ lệ trên số thành viên có giá trị trong kỳ ("khách đã mua"), dạng `percent`. Ngưỡng mà giá trị 0 cũng thỏa thì bị từ chối, vì thành viên không có dòng trong kỳ không được đếm.
- `output: is_monotonic` với `group_by.time_grain` và `trend: increasing | decreasing`: so sánh chặt qua các kỳ. Khoảng thời gian phải ghép đủ các kỳ nguyên, ít nhất 2 kỳ. Các trường hợp sau abstain:
  - thiếu kỳ: `incomplete_series`;
  - kỳ chưa kết thúc: `partial_period`;
  - khoảng cắt ngang một kỳ: `invalid_query`.
- `value_filters: [{measure, op, value}]`: giữ các đơn có tổng của measure (cấp đơn, qua `cubes.cube_sales.order_key` trong `metrics.yaml`) đạt ngưỡng. Filter chạy trước khi đếm hoặc cộng, và dùng được với mọi output.
- Validator từ chối kết hợp sai. Mỗi output khai báo trường bắt buộc; các trường tùy chọn khác (`group_by`, `k`, `compare`, `having`, `trend`) phải null. Ngoài ra còn các ràng buộc riêng:
  - share không có filter, hoặc share trên measure ratio;
  - trend group theo dimension, hoặc không có time;
  - which_higher giữa hai kỳ;
  - value filter trên measure ratio hoặc measure của cube khác.
- Guard mới (áp cho mọi output): filter theo dimension của master cube mà không chạm dòng nào của cube số đo thì hard abstain `filter_unreachable`, không trả 0. Ví dụ: dòng bán không có mã sản phẩm nên lọc nhóm hàng không khớp. Nhóm hàng chưa từng bán cũng abstain (an toàn, mất tối đa +1).
- Test: `tests/test_query_compare_operators.py` (`TestShareOfTotal`, `TestHavingCount`, `TestIsMonotonic`, `TestValueFilters`, `TestValidator`), so với đáp án tính tay ghi trong docstring.
- Smoke trên train thật, chạy script dev ngoài repo: 61 khớp, 12 sai, 14 abstain, trên 89 câu đã map.
  - Số đơn có tiền hàng ≥ X: 15/15.
  - Số ngày doanh thu ≥ X: 11/11.
  - Doanh thu tăng liên tục / tháng sau luôn cao hơn: 18/18.
  - Share nhóm hàng: 15 khớp, 13 abstain `filter_unreachable`. Trước khi có guard, 13 câu này ra 0.0 sai; nguyên nhân là dòng bán của các shop đó không có mã sản phẩm.
  - Sản phẩm xuất hiện ở ≥ N đơn: 2/3. Câu sai lệch 1 vì dòng "Phí phục vụ" đang được tính là mặt hàng (§3).
  - Khách mua ≥ N đơn: 0/12 (11 sai, 1 abstain). Dimension `khach_hang` đang group theo tên thô. §3 yêu cầu theo mã khách nếu shop có mã, không có mã thì gộp các tên chỉ khác cách viết.
- Chưa làm (cần ticket riêng, vì ảnh hưởng cả top-k của ticket 05):
  - định danh khách theo §3;
  - loại dòng "Phí phục vụ" khỏi dimension mặt hàng;
  - nối nhóm hàng bằng tên khi dòng bán thiếu mã.
  - Trước khi xong các việc trên, `having_count` theo khách sẽ sai trên train thật.
