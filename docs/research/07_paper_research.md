---
id: "07_paper_research"
title: "Nghiên cứu paper cho DataMate: kết luận và đối chiếu kiến trúc v2"
category: "research"
status: "active"
last_updated: "2026-11-14"
author: "Claude Code"
model: "anthropic/claude-opus-5-5"
role: "Researcher"
source_ref: "Gộp hai đợt nghiên cứu paper ngày 2026-11-14 (HF Papers, PapersWithCode, hội nghị) thành một tài liệu"
tags: [research, papers, table-qa, text-to-sql, abstention, architecture]
---

# Nghiên cứu paper cho DataMate: kết luận và đối chiếu kiến trúc v2

Tài liệu duy nhất cho phần nghiên cứu paper. Danh sách từng paper đã xem và kết luận nằm ở [08_paper_checklist.md](08_paper_checklist.md).

## 1. Kết luận

1. **Bài toán gần nhất đã có lời giải công khai là SemEval-2025 Task 8 (DataBench):** hỏi đáp trên bảng thật, đáp án có kiểu, có hạng mục riêng cho model < 9B. Các đội đứng đầu đều dùng một khuôn: tóm tắt bảng + vài dòng mẫu → LLM sinh code (pandas/SQL) → chạy → sửa theo thông báo lỗi → bỏ phiếu giữa nhiều ứng viên. Kiến trúc v2 đã có gần đủ, trừ bỏ phiếu.
2. **Thay đổi đáng làm nhất:** sinh nhiều ứng viên, chạy hết, **bỏ phiếu theo kết quả thực thi**, trả lời khi đa số > 1/2 đồng ý, ngược lại abstain. Ý này xuất hiện độc lập ở SIGMOD (DeepEye-SQL), ICLR workshop (ReFoRCE), SemEval (Samsung) và Snowflake (Query and Conquer). Không cần huấn luyện; có thể thay d3-mini và trả lại ~4,5B tham số.
3. **Cắt Phase 1** xuống loader tối thiểu: các hệ thống SemEval chỉ làm sạch tên cột, parse giá trị và lập bản tóm tắt bảng.
4. **Một LLM vừa suy luận vừa viết code** tốt hơn chuỗi nhiều agent với model nhỏ (ScottyPoseidon, hạng 1 nhóm ≤ 8B).
5. **Tiếng Việt:** không có phương pháp text-to-SQL/Table QA tiếng Việt cần áp dụng riêng; chỉ có ViText2SQL (dịch từ Spider, giấy phép chỉ nghiên cứu).

## 2. Phạm vi và ràng buộc

Ràng buộc dùng để xếp loại paper: còn 2 ngày; offline; tổng ≤ 15B tham số; không kịp huấn luyện; câu hỏi tiếng Việt nhiễu; sai bị −1, abstain 0. Paper phương pháp phải có số trên benchmark so với baseline mới được xét.

## 3. Cách tìm

| Nguồn | Cách dùng | Ghi chú |
|---|---|---|
| HF Papers ("Search any paper with AI") | API `/api/papers/search`, 37 truy vấn ngắn theo 9 bài toán con | Truy vấn tối đa 250 ký tự; tìm theo ngữ nghĩa nên câu dài nhiều ý cho kết quả chung chung |
| PapersWithCode (chat AI) | 2 lượt hỏi, lượt 2 lọc "chỉ paper có repo, inference-time, ≤ 15B" | Cần đăng nhập HF và cấp quyền OAuth |
| OpenReview (ICLR, NeurIPS, ICML, TMLR, workshop) | API `notes/search`, 13 truy vấn, chỉ giữ bài đã nhận | PDF và `/notes?id=` bị chặn bằng bot check |
| ACL Anthology (ACL, EMNLP, NAACL, Findings, SemEval) | Web search theo site, đọc PDF | Nguồn quan trọng nhất cho Table QA |
| PVLDB, SIGMOD, AAAI, WWW | Web search | Bài DB thường kèm code |
| Hội nghị Việt Nam (VLSP, RIVF, KSE, PACLIC) | Web search | Chỉ thấy ViText2SQL |
| DBLP, Semantic Scholar | — | DBLP chặn bot, Semantic Scholar lỗi 429 khi không có key |

Keyword theo bài toán con:

| Bài toán con | Keyword |
|---|---|
| Agent QA trên bảng bằng code | `table question answering agent python code execution`; `SemEval-2025 Task 8 DataBench`; `LLM agent data analysis spreadsheet pandas` |
| Text-to-SQL với model nhỏ | `text-to-SQL small open-source language model`; `text-to-SQL self-correction execution feedback` |
| Chọn ứng viên | `execution-based self-consistency text-to-SQL`; `SQL candidate selection` |
| Liên kết giá trị | `schema linking database value retrieval text-to-SQL` |
| Abstain | `text-to-SQL abstention unanswerable`; `TrustSQL penalty-based scoring` |
| Bảng tính lộn xộn | `spreadsheet table detection header LLM`; `messy table normalization LLM` |
| Luật nghiệp vụ | `domain knowledge evidence text-to-SQL` |
| Thời gian | `temporal expression relative date resolution` |
| Định dạng đầu ra | `constrained decoding JSON schema` |
| Tiếng Việt | `Vietnamese text-to-SQL`; `Vietnamese table question answering` |

## 4. Đối chiếu kiến trúc v2

Kiến trúc v2 ([03_architecture_v2_calendar_context_formatter.md](03_architecture_v2_calendar_context_formatter.md)): preprocess → DuckDB → semantic catalog; mỗi câu: chuẩn hóa → calendar resolver → retrieval → planner → DuckDB → evaluate → policy → formatter; lặp ≤ 3 khi SQL lỗi; d3-mini làm tín hiệu phụ.

| Thành phần v2 | Paper cho thấy | Đề xuất |
|---|---|---|
| Preprocess nhiều tầng (Phase 1: catalog, column role, relationship…) | Samsung, ScottyPoseidon chỉ làm sạch tên cột, parse giá trị, đưa tóm tắt bảng + dòng mẫu | **Cắt** còn: mọi sheet/CSV/SQLite → DuckDB giữ header gốc, gộp sheet tháng cùng header, dò dòng tiêu đề đơn giản, profile bảng |
| Semantic catalog | Samsung chọn cột bằng LLM (~95% recall); "Death of Schema Linking": schema nhỏ thì đưa hết | **Giữ, đơn giản hóa**: bảng + cột + kiểu + 3 giá trị mẫu; chỉ cắt khi vượt ngân sách token |
| Entity linking | CHESS tra giá trị trong DB theo keyword | **Bản nhẹ**: so khớp mờ trên giá trị không dấu, đưa top-k vào prompt |
| Calendar resolver tất định | XiYan-DateResolver tách đúng như vậy | **Giữ nguyên**, commit prototype vào `src/` |
| Planner một đường SQL, lặp khi lỗi | Mọi hệ thống mạnh: nhiều ứng viên + bỏ phiếu theo kết quả | **Thêm** N ứng viên (SQL, có thể thêm pandas), mỗi ứng viên có vòng sửa lỗi |
| Evaluate + d3-mini | DeepEye-SQL, ReFoRCE, Samsung: đồng thuận là tín hiệu tin cậy; ProbGate: log-prob | **Policy = tỷ lệ đồng thuận** (+ log-prob phụ), ngưỡng chọn trên holdout train; bỏ d3-mini nếu đủ |
| Rule cards | Evidence trong BIRD, SEED | **Giữ**, đọc `/data/rulebook.md` lúc chạy |
| Formatter guided_json | Constrained decoding đúng dạng, không đúng nội dung | LLM chỉ chọn `type`; code tính giá trị; formatter tất định |
| Thinking không giới hạn | Samsung: model reasoning nghĩ quá dài ở câu mơ hồ | **Đặt trần** token thinking |
| Nhiều agent | ScottyPoseidon: một LLM thống nhất tốt hơn | **Một prompt** sinh code |

## 5. Kế hoạch 2 ngày

**Ngày 1 — pipeline chạy hết trên train**

1. Loader tối thiểu → DuckDB.
2. Profile bảng + chỉ mục giá trị chuỗi không dấu.
3. Calendar resolver vào `src/`.
4. Một prompt: câu hỏi (raw + chuẩn hóa) + khoảng ngày + rule cards + profile + giá trị khớp → SQL; sửa lỗi ≤ 2 lần.
5. Formatter theo `type`; ghi `submission.jsonl` + log.
6. Chấm trên holdout train theo business.

**Ngày 2 — chính xác và abstain**

7. N ứng viên, bỏ phiếu theo kết quả thực thi.
8. Chọn ngưỡng đồng thuận (và log-prob) tối đa PA; dưới ngưỡng → abstain.
9. Few-shot từ các câu train chạy đúng, truy hồi theo độ tương tự.
10. Đo giây/câu, VRAM trên RTX 5090; khóa seed.

## 6. Rủi ro và giới hạn

- Mọi con số trong paper là tiếng Anh; phải đo lại trên holdout train.
- Bỏ phiếu chỉ hiệu quả khi các ứng viên đa dạng; nếu cùng hiểu sai một luật nghiệp vụ, đồng thuận cao vẫn sai. DPC (pandas đối chiếu SQL) giảm rủi ro này nhưng tốn thời gian.
- N ứng viên × vòng sửa lỗi làm tăng thời gian/câu.
- Một số paper ✅ chưa ghi đủ số benchmark (đánh dấu trong checklist).
- Một số paper ID trong [01_model_decision.md](01_model_decision.md) (HarnessSQL, ViHallu, ABISS, Query and Conquer…) chưa được kiểm lại bằng paper-scout.

## 7. Cube semantic layer: còn phù hợp không?

Khảo sát tài liệu chính thức Cube (đã gộp khảo sát ngày 2026-11-08/10 của Codex, nay xóa file riêng; bản gốc xem lịch sử git). Chưa chạy Cube.

**Cube làm gì, từng bước (ai viết):**

| # | Bước | Ai viết |
|---|---|---|
| 1 | Client gửi truy vấn JSON/SQL API, chỉ được gọi tên member đã khai báo | Người viết model |
| 2 | Thay member của view bằng member của cube gốc | Tự động, từ `views`/`join_path` người viết |
| 3 | Chọn đường join theo các `joins` có hướng; nhiều đường thì phải chỉ `join_path`, không có thì lỗi "Can't find join path" | Người khai báo join và quan hệ |
| 4 | Nhiều bảng fact: mỗi fact một subquery tổng hợp, ghép bằng FULL JOIN trên dimension chung | Tự động; người khai báo join từng fact tới dimension chung |
| 5 | Sinh SQL: bảng fact ở vế trái LEFT JOIN; dimension → SELECT/GROUP BY; measure `type`+`sql` → hàm tổng hợp; `filters` → `CASE WHEN` trong hàm tổng hợp | Người viết `sql`, `type`, `filters`; phần ghép tự động |
| 6 | Chống fan-out: mọi cube có join phải khai `primary_key`; measure bên "một" của join one_to_many bị nhân và không dùng được pre-aggregation (docs không nói cơ chế chống đếm trùng) | Người khai khóa |
| 7 | Khớp pre-aggregation (rollup trước, khớp đầu tiên thắng; measure không cộng được như count_distinct không khớp) | Người khai pre-aggregation |
| 8-9 | Cache kết quả, rồi chạy trên Cube Store hoặc nguồn | Tự động |

Phần AI (Analytics Chat, MCP `chat`, certified queries, evals, Semantic Model Agent) nằm trong Cube Cloud, dùng LLM do Cube cung cấp hoặc BYOM bản Enterprise, cần mạng; tài liệu không công bố số accuracy nào. AI sinh truy vấn trên semantic model, không phải SQL tự do. Phần dùng được offline chỉ là Cube Core: một bộ biên dịch có sẵn model do **người** viết (hoặc sinh bằng Jinja/Python).

**Dữ kiện kỹ thuật bổ sung (nguồn: [docs.cube.dev](https://docs.cube.dev), [repo](https://github.com/cube-js/cube)):**

- Có driver DuckDB (`CUBEJS_DB_DUCKDB_DATABASE_PATH`); mã driver có đường gọi `INSTALL`/`LOAD` extension, nên phải khóa version và chuẩn bị extension trước. Batching mặc định để build pre-aggregation không chạy với DuckDB read-only.
- Cube Store là process riêng trong production, khác với image một container của cuộc thi. Tự host và có driver local không chứng minh chạy được dưới `--network none`.
- Sinh model: Playground có nút Generate Data Model (thao tác giao diện); YAML hỗ trợ Jinja/Python để sinh lúc biên dịch. `meta.ai_context` tối đa 2.000 ký tự, chỉ ở view/member.
- Licence: backend Apache-2.0, client MIT; phải rà licence toàn bộ image và dependency.
- Hai SQLite được khảo sát không khai khóa ([raw-table profile](../02_data_normalization/00_raw_table_profile.md)); không tự coi một cột hay vị trí dòng là khóa nghiệp vụ.
- Ví dụ vì sao không có một bộ lọc "đơn hợp lệ" chung: rulebook train loại đơn có hàng trả khi tính doanh thu nhưng vẫn tính vào công nợ ([rulebook](../../data/raw/train/rulebook.md) mục 1, 4, 5); rulebook khác nhau theo split.

**Bằng chứng định lượng (chỉ bài có số):**

| Nguồn | Thiết lập | Kết quả | Độ tin |
|---|---|---|---|
| Rumiantsau & Fokeev, [2604.25149](https://arxiv.org/abs/2604.25149) (repo benchmark nằm ở `cubedevinc`, tức gần nhà cung cấp) | Contoso Retail trên ClickHouse, 100 câu, 3 model lớn; schema vs schema + **tài liệu markdown 4 KB viết tay** về measure, quy ước, luật phân biệt | 45,5–50,5% → 67,7–68,7% (+17 đến +23 điểm); đổi model trong cùng hạng không khác biệt | Có kiểm định (p < 0,01) nhưng "semantic layer" thực chất là tài liệu ngữ cảnh, không có bước biên dịch |
| dbt Labs, [blog 2026](https://docs.getdbt.com/blog/semantic-layer-vs-text-to-sql-2026) | 11 câu, 20 lượt/model, ACME Insurance | Claude Sonnet 4.6 90,0% → 98,2%; GPT-5.3-Codex 84,1% → 100% | Nhà cung cấp, mẫu nhỏ; câu nhiều join thì semantic layer 0% còn text-to-SQL 48–100% |
| AtScale, [BigDataWire 2024](https://bigdatawire.com/2024/08/15/atscale-claims-text-to-sql-breakthrough-with-semantic-layer) | TPC-DS, Gemini 1.5 Pro | 20% → 92,5%, chấm tay | Nhà cung cấp |

Chưa đọc được phần thân PDF 2604.25149 (số bảng, cách chấm, câu semantic layer làm hỏng). Chưa thấy số nào so sánh semantic layer **tự sinh** với baseline, và không có số cho model ≤ 15B.

**Đối chiếu ràng buộc DataMate:**

- Mức tăng đo được đến từ **ngữ cảnh nghiệp vụ viết sẵn** (công thức, luật, từ đồng nghĩa). DataMate đã có đúng thứ đó ở dạng rule cards từ `/data/rulebook.md` + profile bảng; phần biên dịch của Cube không được chứng minh là nguồn của mức tăng.
- Bảng đổi theo split, không có người viết model: phải tự sinh model bằng LLM 9B, và model sai (khóa, grain, measure) làm hỏng mọi câu. Cube còn đòi `primary_key` mà SQLite của train không khai khóa.
- Chỉ truy vấn được member đã khai báo; câu hỏi cần giá trị gốc, danh sách, công thức động phải có đường SQL tự do, nên vẫn cần DuckDB trực tiếp.
- Cube Core + Cube Store trong một container offline chưa ai kiểm; còn 2 ngày đến 16/11. Phần AI không chạy offline.
- Sai là −1, nên một lớp trung gian có thể "trả lời tự tin nhưng sai" (dbt: 0% ở câu nhiều join) là rủi ro lớn hơn lợi ích.

**Kết luận: bỏ Cube làm thành phần; chỉ mượn 4 ý, không thêm thành phần mới.**

1. *Measure có filter* (`CASE WHEN` trong hàm tổng hợp): viết rule card thành **đoạn SQL mẫu có tên** (doanh thu, công nợ… mỗi cái một bộ lọc) và đưa vào prompt, thay vì chỉ mô tả bằng lời. Rẻ, không cần engine.
2. *Kiểm fan-out*: sau khi sinh ứng viên SQL có join, so số dòng/tổng tiền trước và sau join; lệch thì ứng viên bị loại khỏi phiếu. Thay cho cơ chế `primary_key` của Cube.
3. *Mô tả + từ đồng nghĩa trên cột* (`ai_context`): đã có trong catalog v2; giữ.
4. *Certified queries và evals*: tương ứng few-shot lấy từ câu train chạy đúng và chấm theo kết quả thực thi trên holdout train (đã nằm trong kế hoạch ngày 2).

**Chỉnh v2:** không đổi kiến trúc. Chỉ thêm (1) và (2) vào bước rule cards và bước bỏ phiếu. Hướng "semantic layer nhẹ" trong 00_cube mục 6 nhánh B chỉ đáng làm nếu holdout train cho thấy câu sai chủ yếu do luật nghiệp vụ; hiện chưa có số đo.

> [!INFO] **Agent Attribution**
> Nghiên cứu bởi **Claude Code (anthropic/claude-opus-5-5)** ngày 2026-11-14 qua HF Papers API, PapersWithCode chat, OpenReview API và web search (ACL Anthology, PVLDB, SIGMOD, AAAI, WWW). Mục 7 (Cube) bổ sung bởi **Claude Code (claude-sonnet-5-5)** cùng ngày, từ tài liệu chính thức Cube và web search; chỉ đọc được abstract của 2604.25149. Chưa chạy thử phương pháp nào.
