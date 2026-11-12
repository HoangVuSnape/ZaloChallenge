# 08: Phân biệt `unanswerable` với abstain

**What to build:** Khi data thật sự không đủ để trả lời câu hỏi thì trả `unanswerable`. Khi lỗi nằm ở pipeline của mình, hoặc kết quả đáng ngờ, thì abstain. Cả hai trường hợp đều ghi lý do vào log.

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] Trả `unanswerable` khi xác lập được data absence. Data absence cần đủ ba điều kiện:
  - khái niệm không được bind;
  - không có cột bị từ chối nào là ứng viên cho khái niệm đó;
  - README không nhắc tới khái niệm đó.
- [ ] Hard abstain kèm lý do trong các trường hợp:
  - lỗi binding hoặc lỗi dựng gold;
  - measure bị `rule_changed` ở rulebook của split;
  - kết quả rỗng hoặc NULL mà không giải thích được;
  - lỗi compiler.
- [ ] Kết quả bằng 0 nhưng có nghĩa thì trả 0, không abstain. Ví dụ: kỳ hỏi nằm trong khoảng có data nhưng không có đơn nào thoả điều kiện.
- [ ] Mỗi nhánh có test qua `answer_question`, dùng binding và gold tổng hợp.
