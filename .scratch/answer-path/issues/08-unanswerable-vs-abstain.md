# 08: Phân biệt `unanswerable` với abstain

**What to build:** Khi data thật sự không đủ để trả lời câu hỏi thì trả `unanswerable`. Khi lỗi nằm ở pipeline của mình, hoặc kết quả đáng ngờ, thì abstain. Cả hai trường hợp đều ghi lý do vào log.

**Blocked by:** 02

**Status:** resolved

- [x] Trả `unanswerable` khi xác lập được data absence. Data absence cần đủ ba điều kiện:
  - khái niệm không được bind;
  - không có cột bị từ chối nào là ứng viên cho khái niệm đó;
  - README không nhắc tới khái niệm đó.
- [x] Hard abstain kèm lý do trong các trường hợp:
  - lỗi binding hoặc lỗi dựng gold;
  - measure bị `rule_changed` ở rulebook của split;
  - kết quả rỗng hoặc NULL mà không giải thích được;
  - lỗi compiler.
- [x] Kết quả bằng 0 nhưng có nghĩa thì trả 0, không abstain. Ví dụ: kỳ hỏi nằm trong khoảng có data nhưng không có đơn nào thoả điều kiện.
- [x] Mỗi nhánh có test qua `answer_question`, dùng binding và gold tổng hợp.

## Answer

- **Kỳ nằm hoàn toàn ngoài khoảng data** (§7) trả `unanswerable`, kể cả khi đó là kỳ bị so sánh trong compare. `Failure` có cờ `data_absence`, và `answer_question` đổi failure mang cờ này thành `unanswerable` kèm reason.
  - Kỳ bắt đầu sau `as_of_date` vẫn abstain, vì nhiều khả năng là đọc sai time label.
  - "Tháng 6" không ghi năm, hỏi ngày 2025-05-14, giải theo §2 ra tháng 6/2024. Kỳ này trước data nên trả `unanswerable`.
- **Model khai báo data absence**: schema là `anyOf` [metric query, `{reasoning, output: "unanswerable", needs: [concept]}`]. Enum `needs` chỉ gồm các concept của vocabulary mà shop không phủ (`SmeGold.absent_concepts`).
  - Code quyết định qua `semantic.absence.DataEvidence`, dựng bằng `data_evidence(binding, readme, vocab)`. Absence chỉ được xác lập khi concept không được bind ở source nào, không cột nào là ứng viên (bị binding từ chối, hoặc header khớp vocabulary), và README không nhắc tới (mô tả cột, tên cột, phần chữ tự do).
  - Có `build_errors` thì không xác lập absence.
  - Lý do abstain: `absence_not_established`. Khi `SmeGold.evidence` là `None` thì claim không được đưa vào schema; nếu model vẫn trả claim thì là `invalid_query`. Prompt liệt kê các concept vắng mặt.
- **Đã có từ trước, nay có test qua `answer_question`**:
  - 0 có nghĩa trả 0 (kỳ trong data nhưng không có đơn; số đơn huỷ bằng 0);
  - hard abstain khi kết quả rỗng không giải thích được (ratio không có mẫu số), khi `rule_changed`, khi validator hoặc compiler lỗi, khi output không phải JSON.
- **Test**: `tests/test_query_unanswerable.py`. `tests/test_query_time_labels.py` đổi hai ca "trước data" từ abstain sang `unanswerable`, vì §7 nói rõ đây không phải 0.
- **Kiểm trên train** (script dev ngoài repo, không phải eval): evidence của 30 shop khớp nhãn `unanswerable` ở các câu đã đối chiếu.
  - Tồn kho, nhập hàng, công nợ: biz_103, 112, 117, 118, 105.
  - Địa chỉ khách: biz_109, 117, 118, 121, 122.
  - Kênh bán: biz_105, 121.
  - Hạn dùng: biz_106, 130.
  - Nhóm khách: biz_106.
  - Câu so sánh tháng 2 với tháng 1/2025 của biz_106 nay ra `unanswerable`, đúng gold.
- **Còn lại**:
  - Câu chủ quan (nhân viên lành nghề, khách nữ) không có concept nào trong vocabulary, nên model không khai báo được và pipeline abstain (an toàn, mất tối đa +1).
  - `runtime` (ticket 11) phải dựng `SmeGold(..., evidence=data_evidence(binding, readme, vocab))`. Chưa có runtime thì không bật nhánh này.
  - Spec yêu cầu thêm "metric query đồng thuận cao" trước khi trả `unanswerable`; việc này thuộc calibrator (ticket 13).
