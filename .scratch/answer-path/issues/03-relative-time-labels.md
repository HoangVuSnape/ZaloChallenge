# 03: Time label tương đối

**What to build:** Câu hỏi có mốc thời gian tương đối được giải đúng theo `as_of_date`. Các mốc cần hỗ trợ:

- hôm nay, hôm qua;
- tuần, tháng, quý, năm này hoặc trước;
- N ngày gần nhất;
- từ đầu tháng hoặc đầu năm;
- tính đến hết ngày D;
- ngày lễ trong calendar.

LLM chỉ xuất time label. Code tất định giải label đó ra khoảng ngày.

**Blocked by:** 02

**Status:** resolved

- [x] Mỗi loại time label có test qua `answer_question` với `as_of_date` cố định.
- [x] Định nghĩa tuần (ví dụ bắt đầu từ thứ Hai) và định nghĩa kỳ được đọc từ rulebook lúc chạy. Khi một rulebook tổng hợp đổi định nghĩa, kết quả đổi theo.
- [x] Ngày lễ âm lịch lấy từ calendar của split.
- [x] Hard abstain kèm lý do khi time label lạ, hoặc khi khoảng ngày nằm hoàn toàn ngoài khoảng có data.
- [x] Khoảng ngày đã giải được ghi vào log.

## Answer

- `query/time_labels.py` giải time label ra `DateRange`. `start=None` nghĩa là từ đầu dữ liệu (dùng cho "tính đến hết ngày D").
- Đọc từ rulebook lúc chạy:
  - ngày bắt đầu tuần;
  - "N ngày gần nhất" có kể hôm nay hay không;
  - cửa sổ Tết theo ngày âm;
  - luật tháng/quý không ghi năm;
  - các dòng "tháng này", "từ đầu năm", "đến hết ngày X".
- Dòng thiếu thì báo `rule_missing`, dòng đổi thì báo `rule_changed`; cả hai dẫn tới hard abstain.
- Tết lấy theo lịch âm trong `calendar.csv`; các ngày lễ khác lấy theo cột `holiday`. Ngày lễ không có năm thì lấy lần gần nhất đã bắt đầu tính đến hôm nay.
- Kỳ nằm hoàn toàn ngoài khoảng data (tính tới `as_of`) thì hard abstain `out_of_data_range`; kỳ phủ một phần thì tính trên phần có data.
- Khoảng ngày đã giải được ghi vào `time_range` của log.
- `last_month` hiện là cả tháng trước. Luật "cùng số ngày" khi so với tháng này thuộc ticket 06.
- Test: `tests/test_query_time_labels.py`.
- Đã kiểm thêm trên rulebook và calendar thật của train và public test, ví dụ Tết 2026 = 2026-02-10..2026-02-26.
- Smoke trên train thật: 51/51 câu doanh thu hoặc số đơn có mốc tương đối (được bộ lọc chọn đúng) khớp đáp án. 10 câu trật đều do bộ lọc chọn nhầm câu so sánh hai kỳ (ticket 06).
