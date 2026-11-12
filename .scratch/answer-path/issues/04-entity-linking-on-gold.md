# 04: Entity linking trên gold

**What to build:** Câu hỏi nhắc tới sản phẩm, mã hàng, khách hàng hoặc nhóm hàng phải được lọc đúng theo giá trị nguyên văn trong gold. Cách nhắc có thể có dấu, không dấu hoặc viết tắt.

Cách làm:
- Code tất định đề xuất các entity candidate, mỗi candidate có điểm.
- Danh sách candidate trở thành `enum` của filter, nên LLM chỉ được chọn trong danh sách đó.

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] Index được dựng từ giá trị distinct của các cột chiều gold hiện có (tên và mã sản phẩm, khách, nhóm hàng). Mỗi giá trị truy được về provenance.
- [ ] So khớp gồm: khớp chính xác, chuẩn hoá NFC, bỏ dấu (đ→d), n-gram hoặc fuzzy. Mã có số 0 đầu và mã chữ-số được so nguyên văn.
- [ ] Hàm so khớp là hàm dùng chung, để ticket Phase 1 số 12 tái dùng được. Không dùng từ điển alias viết tay.
- [ ] Metric query có `filters` gồm dimension và giá trị. Validator từ chối giá trị không nằm trong danh sách candidate.
- [ ] Hard abstain kèm lý do khi không có candidate nào vượt ngưỡng, hoặc khi top-1 không cách top-2 đủ xa. Ngưỡng là tham số và chỉ fit trên train.
- [ ] Có test qua `answer_question` cho các trường hợp:
  - tên gõ không dấu;
  - hai giá trị gần giống nhau;
  - mã có số 0 đầu;
  - cùng một giá trị xuất hiện ở hai cột.
