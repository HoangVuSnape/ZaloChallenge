# 06: So sánh hai kỳ và hai thành viên

**What to build:** Trả lời được các câu so sánh. Đáp án có thể là `number`, `percent`, `boolean` hoặc `string`. Ví dụ:

- "tháng 3 so với tháng 2 tăng bao nhiêu %";
- "ca sáng hay ca chiều bán nhiều hơn";
- "tháng này có cao hơn tháng trước không".

**Blocked by:** 02

**Status:** resolved

- [x] Toán tử `compare` nhận hai vế. Hai vế là hai time label, hoặc hai giá trị của cùng một dimension. Các phép so sánh: chênh lệch, % thay đổi, tỉ số, bên nào cao hơn, có hay không.
- [x] Định dạng đáp án:
  - % thay đổi ra `percent`, âm khi giảm, làm tròn 2 chữ số;
  - "bên nào" ra `string`;
  - "có/không" ra `boolean`.
- [x] Nếu vế gốc bằng 0 khi tính %, hard abstain và ghi lý do.
- [x] So sánh theo ca dùng định nghĩa ca của rulebook.
- [x] Khi ticket 03 đã xong, có thêm test cho kỳ tương đối, ví dụ "tháng này so với tháng trước".

## Answer

- Metric query có `output: compare` với `compare: {op, against}`.
  - `op` là một trong `difference | pct_change | ratio | which_higher | is_higher`.
  - `against` là một time label, `{kind: preceding}` (cùng số ngày ngay trước kỳ hỏi, ví dụ "so với trước Tết"), hoặc một thành viên `{dimension, value}`.
  - Vế hỏi là chính query (`time`, `filters`); vế so thay kỳ hoặc thay đúng filter của dimension đó.
- Định dạng đáp án:
  - `pct_change` = (hỏi − so) / so, ra `percent`, 2 chữ số, âm khi giảm;
  - `difference` = hỏi − so, giữ answer format của measure;
  - `ratio` ra `number`, 2 chữ số;
  - `which_higher` ra `string`;
  - `is_higher` ra `boolean`.
  - Dòng §1 "Phần trăm thay đổi" và "Chênh lệch", cùng dòng §9 `boolean`, được kiểm lúc chạy. Rulebook đổi thì hard abstain `rule_changed`.
- Vế so bằng 0 khi tính `pct_change` hoặc `ratio` thì hard abstain `zero_base` và ghi lý do. Kỳ so nằm ngoài dữ liệu thì abstain `out_of_data_range`.
- "Tháng này" so với "tháng trước" lấy cùng số ngày: từ ngày 1 đến ngày trùng số với hôm nay, hoặc đến cuối tháng trước nếu tháng đó ngắn hơn. Luật đọc từ dòng §2 "Tháng này" (`resolve_compared_period` trong `time_labels.py`).
- So theo ca: `metrics.yaml` khai báo `ca_ban_hang.compare_base: sang` và nhãn đáp án (`Ca sáng`, `Ca chiều`). Rule của dimension kiểm thêm "mốc là ca sáng". Với phép số, ca sáng luôn là vế mốc, bất kể model đặt vế nào trước.
- `answer_question` kiểm mơ hồ cho cả thành viên ở vế so. Schema constrained decoding có thêm `compare`.
- Test: `tests/test_query_compare_operators.py` (`TestComparePeriods`, `TestCompareMembers`, `TestAnswerQuestion`). Có test cho kỳ tương đối "tháng này so với tháng trước".
- Smoke trên train thật, chạy script dev ngoài repo; regex đóng vai model để chọn dạng query: 123/124 câu so sánh khớp đáp án.
  - Tháng M/Y so với tháng trước: 55/56. Câu còn lại abstain `out_of_data_range`, đáp án là `unanswerable`; việc này thuộc ticket 08.
  - "Từ đầu tháng này … cùng kỳ tháng trước": 33/33.
  - Cùng tháng năm trước: 14/14.
  - Ca chiều so với ca sáng (doanh thu, số đơn; theo tháng hoặc tuần trước): 21/21.
- Chưa làm: "Tết năm nay so với Tết năm ngoái" và "N ngày kể từ ngày tăng giá so với N ngày trước". `preceding` đã đủ cho phần kỳ so, nhưng ngày tăng giá cần đọc từ bảng giá (§5), nằm ngoài ticket này.
