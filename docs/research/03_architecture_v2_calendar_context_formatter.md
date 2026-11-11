---
id: "03_architecture_v2_calendar_context_formatter"
title: "Kiến trúc v2: calendar, ngân sách context, formatter, vòng lặp và fallback"
category: "research"
status: "draft"
last_updated: "2026-11-11"
author: "Claude Code"
model: "anthropic/claude-sonnet-5-5"
role: "Researcher"
source_ref: "Việc của Tuấn sau cuộc họp: redesign kiến trúc, context window, calendar, formatter"
tags: [architecture, calendar, context-window, formatter, fallback, research]
---

# Kiến trúc v2: calendar, ngân sách context, formatter, vòng lặp và fallback

Sơ đồ (tách 2 luồng + điểm chung ở giữa): `.archify/architecture-datamate-v2-20261111-171610/datamate.html` (finalize `pass`, 4 cổng pass, `diagnostics: []`, đã kiểm tra trực quan `review-2`). Bản trước: `.archify/architecture-datamate-v2-20261111-163300/datamate.html`.

## 1. Mục tiêu

Trả lời bốn việc của Tuấn: (1) vẽ lại kiến trúc có preprocess chạy trước, vòng lặp planner ↔ DuckDB và fallback; (2) đo context window; (3) map cụm thời gian tương đối với `as_of_date`; (4) ép đầu ra đúng format cuộc thi. Chọn model là mục 7 và **chưa kết luận**.

## 2. Bối cảnh và ràng buộc

- Hai RTX 5090 32 GB, offline, tổng ≤ 15B tham số, 6 giờ cho ~500 câu **gồm cả nạp model** (`Docker_guideline.md`). Nếu nạp model mất 10 phút (giả định, chưa đo) thì còn ≈ 42 giây/câu.
- Sai −1, abstain 0: chỉ trả lời khi P(đúng) > 0,5.
- Cuộc họp ghi model phải công bố "trước ngày 4 tháng này"; tài liệu chính thức là **trước 26/10/2026** (`Rule_submission.md`, ADR 0002). Giữ 26/10. Nhóm cần đối chiếu lại với BTC nếu thật sự có mốc khác.

## 3. Luồng v2

1. **Chạy một lần trước khi hỏi:** raw → preprocess (header, 3 cleaner, ngày d/m/y, cờ bất thường) → validate raw ↔ clean (clean + remove = tổng dòng) → DuckDB → semantic catalog.
2. **Mỗi câu hỏi:** chuẩn hóa → **calendar resolver** → retrieval (catalog, rule cards, entity) → planner → DuckDB → evaluate → policy → formatter → ghi `submission.jsonl` và log.
3. **Vòng lặp:** SQL lỗi hoặc rỗng quay lại planner ≤ 3 lần; thiếu ngữ cảnh quay lại retrieval ≤ 1 lần. Hết lần, hết ~40 giây/câu, hoặc context > 80% thì abstain.
4. **Evaluate** thay ngưỡng yes/no 50% (ý của Speaker 1) bằng tiêu chí rõ: đủ ngữ cảnh, SQL chạy được, kết quả đúng hình dạng type, kỳ không vượt `as_of_date`, đã áp rule cards; mềm: đối chiếu hai đường tính, giá trị trong khoảng hợp lý.
5. d3-mini chỉ là **tín hiệu phụ** cho tới khi đo hiệu chỉnh trên train theo business.

## 4. Calendar và `as_of_date`

`calendar.csv` có cột `date, weekday (1=Thứ Hai), lunar_day, lunar_month, lunar_year, lunar_leap, holiday`, từ 2024-01-01 đến 2027-12-31 (1.461 dòng). Cột `weekday` khớp `isoweekday()` trên toàn bộ file.

Quy tắc lấy từ `rulebook.md` §2 (train); public test có rulebook khác nên resolver phải đọc theo split, không hard-code:

| Cụm | Khoảng ngày (đóng hai đầu) |
|---|---|
| hôm qua | hôm nay − 1 |
| N ngày gần nhất | hôm nay − (N−1) → hôm nay |
| tuần này | thứ Hai của tuần chứa hôm nay → hôm nay |
| tuần trước, tuần rồi | thứ Hai → Chủ nhật của tuần liền trước |
| tháng này | ngày 1 → hôm nay |
| tháng này so với tháng trước | tháng trước: ngày 1 → ngày trùng số với hôm nay, hoặc hết tháng nếu tháng trước ngắn hơn |
| từ đầu năm | 01/01 → hôm nay |
| tháng M, quý Q không ghi năm | năm nay nếu kỳ không sau hôm nay, ngược lại năm trước |
| Tết năm Y | dương lịch của 23 tháng Chạp (Y−1) → mùng 10 tháng Giêng (Y), tra `lunar_*` |

Nguyên tắc thiết kế: resolver **tính khoảng ngày trước khi sinh SQL** và đưa vào prompt; LLM không tự tính ngày.

**Đã kiểm (prototype trong kernel, chưa commit):** 12 ca biên đều đúng, gồm tuần trước từ thứ Hai, thứ Hai–Chủ nhật, tuần qua ranh giới năm (01/01/2026 → 22–28/12/2025), tháng 31 ngày so với tháng 28 ngày (năm 2026) và 29 ngày (năm 2024), tháng 01 so với tháng 12 năm trước, tháng và quý không ghi năm. Tết suy ra từ calendar: 2024 = 02/02–19/02; 2025 = 22/01–07/02; 2026 = 10/02–26/02; 2027 = 30/01–15/02. Ca khác chưa làm: ca sáng/chiều, "so với trước Tết", Tết thuộc năm ngoài calendar. Tết ngoài phạm vi calendar → abstain.

Mức độ cần: trong 3.000 câu train, "tháng này" 151, "tuần rồi/trước/qua" 114, "hôm qua" 91, "quý" 80, "ca sáng/chiều" 77, "tháng rồi/trước" 65, "N ngày gần nhất" 46, "đầu năm" 32, "Tết" 5. `as_of_date` tập trung 05–09/2026. Regex trên chỉ là đếm thô, không phải bộ phân loại.

## 5. Ngân sách context (Qwen3-8B)

Tokenizer `Qwen/Qwen3-8B` `tokenizer.json`, `max_position_embeddings` 40.960. 80% = **32.768 token**. KV cache: 36 lớp × 8 KV head × 128 × 2 (K,V) × 2 byte = 144 KiB/token, ≈ 4,5 GiB ở 32.768 token.

| Thành phần | Số token đo được |
|---|---|
| `rulebook.md` train | 4.745 |
| `rulebook.md` public test | 6.022 |
| README business (train, 30 file) | min 256, trung vị 740,5, max 3.869 |
| README business (public, 14 file) | min 257, trung vị 851, max 1.999 |
| Câu hỏi (train, 3.000) | trung vị 23, max 89 |

Phần tĩnh tối đa ≈ 9,9k token (rulebook public + README lớn nhất). Đây **chưa** gồm catalog, ví dụ dòng dữ liệu, prompt hệ thống, lịch sử vòng lặp và kết quả DuckDB — những phần chưa tồn tại để đo. Rulebook private có thể dài hơn public. Cần đo lại từng bước trên pipeline thật và cắt rule cards theo câu hỏi nếu vượt ngưỡng.

## 6. Formatter

Backend: vLLM 0.10.1.1 hỗ trợ structured output qua `guided_json`, `guided_regex`, `guided_choice`, `guided_grammar` với xgrammar hoặc guidance (tài liệu vLLM 0.10.1.1). Chưa chạy trên image.

Schema từng type (draft 2020-12, `additionalProperties: false`): `number`, `percent` (kiểu number), `string` (không rỗng), `date` (`YYYY-MM` hoặc `YYYY-MM-DD`), `boolean`, `list` (phần tử số hoặc chuỗi), `table` (`columns`, `rows`), `unanswerable` (`reason` chuỗi, tùy chọn).

**Kiểm trên `answers.jsonl` train:** 2.930/3.000 hợp lệ. 70 dòng `unanswerable` không hợp lệ vì file có `"answer": null` thay vì `reason` (§7 rulebook). Vậy file đáp án chuẩn **không dùng làm mẫu định dạng nộp** cho `unanswerable`. Phân bố: number 1.884 (toàn số nguyên, 2 âm), percent 578 (đều ≤ 2 chữ số thập phân), list 193, date 145 (16 dạng `YYYY-MM`), string 88, unanswerable 70, boolean 23, table 19 (đều 2 cột, 3 hoặc 5 dòng).

Thang xử lý lỗi: ép schema → validator → gọi lại ≤ 2 lần kèm lỗi → abstain. Formatter chỉ ép **dạng**, không quyết định **giá trị**; phần làm tròn tiền về đồng và phần trăm 2 chữ số do code tính.

## 7. Model: kết quả nghiên cứu và điều chưa biết

Không có kết luận chọn model trong tài liệu này.

- **SEA-HELM** (leaderboard.sea-lion.ai, 18/09/2026, tiếng Việt): xem hai trang đã đọc, không thấy Qwen3-8B. Các model ≤ 15B có trong bảng: SEA-LION v4.5 (Gemma E2B) 61,95; Gemma 4 E2B 61,19; MERaLiON 2 10B 51,89; Tiny Aya Water 3B 32,15. Gemma 4 31B 77,09 và Qwen 3.6 27B 76,12 vượt trần 15B. Bảng không cho biết Qwen3-8B, Qwen3.5-9B, Gemma 4 12B cái nào tốt hơn cho DataMate.
- Ứng viên còn trong trần, theo `01_inference_model_candidates.md`: Qwen3-8B (8,19B, Apache-2.0), Qwen3.5-9B (9,65B), Gemma 4 12B (11,96B; commit mới nhất 30/10/2026 sau cutoff, bản trước cutoff `707f0a3b…` 20/07/2026; cần kiểm giấy phép), Ministral-3-8B/14B. Chưa có số so sánh tiếng Việt trực tiếp.
- **Qwen3-8B tiếng Việt (báo cáo Qwen3, do nhà phát hành tự đo, arXiv 2505.09388, Table 33, chế độ thinking):** trung bình 63,5 trên MLogiQA, INCLUDE, MT-AIME24, PolyMath; Qwen3-14B 66,1; Qwen3-4B 58,6. Các bộ này đo suy luận và kiến thức, không đo đọc bảng hay sinh SQL, nên không dự báo PA của DataMate. Không tìm thấy số tương đương cho Qwen3.5-9B, Gemma 4 12B hay Ministral-3 trên tiếng Việt.
- **Gemma 4 12B, bản trước cutoff `707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7` (2026-07-20):** tag `license:apache-2.0` (card trỏ thêm tới điều khoản Gemma 4 cần đọc), `safetensors.total` = 11.959.730.224 (BF16), một file `model.safetensors`. Cộng với d3-mini (4.539.918.336 gồm 4.539.265.536 shards + 652.800 `readout.safetensors`) sẽ là 16.499.648.560, **vượt 15B**, nên Gemma 4 12B chỉ vừa nếu không dùng d3-mini (hoặc dùng helper nhỏ hơn). Tổng v1 Qwen3-8B + d3-mini = 12.730.653.696; thêm vn-spell 12.956.604.672; còn 2.043.395.328.
- **Chữ Trung:** tokenizer Qwen3-8B có 31.079/151.669 token chứa ký tự CJK (20,5%). README, rulebook, csv, câu hỏi và đáp án train không chứa CJK. `SamplingParams` của vLLM 0.10.1.1 có `logit_bias` (bị kẹp ±100), `allowed_token_ids`, `bad_words` và `logits_processors`; guided decoding là một logits processor riêng. Có thể đặt bias âm cho 31.079 token CJK, nhưng **chưa kiểm** hai processor chạy cùng nhau, ảnh hưởng tốc độ và việc lọc này không làm hỏng token tiếng Việt chung byte với ký tự khác.

Đề xuất quy trình quyết định: benchmark có đôi trên cùng tập con train đã giữ riêng theo business (không dùng public test), cùng prompt, cùng thang fallback; đo PA, tỷ lệ JSON sai, tỷ lệ ký tự CJK, giây/câu, VRAM. Chọn model cao nhất PA, không phải cao nhất leaderboard.

## 8. Rủi ro và trường hợp biên

| Rủi ro | Cách xử lý |
|---|---|
| Rulebook khác nhau theo split | Đọc rulebook từ `/data/rulebook.md`, test resolver trên cả hai split |
| Tết ngoài calendar | Abstain |
| Context vượt 80% do catalog + vòng lặp | Cắt rule cards theo câu hỏi, đo từng bước |
| JSON sai | Ép schema, gọi lại ≤ 2 lần, rồi abstain |
| Chữ Trung trong SQL/chuỗi | Ràng buộc ký tự, kiểm tra sau sinh |
| Số đo trên Mac | Tốc độ, VRAM phải đo lại trên RTX 5090 |
| Mốc "trước 4/11" trong cuộc họp ≠ 26/10 chính thức | Giữ 26/10; hỏi BTC nếu cần |

## 9. Checklist kiểm thử

- [x] Resolver: 12 ca biên đúng (prototype)
- [x] Schema: 2.930/3.000 hợp lệ; 70 `unanswerable` lệch format (đã giải thích)
- [x] Token: rulebook, README, câu hỏi đã đo
- [ ] Ca sáng/chiều, trước Tết, Tết ngoài calendar
- [ ] Resolver kiểm tra trên rulebook public test
- [ ] Đo token từng bước trên pipeline thật
- [ ] vLLM 0.10.1.1 + guided_json trên image, Blackwell
- [ ] Chặn CJK cùng guided decoding
- [ ] Benchmark có đôi các model ứng viên

> [!INFO] **Agent Attribution**
> Nghiên cứu bởi **Claude Code (anthropic/claude-sonnet-5-5)** ngày 2026-11-11 từ dữ liệu train/public test cục bộ, tài liệu vLLM 0.10.1.1, SEA-HELM và cấu hình Hugging Face. Chưa chạy model nào; số đo token dùng tokenizer Qwen3-8B.
