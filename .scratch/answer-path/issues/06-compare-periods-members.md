# 06: So sánh hai kỳ và hai thành viên

**What to build:** Trả lời được các câu so sánh. Đáp án có thể là `number`, `percent`, `boolean` hoặc `string`. Ví dụ:

- "tháng 3 so với tháng 2 tăng bao nhiêu %";
- "ca sáng hay ca chiều bán nhiều hơn";
- "tháng này có cao hơn tháng trước không".

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] Toán tử `compare` nhận hai vế. Hai vế là hai time label, hoặc hai giá trị của cùng một dimension. Các phép so sánh: chênh lệch, % thay đổi, tỉ số, bên nào cao hơn, có hay không.
- [ ] Định dạng đáp án:
  - % thay đổi ra `percent`, âm khi giảm, làm tròn 2 chữ số;
  - "bên nào" ra `string`;
  - "có/không" ra `boolean`.
- [ ] Nếu vế gốc bằng 0 khi tính %, hard abstain và ghi lý do.
- [ ] So sánh theo ca dùng định nghĩa ca của rulebook.
- [ ] Khi ticket 03 đã xong, có thêm test cho kỳ tương đối, ví dụ "tháng này so với tháng trước".
