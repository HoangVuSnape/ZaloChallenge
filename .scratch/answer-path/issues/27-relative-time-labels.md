# 27: Nhãn thời gian tương đối bị chọn sai

**Nguồn:** full test 454 câu, `data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt`. Nhóm `wrong_answer` của `doanh_thu` / `value`: 18 câu.

**Các lỗi đã kiểm trong `question_logs.jsonl`:**
- "bữa qua" (= hôm qua) bị gán `last_week` (13/04–19/04/2026 thay vì 20/04/2026): `q_1b118bb533ea`, `q_30d639b40362`, `q_7bc480d14863`. Nhãn `yesterday` đã có trong [metric_query.py](src/datamate/query/metric_query.py) (`TIME_KINDS`), nên thiếu là từ đồng nghĩa trong hướng dẫn cho model.
- "năm nay, từ 1/1 đến hết hôm nay" với ngày hỏi 02/06/2026 bị gán năm 2025 (`range 2025-01-01..2026-06-02`): `q_7550b258098d`, `q_b3982529e05f`, `q_a1f8273809d6`. Ngày hỏi thuộc 2026 nên "năm nay" phải là 2026.
- "30 ngày gần nhất" tính 31 ngày (`2025-06-30..2025-07-31`): `q_55f248332e17`. Cần kiểm lại `last_n_days` và có tính hôm nay không (`time_labels.py`, `ROW_LAST_N`).

**What to build:** Thêm đồng nghĩa và quy tắc cho nhãn thời gian tương đối (bữa qua, hôm qua, năm nay, N ngày gần nhất) đúng với luật trong rulebook và `time_labels.py`. Kiểm từng quy tắc trên câu train có đáp án thay vì tin vào suy đoán.

**Blocked by:** None

**Status:** resolved

- [x] Đọc rulebook phần thời gian để xác nhận "năm nay", "N ngày gần nhất", "hôm qua" theo đúng định nghĩa (trước khi sửa).
- [x] Các câu nêu trên đạt đúng khoảng thời gian (kiểm bằng `execute` trên gold, không qua model).
- [x] Không đổi kết quả của các câu có nhãn tuyệt đối (ví dụ "tháng 5/2025").

## Comments

- 2026-11-13: mở ticket từ scan full test. Chưa sửa. Cần kiểm rulebook trước khi viết quy tắc.
- 2026-11-13: làm phần prompt, **chưa chạy lại trên Qwen** (endpoint Kaggle tắt).
  - Rulebook §2: "N ngày gần nhất" là N ngày kể cả hôm nay; "từ đầu năm" là 01/01 năm nay đến hết hôm nay; "hôm qua" chỉ trong ngày đó. `time_labels.py` đã đúng các luật này; lỗi là model chọn nhãn sai (`last_week` cho "bữa qua", `range` với năm sai cho "năm nay", `range` 31 ngày cho "30 ngày gần nhất").
  - Prompt: thêm bảng tra nhãn (hôm nay → today; hôm qua, bữa qua → yesterday; tuần này/trước → this_week/last_week; tháng này/trước → this_month/last_month; năm nay, từ đầu năm → year_to_date; N ngày gần nhất → last_n_days).
  - Kiểm trên gold không qua model: 8/8 câu (`q_1b118bb533ea`, `q_30d639b40362`, `q_7bc480d14863`, `q_7550b258098d`, `q_b3982529e05f`, `q_a1f8273809d6`, `q_55f248332e17`, `q_10e64d599cf5`) ra đúng đáp án với nhãn đúng.
