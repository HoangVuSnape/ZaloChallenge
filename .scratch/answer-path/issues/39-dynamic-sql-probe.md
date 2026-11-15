# 39: Thử cho model sinh SQL động trên gold (đo trần, không nộp)

**Type:** spike
**Status:** done (spike, xem Kết luận)
**Blocked by:** —
**Effort:** S

## Vì sao

Câu hỏi đặt ra: nếu đưa schema gold (bảng, cột, giá trị mẫu) cùng rulebook vào prompt rồi để model viết SQL DuckDB tự do, thì có hơn đường metric query không? ADR 0004 đã loại phương án này vì nó chỉ thêm khoảng 1,4% độ phủ và hay sai luật nghiệp vụ. Nhưng số đó đo với model 8–14B, chưa đo trên log train hiện tại.

## Cần làm

- Script dev-only `scripts/experiments/answer_path/sql_probe.py`:
  - Gọi endpoint OpenAI-compatible: OmniRouter combo `free-stack`, URL/key lấy từ `.env`.
  - Prompt gồm schema gold của shop, rulebook, `as_of_date` và câu hỏi.
  - Model trả JSON `{sql, answer_type}`, hoặc `unanswerable`.
  - Chạy SQL read-only trên DuckDB gold của shop rồi chấm theo `answers.jsonl` train.
- Mẫu đánh giá:
  - (a) Câu ngẫu nhiên từ log train.
  - (b) Các câu abstain do `model_output`.
  - Mỗi câu so với kết quả đường metric query trong log.
- Báo cáo: PA, đúng/sai/abstain theo nhóm (a) và (b), giây/câu. Thêm số câu mà SQL đúng còn metric sai hoặc abstain, và ngược lại.

## Lưu ý

- `free-stack` route sang các model lớn (đã thấy `openai/gpt-oss-120b`), vượt mức 15B và không offline. Kết quả chỉ là **trần trên** của hướng SQL. Nộp thật sẽ phải dùng Qwen3-14B, kém hơn.
- Chỉ dùng câu và đáp án train, không đụng public test.
- Không đưa vào `src/`.

## Comments

- 2026-11-15: `free-stack` thực chất là Groq `gpt-oss-120b` bản free. Giới hạn khoảng 8k token/phút, tính cả prompt và `max_tokens`. Prompt quá lớn thì bị HTTP 413, gọi dồn thì bị 429. Đã sửa:
  - schema chỉ còn `cube_*`, `gold_unit_conversion` và `calendar`;
  - bỏ §8 rulebook (gold đã xử lý cách ghi file);
  - `max_tokens` 1400, `reasoning_effort: low`.
  - Prompt còn khoảng 6k token.
- 2026-11-15: nối vào tracer.
  - Probe ghi `data/derived/sql_probe/logs/question_logs.jsonl` theo định dạng log câu hỏi, gồm `score`/`baseline_score` và token chia theo phần.
  - `scripts/tracer_web.py --source LABEL=DIR[:N]` (tối đa 2 panel), có cột điểm (mốc metric).
  - Cấu hình `tracer-sql-probe` ở `.claude/launch.json`.
  - `--to-tracer` dựng lại log từ `results.jsonl`.
- 2026-11-15: **kết quả `gpt-oss-120b`**, 99 câu, mỗi nhóm 25. 99 câu khác nhau (1 câu thuộc 2 nhóm). 88 câu qua `free-stack` (Groq), 11 câu qua `antigravity/gpt-oss-120b-medium`, gồm 4 câu đã lỗi endpoint và được hỏi lại; không còn lỗi endpoint.

  | Nhóm | SQL đúng/sai/abstain | PA SQL | PA metric |
  |---|---|---|---|
  | ngẫu nhiên | 16/9/0 | +0,28 | **+0,68** |
  | metric abstain `model_output` | 11/13/1 | −0,08 | 0 |
  | metric abstain khác | 10/11/4 | −0,04 | 0 |
  | metric sai | 12/12/1 | 0 | −1 |

  - **SQL làm đường trả lời thì thua.** Ở câu ngẫu nhiên, PA chưa bằng một nửa metric. Dùng SQL làm dự phòng cho câu metric abstain không tăng PA: trên 99 câu, tổng điểm −12 so với −8.
  - **SQL làm đường kiểm chứng thì có tín hiệu mạnh.** Xét các câu cả hai cùng trả lời: SQL ra cùng đáp án với metric thì metric đúng 15/19 (79%); khác đáp án thì metric chỉ đúng 4/26 (15%). Nếu bỏ trống khi hai đường lệch nhau, mẫu này bớt 22 câu sai và mất 4 câu đúng. Mẫu bị lệch vì cố tình lấy 25 câu metric sai, cần đo lại trên mẫu ngẫu nhiên.
  - Còn phải xem model 14B (cỡ model nộp bài) viết SQL có giữ được tín hiệu này không: `data/derived/sql_probe_qwen14b`.
- 2026-11-15: **kết quả `qwen/qwen3-14b`** (OpenRouter, thinking bật), 95/99 câu. Dừng trước khi xong vì chậm.

  | Nhóm | SQL đúng/sai/abstain | PA SQL | PA metric |
  |---|---|---|---|
  | ngẫu nhiên (24) | 12/9/3 | +0,13 | **+0,71** |
  | metric abstain `model_output` (25) | 5/17/3 | −0,48 | 0 |
  | metric abstain khác (24) | 8/13/3 | −0,21 | 0 |
  | metric sai (23) | 8/14/1 | −0,26 | −1 |

  - 14B viết SQL tệ hơn 120B nhiều. Dùng SQL làm dự phòng thì tổng điểm −23, so với −6 khi chỉ dùng metric. **Loại hẳn hướng SQL làm đường trả lời.**
  - **Tín hiệu kiểm chứng lại mạnh hơn.** SQL 14B ra cùng đáp án thì metric đúng **11/11**; khác đáp án thì metric chỉ đúng 6/29. Bỏ trống khi lệch nhau sẽ bớt 23 câu sai và mất 6 câu đúng trên mẫu lệch này.
  - Cái giá: mỗi câu thêm một lượt sinh SQL, khoảng gấp đôi thời gian model. Chỉ cần chạy SQL cho câu metric đã trả lời. Cần đo trên mẫu ngẫu nhiên lớn hơn trước khi đưa vào calibrator (ticket 38).
- 2026-11-15: **kết quả `antigravity/gemini-3.8-flash-low`** (OmniRouter), 99/99 câu, khoảng 10 s/câu. `agy/gemini-3.7-flash-low` trong combo `free-stack` không còn trong catalog (HTTP 400).

  | Nhóm | SQL đúng/sai/abstain | PA SQL | PA metric |
  |---|---|---|---|
  | ngẫu nhiên | 23/2/0 | **+0,84** | +0,68 |
  | metric abstain `model_output` | 20/5/0 | +0,60 | 0 |
  | metric abstain khác | 17/8/0 | +0,36 | 0 |
  | metric sai | 15/10/0 | +0,20 | −1 |

  - Gemini Flash viết SQL **hơn** đường metric 8B, kể cả ở câu ngẫu nhiên. Dùng SQL làm dự phòng thì tổng điểm +17, so với −8 khi chỉ dùng metric. Khác đáp án với metric thì metric đúng 0/21.
  - So ba model ở câu ngẫu nhiên, PA SQL: 14B +0,13, `gpt-oss-120b` +0,28, Gemini Flash +0,84. **Năng lực model quyết định chứ không phải thiết kế SQL.** Gemini không dùng được khi nộp (online, đóng, không rõ số tham số), nên bài nộp vẫn giữ metric query với Qwen 8B/14B.

## Kết luận spike

1. Không thêm đường SQL làm đường trả lời cho bài nộp. Với model ≤ 15B, SQL tự do thua metric query xa.
2. SQL làm **đường kiểm chứng** cho thấy tín hiệu mạnh ở cả ba model. Đáng đo trên mẫu ngẫu nhiên lớn rồi đưa vào calibrator, nhưng phải làm sau hạn 16/11.
3. Teacher cho ticket 40: Gemini Flash mạnh nhất. Tuy vậy, điều khoản API của Google hạn chế dùng output để phát triển model khác; cần đọc kỹ trước khi dùng. `gpt-oss-120b` (Apache-2.0) an toàn về giấy phép, nhưng yếu hơn.

