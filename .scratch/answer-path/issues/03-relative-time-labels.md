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

**Status:** ready-for-agent

- [ ] Mỗi loại time label có test qua `answer_question` với `as_of_date` cố định.
- [ ] Định nghĩa tuần (ví dụ bắt đầu từ thứ Hai) và định nghĩa kỳ được đọc từ rulebook lúc chạy. Khi một rulebook tổng hợp đổi định nghĩa, kết quả đổi theo.
- [ ] Ngày lễ âm lịch lấy từ calendar của split.
- [ ] Hard abstain kèm lý do khi time label lạ, hoặc khi khoảng ngày nằm hoàn toàn ngoài khoảng có data.
- [ ] Khoảng ngày đã giải được ghi vào log.
