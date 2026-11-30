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

> [!WARNING] **Đính chính 2026-11-14.** Bản đầu của mục này và mục 4–5 được viết khi chưa đọc pipeline dữ liệu của team (nhánh `feature/integrate-datamate-preprocessing`: ADR 0003, ADR 0004, audit 44 SME). Hai kết luận cũ "cắt Phase 1" và "SQL tự do nhiều ứng viên + bỏ phiếu" **sai** với dữ liệu thật và đã được thay. Xem mục 8.

1. **Bài toán gần nhất đã có lời giải công khai là SemEval-2025 Task 8 (DataBench):** hỏi đáp trên bảng, đáp án có kiểu, có hạng mục riêng cho model < 9B. Các đội đứng đầu dùng khuôn: tóm tắt bảng + vài dòng mẫu → LLM sinh code → chạy → sửa theo lỗi → bỏ phiếu. **Giới hạn quan trọng:** bảng DataBench sạch và mỗi câu chỉ một bảng, nên bằng chứng này không chuyển thẳng sang dữ liệu raw của DataMate.
2. **Điều còn dùng được từ paper:** đồng thuận giữa các lần sinh là tín hiệu để abstain (DeepEye-SQL, ReFoRCE, Samsung, Query and Conquer). Dùng làm **một đặc trưng của calibrator** trên metric query (ADR 0004 §9), không phải đường trả lời chính. Bỏ phiếu trên SQL tự do chỉ an toàn khi bảng nguồn đã đúng; nếu các ứng viên cùng đọc nhầm bảng hoặc cộng dòng tổng thì đồng thuận cao vẫn sai.
3. **Không cắt Phase 1.** Dữ liệu raw rất bẩn (mục 8). Lớp silver → gold có binding theo README quyết định độ đúng: đúng 340/340 câu mẫu train, so với 166/278 của engine cũ chưa có lớp này.
4. **Đường trả lời của team (ADR 0004) là hướng đúng:** LLM chỉ sinh metric query có ràng buộc schema, compiler tất định chạy trên gold. Nó trùng với bằng chứng về semantic layer (mục 7) và với các ý rút ra từ paper (entity linking trên dữ liệu, calendar tất định, formatter tất định, không thinking dài).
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

Bảng gốc đối chiếu paper với v2. Cột cuối là kết luận sau khi đối chiếu với pipeline thật của team (ADR 0003, 0004).

| Thành phần | Paper cho thấy | Pipeline thật của team | Kết luận |
|---|---|---|---|
| Preprocess (Phase 1) | Samsung, ScottyPoseidon chỉ làm sạch tên cột trên bảng DataBench sạch | Silver lossless + gold theo khái niệm, binding bằng README, invariant gate độc lập (ADR 0003) | **Giữ nguyên, không cắt.** Bằng chứng paper không áp dụng được cho dữ liệu này |
| Catalog / schema | "Death of Schema Linking": schema nhỏ thì đưa hết | Gold có schema cố định; available catalog lọc tất định theo binding | **Giữ.** Không cần schema pruning |
| Entity linking | CHESS tra giá trị trong DB | Index trên giá trị gold, so khớp không dấu, top-k thành `enum` (ADR 0004 §4) | **Đã có**, trùng ý |
| Calendar | XiYan-DateResolver | Time label → resolver dùng `as_of_date`, calendar, rulebook (ADR 0004 §5) | **Đã có** |
| Planner | Nhiều ứng viên SQL + bỏ phiếu | Một metric query có ràng buộc schema; không có SQL tự do | **Không thêm SQL tự do.** Giữ đường metric query |
| Policy / abstain | Đồng thuận (DeepEye-SQL, ReFoRCE, Samsung), log-prob (ProbGate), chấm có phạt (TrustSQL) | Hard abstain + calibrator trên đồng thuận k lần, điểm link, log-prob, regex (ADR 0004 §9) | **Đã có**, trùng ý. Không dùng d3-mini |
| Rule cards | Evidence trong BIRD, SEED | Luật §1–§7 nằm trong `metrics.yaml`, đọc `rulebook` lúc chạy | **Đã có** |
| Formatter | Constrained decoding đúng dạng, không đúng nội dung | `answer_type` và format do code quyết (ADR 0004 §7) | **Đã có** |
| Thinking | Samsung: nghĩ quá dài ở câu mơ hồ | Greedy, không thinking dài, trường `reasoning` ~128 token | **Đã có** |
| Nhiều agent | ScottyPoseidon: một LLM tốt hơn | Một lần gọi sinh metric query | **Đã có** |

## 5. Kế hoạch 2 ngày

Kế hoạch gốc (loader tối thiểu, SQL nhiều ứng viên) đã bị thay. Thứ tự đúng theo trạng thái thật của team, hạn image 16/11:

1. **Ticket answer-path 17 trước hết:** tải weights, điền `models/manifest.toml`, chạy `predict.sh` với model thật trên một SME train, đo giây/câu, build image, chạy `--network none` trên public test, kiểm determinism. Không có image thì 0 điểm; đến 2026-11-13 pipeline mới chạy với model giả và oracle.
2. **Chạy `eval_train` trên split khoá với model thật** và đọc `stage_report.json` (`failed_at`) để biết câu hỏng ở bước nào.
3. **Mở rộng catalog theo tần suất lỗi trên train** (ADR 0004 §2): 25,8% câu cùng dạng nhưng thiếu measure, dimension hoặc toán tử.
4. **Fit calibrator** (ticket 13) sau khi có output thật; thêm đồng thuận k lần nếu còn giây/câu.

## 6. Rủi ro và giới hạn

- Mọi con số trong paper là tiếng Anh và trên bảng sạch; phải đo lại trên split train của team.
- Chưa có điểm end-to-end với model thật (ticket 17 chưa xong).
- 340/340 chỉ phủ các câu mẫu đơn giản (doanh thu, tỉ lệ huỷ, số đơn); câu ghép, công nợ, tồn kho chưa được kiểm tương tự.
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
- Bảng đổi theo split, không có người viết model cho từng business: phải tự sinh, và model sai (khóa, grain, measure) làm hỏng mọi câu. Cube còn đòi `primary_key` mà SQLite của train không khai khóa. *(Đính chính: ý này **không** phải lý do loại Cube. Thể lệ (Rule 4) chỉ cấm người can thiệp lúc chạy, hard-code đáp án và logic theo `id`/`business_id`; logic dùng chung viết sẵn vẫn hợp lệ, giống ví dụ `src/metrics.py::compute_revenue` trong Docker guideline. Gold có schema cố định cho mọi business, nên model Cube của một business mới cũng sinh tự động được từ binding lúc chạy, đúng như team dựng cube trên gold. Phần viết sẵn chỉ là catalog `metrics.yaml` dùng chung, không có gì riêng cho từng business; xem mục 8.)*
- Chỉ truy vấn được member đã khai báo; câu hỏi cần giá trị gốc, danh sách, công thức động phải có đường SQL tự do, nên vẫn cần DuckDB trực tiếp.
- Cube Core + Cube Store trong một container offline chưa ai kiểm; còn 2 ngày đến 16/11. Phần AI không chạy offline.
- Sai là −1, nên một lớp trung gian có thể "trả lời tự tin nhưng sai" (dbt: 0% ở câu nhiều join) là rủi ro lớn hơn lợi ích.

**Kết luận: bỏ Cube làm thành phần; chỉ mượn 4 ý, không thêm thành phần mới.**

1. *Measure có filter* (`CASE WHEN` trong hàm tổng hợp): viết rule card thành **đoạn SQL mẫu có tên** (doanh thu, công nợ… mỗi cái một bộ lọc) và đưa vào prompt, thay vì chỉ mô tả bằng lời. Rẻ, không cần engine.
2. *Kiểm fan-out*: sau khi sinh ứng viên SQL có join, so số dòng/tổng tiền trước và sau join; lệch thì ứng viên bị loại khỏi phiếu. Thay cho cơ chế `primary_key` của Cube.
3. *Mô tả + từ đồng nghĩa trên cột* (`ai_context`): đã có trong catalog v2; giữ.
4. *Certified queries và evals*: tương ứng few-shot lấy từ câu train chạy đúng và chấm theo kết quả thực thi trên holdout train (đã nằm trong kế hoạch ngày 2).

**Lý do còn đứng được để không dùng sản phẩm Cube** (sau đính chính trên): Qwen local thay được phần AI của Cube Cloud. Khi đó LLM sinh query JSON kiểu Cube và Cube Core biên dịch, tức là đúng việc metric query + compiler của team đang làm, nên độ chính xác của LLM không đổi. Đổi sang Cube chỉ thêm runtime Node.js vào image và phải làm lại các phần riêng của bài: kiểm luật rulebook lúc chạy (`rule_changed`), công nợ tính đến một ngày, measure gộp nhiều số, phá hoà §9, `unanswerable`/abstain, `enum` ứng viên entity cho constrained decoding.

**Giới hạn thật của catalog viết sẵn:** catalog đóng băng cùng image (16/11), còn private có ngành và luật mới (rulebook public đã dài hơn train 34 dòng). Câu ngoài catalog hiện abstain (0 điểm). Hai hướng tự động để lấy thêm điểm, đều có rủi ro −1 và cần đo kiểu private (để riêng cả một ngành, ticket 22) trước khi bật: (a) model local sinh định nghĩa measure mới từ dòng rulebook lúc chạy, compiler kiểm rồi chạy; (b) SQL tự do trên gold, chỉ trả lời khi calibrator đủ tự tin.

**Chỉnh v2:** xem mục 8. Kết luận "không dùng sản phẩm Cube" giữ nguyên, nhưng team đã tự dựng một semantic layer (gold cố định + `metrics.yaml` + compiler tất định), nên 4 ý mượn ở trên chỉ cần đối chiếu với code có sẵn: (1) đoạn SQL mẫu có tên cho measure có bộ lọc đã tương ứng `metrics.yaml`; (2) fan-out đã kiểm trong `query/compiler.py`: không có (mục 9.5).

## 8. Đối chiếu với pipeline thật của team

Nguồn: nhánh `feature/integrate-datamate-preprocessing` (ADR 0003, ADR 0004, `docs/04_experiments/10_data_pipeline_trace_train.md`, `11_all_sme_pipeline_audit.md`, `docs/02_data_normalization/00_raw_table_profile.md`). Đọc tài liệu, chưa chạy code hay mở dữ liệu raw; các số dưới đây là số trong tài liệu của team.

**Dữ liệu raw bẩn hơn nhiều so với giả định ở bản đầu:**

- 44 business (30 train, 14 public), khoảng 502 bảng thô, khoảng 5,3 triệu dòng; header lệch 1–3 dòng; một kỳ bị tách thành nhiều file/sheet (`_1/_2`, theo tháng, theo năm).
- Dòng tổng (`Cộng`, `Tổng ngày`, `Tổng tháng`) và dòng tiêu đề lặp nằm lẫn trong dữ liệu; một dòng `Cộng` làm doanh thu biz_105 gấp đôi.
- Số và ngày nhiều dạng (`1.500.000`, `1tr440`, `3,035tr`, `(15.000)`); mã `D1` từng bị đọc thành số 1.
- 40 cách viết trạng thái đơn ("Không giao được" thực ra là huỷ); trạng thái được ghi theo ít nhất 5 cách (cột trạng thái, ghi chú, số lượng âm, cột số lượng trả, bảng trả hàng).
- "Tiền hàng" lẫn "tổng tiền đơn"; ngành mới ở public (điện thoại, gara) làm bảng bị xếp `unknown`.
- Hậu quả đo được: engine cũ chỉ đúng 166/278 câu mẫu; gold hiện tại 340/340 câu mẫu train. Biz 105/115/118 từng cho kết quả trông hợp lệ nhưng sai bảng và không bị abstain.

**Vì sao bằng chứng từ DataBench không chuyển sang:** bảng DataBench sạch và mỗi câu chỉ một bảng, nên các hệ thống SemEval chỉ cần làm sạch tên cột. Ở DataMate, phần khó nằm ở việc đọc đúng dữ liệu (dòng tổng, trạng thái, tiền hàng, gộp file), không phải ở việc sinh SQL.

**Thay đổi so với đề xuất ban đầu:**

| Đề xuất ban đầu | Kết luận mới |
|---|---|
| Cắt Phase 1 còn loader tối thiểu | Rút lại; giữ silver/gold/binding/invariant gate |
| SQL nhiều ứng viên, bỏ phiếu theo kết quả thực thi | Không làm đường chính; đồng thuận chỉ là đặc trưng của calibrator trên metric query |
| Bỏ d3-mini, policy = tỷ lệ đồng thuận | Team đã không dùng d3-mini; calibrator có sẵn (ticket 13) |
| Entity link nhẹ, calendar, formatter, trần thinking, một prompt | Đã có trong ADR 0004; paper chỉ xác nhận lại |

**Việc còn lại có giá trị:** ticket 17 (model thật, image trước 16/11); đo `failed_at` trên split khoá; mở rộng catalog theo tần suất lỗi. Fan-out đã kiểm ở mục 9.5: không có. SQL tự do trên **gold** (không phải raw) cho 25,8% câu ngoài catalog chỉ đáng cân nhắc sau ticket 17. Thứ tự kỹ thuật cụ thể: mục 9.

## 9. Chọn kỹ thuật theo điểm yếu thật của pipeline

Nguồn: 5 notebook EDA trong `notebooks/`, code `src/datamate/{linking,query,runtime,semantic}`, `resources/semantic/metrics.yaml`, ticket answer-path 09, 13, 17–22 và gold-cleaning 11 (nhánh team, commit `4ece4cd`). Đọc code và output đã lưu trong notebook; không chạy lại gì. Chưa có lượt chạy model thật nào có kết quả lưu lại (không thấy `answer_path_eval/` trong cả hai worktree).

### 9.1 Notebook EDA cho thấy gì

| Notebook | Phát hiện còn đúng | Phần đã lỗi thời |
|---|---|---|
| 01 explore | 3.000 câu train, 1.000 câu public trên 14 SME. Kiểu đáp án: number 62,8%, percent 19,3%, list 6,4%, date 4,8%, string 2,9%, unanswerable 2,3%, boolean 0,8%, table 0,6%. 44 SME có 177 xlsx, 30 csv, 2 sqlite. **Rulebook public dài 176 dòng, train 142**: thêm ngành sửa xe, mẹ và bé, điện thoại, thêm luật "khách sộp nhất", "giờ cao điểm", topping ghi chung ô | Markdown ghi unanswerable "~12,2%", output thật là 2,33%. Hàm phân loại lý do unanswerable dồn cả 5 ví dụ vào "thực thể không tồn tại" |
| 02 deep dive | biz_110: 429 dòng `Cộng ngày` xen giữa hoá đơn, SUM cả bảng ra 200% doanh thu. biz_112: header thật ở dòng 3. biz_102: không có mã hàng, phải nối bảng quy đổi bằng tên. biz_107: không mã đơn, không tên khách, ngày là số serial Excel, số lượng dạng `1 hộp`. biz_124: 13 bảng kiểu ERP (lô, phiếu thu, lịch sử giá, nhập hàng, tồn kho) | |
| 03 csv/sql | 21 file CSV (~853 nghìn dòng). biz_123 `pos.sqlite` có 17 bảng, không khoá ngoại. **Cùng một cột ngày có hai dạng** (`01/01/2025` và `1 thg 1 2025`); biz_111 có cả serial `45658` lẫn chữ | |
| 04, 05 cleaning | Minh hoạ trước/sau cho biz_110, 112, 107 | Dùng gói cũ `zalochallenge` (lọc dòng tổng theo từ khoá ở silver). Nó bỏ 339.102 dòng trên 30 SME; audit của team (`docs/audit_raw_filtering_false_positives.md` trên nhánh team) tính lại 384.335/386.276 dòng bị bỏ là **dương tính giả** (99,6%). Đây là lý do có ADR 0003 |

Hai bài học cho việc chọn kỹ thuật:

- **Luật theo từ khoá hỏng trên dữ liệu thật**, kể cả khi trông đúng trên vài case study. Team đã chuyển sang kiểm bằng số học (I3, I4) và binding theo khái niệm. Kỹ thuật nào từ paper cũng phải đi qua gold, không đọc raw.
- **Private sẽ có ngành và luật chưa thấy** (rulebook public đã dài thêm 34 dòng so với train). Kỹ thuật nào học thuộc theo shop hay theo luật train thì rủi ro trên private.

### 9.2 Điểm yếu hiện tại, xếp theo ảnh hưởng tới điểm

| # | Điểm yếu | Bằng chứng | Hậu quả |
|---|---|---|---|
| W1 | Chưa chạy model thật, chưa có image | Ticket 17 mở; chỉ có model giả và oracle | Không có image thì 0 điểm |
| W2 | **Gần như không có nhãn metric query** | Ticket 09: tool có sẵn nhưng mới gán 10/3.000 câu (ghi ở ticket 22) | Pool few-shot rỗng; calibrator chưa fit được (ticket 13); không đo được tỉ lệ chọn nhầm measure |
| W3 | Entity linking: dương tính giả và trượt | `linking/entities.py` so khớp mờ bằng `difflib` theo ký tự trên cửa sổ token. Câu "Tổng doanh thu trong ngày hôm nay" ra ứng viên khách `Tô Ngân Thu` (0,76); "cafe" không ra "cà phê" (ticket 18) | Ứng viên sai vào `enum` thì model có thể lọc nhầm (−1); trượt thì abstain |
| W4 | Chọn nhầm measure mà query vẫn hợp lệ | Ticket 13: "bán được bao nhiêu" có thể là `so_luong_ban`, `doanh_thu` hay `so_don`; validator không bắt, tín hiệu regex chỉ bắt sai kiểu | Sai cùng kiểu number, chỉ calibrator chặn được |
| W5 | Gold thiếu bảng | Gold-cleaning 11: thiếu `gold_payment` ở 7 shop (~112 câu công nợ train), `gold_purchase_line` 6 shop, `gold_stock_balance` 10 shop | Cả nhóm câu abstain dù data có |
| W6 | Catalog thiếu dạng câu | 25,8% câu cùng dạng nhưng thiếu measure, dimension, toán tử; câu hai số, measure ghép, phép trên tập (ticket 20) | Abstain |
| W7 | Luật đổi nghĩa mà giữ từ khoá | Ticket 21: `expect` chỉ kiểm cụm từ | Lỗi im lặng trên private, có thể −1 hàng loạt |

### 9.3 Kỹ thuật nên dùng, theo thứ tự

| Hạng | Kỹ thuật | Lấy từ | Sửa | Vì sao hợp dữ liệu này | Effort |
|---|---|---|---|---|---|
| 1 | **Gán nhãn bằng thực thi**: model API đề xuất k metric query cho mỗi câu train, chạy trên gold, chỉ giữ query ra đúng `answers.jsonl` | Ý tự sinh dữ liệu từ train của MAGIC, MaP-SQL; tool `label_train_queries.py` đã có | W2, và gián tiếp W4, W6 | Nhãn được kiểm bằng đáp án thật, không cần người. Câu không khớp tự thành danh sách việc cho catalog/gold (W5, W6), xếp theo tần suất | S: cần key API, chạy ~3.000 câu × k=3 |
| 2 | **Chọn few-shot theo dạng câu**: che tên hàng/khách, số, mốc thời gian trước khi tính độ giống | DAIL-SQL (VLDB 2024; ghi từ trí nhớ, chưa kiểm lại bằng paper-scout) | W4 | Hiện `context.py` dùng TF-IDF trên từ chưa che, nên ví dụ được chọn theo tên hàng trùng thay vì theo cách hỏi. Che đi thì "bán được bao nhiêu [X] tháng [T]" gặp đúng ví dụ cùng measure | S |
| 3 | **Value retrieval hai tầng**: bỏ các cụm đã thuộc catalog (synonym của measure/dimension, cụm thời gian) khỏi câu trước khi so khớp; tầng thô theo token hiếm trong shop (IDF), tầng tinh theo edit distance; luật sinh biến thể viết tắt dùng chung mọi shop | CHESS (trích keyword rồi tra giá trị), bộ tra giá trị của CodeS (BM25 thô, LCS tinh; chỉ lấy phần retrieval, không lấy model) | W3 | "doanh thu" bị che thì không còn "thu" để khớp `Tô Ngân Thu`. Token hiếm làm neo thì "Panadol" vẫn khớp mà từ phổ biến không kéo ứng viên rác. Không cần từ điển theo shop (đúng ADR 0004 §4) | S–M |
| 4 | **Calibrator chọn ngưỡng theo điểm có phạt** trên split theo shop: đặc trưng gồm đồng thuận, điểm link, log-prob trung bình, regex đồng ý/không | TrustSQL (chấm có phạt), ProbGate (log-prob) | W4, W3 | Code có sẵn (ticket 13), chỉ thiếu output model thật trên train để fit. Chia theo shop để gần tình huống private | S, sau hạng 1 và W1 |
| 5 | **k = 3 lượt greedy, bỏ phiếu theo kết quả thực thi** (biến thể là câu thô/câu chuẩn hoá và hoán vị few-shot) | Query and Conquer, ReFoRCE, Samsung @ SemEval | W4 qua đặc trưng đồng thuận | Code có sẵn; mặc định k = 1. Bật khi số giây/câu ở ticket 17 cho phép (ngân sách ~40 s/câu) | S |
| 6 | **Một lượt sửa**: model thấy lý do lỗi của validator/executor rồi sinh lại metric query | ReFoRCE, SQLFixAgent (chỉ phần "thấy lỗi rồi sửa") | Abstain do `model_output`, `execute` | Chỉ đáng làm nếu `stage_report.json` cho thấy hai nhóm này lớn. Constrained decoding đã chặn phần lớn lỗi dạng (JSONSchemaBench), nên có thể nhỏ | S, chờ số liệu |

**Không nên làm**, dù paper báo điểm cao:

- SQL tự do, nhiều bộ sinh (CHASE-SQL, XiYan-SQL, DeepEye-SQL làm đường chính): bỏ qua luật §1–§7 trong `metrics.yaml`, mà notebook 02 cho thấy chỉ một dòng tổng đã làm doanh thu gấp đôi.
- Schema linking cho DB lớn (LinkAlign, RSL-SQL…): gold có schema cố định và nhỏ.
- Fine-tune (CSC-SQL, OmniSQL, Dataground ORPO): không còn thời gian, và nhãn (hạng 1) chưa có.
- LLM đọc bảng lúc chạy (SheetBrain, Chain-of-Table): việc đọc bảng đã do silver/gold làm tất định và có invariant gate.

**Việc không phải paper nhưng lớn hơn mọi kỹ thuật trên:** W1 (ticket 17) và W5. Riêng dựng `gold_payment` cho 7 shop mở lại ~112 câu công nợ train (~3,7%), nhiều hơn mức tăng mà phần lớn paper ở bảng trên báo cáo.

### 9.4 Thứ tự làm trong 2 ngày còn lại

1. Ticket 17 trên máy GPU (W1). Song song, trên máy khác, chạy hạng 1 bằng model API: việc này không cần GPU và không đụng đường nộp bài.
2. Khi có nhãn: xuất pool few-shot chỉ từ split train của seed đang dùng, bật hạng 2, chạy `eval_train` trên split theo shop, đọc `failed_at`.
3. Sửa linking theo hạng 3 nếu `linking` hoặc `wrong_answer` do lọc nhầm đứng đầu.
4. Fit calibrator (hạng 4) trên output của bước 2; bật k = 3 (hạng 5) nếu giây/câu còn dư.
5. W5 (`gold_payment`) và W6 theo danh sách cờ `catalog_missing` / `gold_suspect` của hạng 1, việc nhiều câu nhất trước.

### 9.5 Kiểm fan-out trong compiler

Không có fan-out:

- Mỗi measure chỉ tổng hợp trên một cube (`metrics.yaml`). Dimension ở cube khác được nối bằng semi-join `key IN (SELECT key FROM ...)` (`query/compiler.py:136–141`), còn nhãn nhóm lấy bằng subquery vô hướng `MIN(...)` (`compiler.py:173–178`). Không có `JOIN` nào nhân dòng.
- `cube_sales` dựng từ `gold_order LEFT JOIN gold_order_line`, nên cột cấp đơn lặp theo dòng hàng. Tuy vậy `doanh_thu` cộng `thanh_tien` ở cấp dòng, và đơn không có dòng hàng chỉ ra một dòng với `order_goods_amount` (`semantic/gold_cubes.py:89–96`). Đếm đơn dùng `COUNT(DISTINCT ma_don_hang)`.
- Chưa kiểm: measure mới về sau mà cộng một cột cấp đơn trên `cube_sales` sẽ bị nhân theo số dòng. Nên có test chặn việc này khi mở rộng catalog.

## 10. Chiến lược chốt và lý do thay đổi (để báo cáo team)

> [!IMPORTANT] **Mục này thay thế** mục 5 của tài liệu này, phần kết luận §1 của [01_model_decision.md](01_model_decision.md) và các ghi chú thay đổi ở đầu [03_architecture_v2](03_architecture_v2_calendar_context_formatter.md). Khi có chỗ khác nhau, mục này là bản mới nhất (2026-11-14). Mọi số liệu dưới đây đều có nguồn; số nào là ước lượng hoặc minh hoạ thì có ghi rõ.

### 10.1 Tóm tắt quyết định

| # | Chủ đề | Trước đây | Bây giờ |
|---|---|---|---|
| D1 | Số model lúc suy luận | 2–3 model: LLM chính + decision gate d3-mini (4,54B) + normalizer tuỳ chọn, tổng 12,7–14,5B (01 §6, tổ hợp P2, P6/P7) | **Một LLM duy nhất.** Mọi lượt gọi (sinh query, k lượt bỏ phiếu, lượt sửa) dùng cùng model đó |
| D2 | Quyết định trả lời / abstain | Model decision gate (System One) | Hard abstain tất định + calibrator logistic (`runtime/calibrator.py`, vài hệ số) |
| D3 | Chuẩn hoá câu hỏi | Normalizer seq2seq nhỏ (tuỳ chọn) | Luật + từ điển + so khớp không dấu trong linking (0B). Không có model chuẩn hoá riêng |
| D4 | Model chính | Qwen3.5-9B (01 §1) | **Qwen3-14B** trên base image BTC khuyên dùng; Qwen3-8B làm mốc an toàn. Chọn theo PA và giây/câu đo ở ticket answer-path 17 |
| D5 | Đường trả lời | v2: planner sinh N câu SQL tự do + bỏ phiếu; loader tối thiểu | Giữ ADR 0004: một metric query JSON có ràng buộc → compiler tất định trên gold. Không SQL tự do, không Cube |
| D6 | Xử lý dữ liệu | Đề xuất cắt Phase 1 (bản đầu của 07) | Giữ silver lossless → gold theo khái niệm → invariant gate (ADR 0003) |
| D7 | Mục tiêu tối ưu | Tăng số câu trả lời | **Giảm câu sai trước**, rồi mới tăng phạm vi |
| D8 | Thứ tự việc | Mở rộng catalog, rồi model | Image chạy model thật → nhãn train bằng thực thi → calibrator → phạm vi |

### 10.2 Lý do và dẫn chứng

**D1–D3. Một model thay vì ba.**

- *Thể lệ:* trần 15B tính tổng **mọi** model dùng lúc suy luận, kể cả LLM, embedding, reranker, classifier, nạp cùng lúc hay không ([Official_competition_rules.md](../00_reviews/Official_competition_rules.md), Rule 2). Gọi một model nhiều lần không tính thêm tham số.
- *Decision gate không còn việc để làm.* Kiến trúc cũ cần gate vì LLM sinh SQL tự do và không có cách nào khác biết câu nào đáng tin. Đường ADR 0004 đã có:
  - hard abstain tất định: link mơ hồ, mốc thời gian lạ, query không hợp lệ, `rule_changed`, kết quả rỗng (ADR 0004 §9);
  - calibrator logistic trên các tín hiệu đồng thuận k lượt, điểm link, log-prob và regex khớp kiểu đáp án (ticket answer-path 13). Code đã có và đã test với model giả. Regex đoán kiểu đáp án phủ 91,3% câu train và đúng 93,3% khi có ý kiến (ticket 13, 2026-11-13).
- *Chính 01 đã xếp gate là tuỳ chọn:* "mặc định không dùng… chỉ giữ model 4B nếu thắng PA trên holdout train (E3)" (01 §1 mục 5). Thí nghiệm E3 chưa chạy, và không đủ thời gian chạy trước 16/11. d3-mini còn cần `transformers==5.17.0`, vLLM mới hơn base image, và `batch_size=1` vì batching làm đổi 0,136% quyết định (01 §5.2). Như vậy nó thêm rủi ro determinism (Rule 8: lệch quá 0,03 PA giữa hai lần chạy là bị loại).
- *Normalizer làm hỏng nghĩa:* hai seq2seq nhỏ làm hỏng nghĩa 4–7/12 câu review, trong khi luật + từ điển + entity linking (0B) giữ nghĩa 12/12 (01 §1 mục 6). Pilot có người review cũng ghi nhận lo ngại về giữ nghĩa ([ticket phase1-preprocessing 13](../../.scratch/phase1-preprocessing/issues/13-measure-whether-a-small-normalization-model-beats-rules-alon.md), [human review](../04_experiments/07_human_review_pilot.md)). Linking của team đã so khớp không dấu (`linking/entities.py`: `FOLDED = 0.97`), và LLM chính đọc trực tiếp câu teencode.
- *Embedder/reranker không cần:* catalog đủ nhỏ để đưa nguyên phần khả dụng vào prompt (ADR 0004 §6, "Phương án đã loại": retrieval để lọc measure). Few-shot chọn bằng TF-IDF (`query/context.py`).

**D4. Qwen3-14B làm model chính.**

- Một model nên dùng gần hết trần: Qwen3-14B khoảng 14,77B (suy từ 01 §6: Qwen3-14B + mE5-base = 15,05B). **Phải kiểm số chính xác trong `config` trước khi ghi `models/manifest.toml`.**
- Chạy được trên base image BTC khuyên dùng `vllm/vllm-openai:v0.10.1.1`, và Docker guideline của BTC đo chính model này: khởi tạo ~2 phút (128.155 ms) ([Official_competition_rules.md](../00_reviews/Official_competition_rules.md) §6.7).
- Qwen3.5-9B (lựa chọn cũ) cần vLLM ≥ 0.17 cho Blackwell, nghĩa là phải tự nâng và tự kiểm base image; phải chặn token CJK (22,30% vocab); phần visual 0,456B vẫn tính vào trần (01 §1, §3). Lợi thế SEA-HELM của nó (71,93) đo khả năng tiếng Việt chung. Trong ADR 0004, LLM chỉ chọn measure/filter trong danh sách `enum`, nên lợi thế này không chắc chuyển thành PA. Rủi ro hạ tầng 2 ngày trước hạn lớn hơn lợi ích chưa đo được.
- Lý do 01 loại Qwen3-8B ("context 32.768 chạm trần ở biz_119, 18.693 token tĩnh") không còn đúng: ADR 0004 §6 giới hạn context dưới ~4k token và không đưa bảng thô vào prompt. 8B đã chạy được với harness qua Kaggle (commit `7d47625`), nên là mốc an toàn.
- Ngân sách thời gian: 6 giờ cho ~500 câu, khoảng 43 giây/câu gồm cả nạp model (Rule 7). Output là JSON ngắn và greedy, nên 14B nhiều khả năng vừa, kể cả k = 3. **Chưa đo**, ticket 17 phải đo.

**D5. Giữ metric query, không dùng SQL tự do và không dùng Cube.**

- Dữ liệu raw bẩn tới mức một dòng tổng làm sai doanh thu: biz_110 có 429 dòng `Cộng ngày`, cộng cả bảng ra 200% doanh thu thật (notebook `02_deep_dive_train_data.ipynb`); biz_105 có dòng `Cộng` làm doanh thu gấp đôi (ADR 0003). SQL tự do phải tự nhớ các luật này ở mỗi câu.
- Độ phủ đo trên 3.000 câu train: 70,4% diễn đạt được bằng catalog hiện tại, 25,8% cùng dạng nhưng thiếu measure/dimension/toán tử, chỉ 1,4% cần tính tự do (ADR 0004). SQL tự do chỉ thêm được tối đa ~1,4% câu, đổi lại một đường code khó kiểm.
- Bằng chứng từ paper về SQL tự do + bỏ phiếu (SemEval-2025 T8) đến từ bảng DataBench sạch, một bảng mỗi câu (mục 1, mục 8). Không chuyển sang dữ liệu này.
- Cube: Qwen local thay được phần AI của Cube Cloud, nhưng Cube Core chỉ làm lại việc compiler của team, thêm Node.js vào image, và phải làm lại luật rulebook lúc chạy, công nợ theo ngày, `unanswerable` (mục 7).

**D6. Giữ Phase 1.**

- Engine cũ không có lớp gold đúng 166/278 câu mẫu; gold v5 đúng 340/340 (ADR 0003, mục 8).
- Bộ làm sạch theo từ khoá ở notebook 04/05 bỏ 339.102 dòng, và audit của team tính lại 384.335/386.276 dòng bị bỏ là dương tính giả, tức 99,6% (`docs/audit_raw_filtering_false_positives.md` trên nhánh team). Làm sạch đúng không thể rút gọn thành "chuẩn hoá header rồi nạp DuckDB".

**D7. Ưu tiên không trả lời sai.**

- PA: đúng +1, sai −1, abstain 0; chỉ nên trả lời khi P(đúng) > 0,5 (Evaluation).
- Minh hoạ với số **giả định**: trả lời 60% câu, đúng 90% → PA = 0,54 − 0,06 = 0,48; trả lời 85% câu, đúng 70% → PA = 0,595 − 0,255 = 0,34. Độ chính xác của phần đã trả lời quan trọng hơn số câu trả lời.
- Private có loại business chưa có trong train/public (Data, "Business types"), và rulebook public đã dài hơn train 34 dòng (176 so với 142, notebook `01_explore_and_visualize.ipynb`). Calibrator fit trên train sẽ lạc quan trên private, nên ngưỡng nên chọn theo PA trên split theo shop và có thể cao hơn 0,5.
- Lỗi đã thấy dẫn thẳng tới −1: linking đưa khách `Tô Ngân Thu` (0,76) vào ứng viên của câu "Tổng doanh thu trong ngày hôm nay" vì khớp mờ chữ "thu" (ticket answer-path 18). Ứng viên sai trong `enum` cho phép model lọc nhầm.

**D8. Thứ tự việc.**

1. **Ticket answer-path 17:** không có image thì 0 điểm. Đến 2026-11-13 pipeline mới chạy với model giả và oracle.
2. **Gán nhãn train bằng thực thi (ticket 09):** tool có sẵn nhưng mới gán 10/3.000 câu (ticket 22). Không có nhãn thì pool few-shot rỗng, calibrator không fit được, và không biết catalog thiếu gì. Chạy bằng model API được, vì chỉ dùng lúc dev (ADR 0002); prompt và response phải lưu vào `training_code/` (Docker guideline §8).
3. **Calibrator** fit trên output thật của model trên train.
4. **Phạm vi:** dựng `gold_payment` cho 7 shop (~112 câu công nợ train; gold-cleaning 11), rồi catalog theo danh sách `catalog_missing` của bước 2.

### 10.3 Phương án đã loại và lý do

| Phương án | Ai đề xuất / ở đâu | Lý do loại | Dẫn chứng |
|---|---|---|---|
| Cắt Phase 1 còn loader tối thiểu | Bản đầu của 07 | Dữ liệu raw có dòng tổng, header lệch, 40 cách viết trạng thái; làm sạch hời hợt cho kết quả sai mà trông hợp lệ | 166/278 → 340/340 (ADR 0003); biz_110 200% doanh thu (notebook 02) |
| SQL tự do nhiều ứng viên + bỏ phiếu | Bản đầu của 07, 03 v2 §3.5 | Bằng chứng chỉ có trên bảng sạch; thêm tối đa ~1,4% độ phủ; các ứng viên cùng đọc nhầm bảng thì đồng thuận vẫn sai | ADR 0004 "Phương án đã loại"; mục 1, 8 |
| Decision gate d3-mini (4,54B) | 01 §5.2, tổ hợp P2/P6 | Calibrator 0B làm cùng việc; E3 chưa chạy; thêm dependency và rủi ro determinism | 01 §1 mục 5, §5.2 |
| Normalizer seq2seq | 01 §5.3, phase1-preprocessing 13 | Hỏng nghĩa 4–7/12 câu; luật 0B giữ 12/12 | 01 §1 mục 6 |
| Embedder / reranker | 01 §5.4 | Catalog nhỏ, linking tất định | ADR 0004 §6 |
| Qwen3.5-9B làm model nộp | 01 §1 | Cần base image tự nâng; lợi thế tiếng Việt chưa chứng minh chuyển thành PA trên metric query | 01 §1, §3 |
| Cube (Core hoặc Cloud) | Khảo sát ngày 08–10/11 | Cloud cần mạng; Core trùng việc compiler của team | Mục 7 |
| Sinh measure mới từ rulebook ngay lúc chạy; SQL tự do trên gold cho câu ngoài catalog | Thảo luận 2026-11-14 | Có thể thêm điểm ở private nhưng chưa có cách đo; sai bị −1 | Để sau ticket 22 |
| Fine-tune model | — | Rule 2 cho phép, nhưng chưa có nhãn và không kịp trước 16/11 | Ticket 09 |

### 10.4 Rủi ro và việc chưa kiểm

- Chưa có điểm end-to-end với model thật; mọi kết luận về Qwen3-14B so với 8B chờ ticket 17.
- Số tham số chính xác của Qwen3-14B chưa kiểm trong `config` (con số 14,77B suy ra từ 01 §6).
- Tham số structured output khác nhau giữa các bản vLLM: harness chạy vLLM 0.9.2 trên Kaggle, base image là 0.10.1.1.
- Calibrator fit trên train có thể lạc quan trên ngành mới ở private.
- DAIL-SQL (chọn few-shot theo câu đã che giá trị, mục 9.3 hạng 2) mới ghi từ trí nhớ, chưa kiểm lại paper.

### 10.5 Ticket đã chỉnh theo mục này (2026-11-14)

- Nhánh `tuan/preprocessing`: `.scratch/phase1-preprocessing/issues/13-…` (bỏ normalizer ML lúc suy luận); `.scratch/phase1-implementation/spec.md` (ghi chú phạm vi model).
- Nhánh team `feature/integrate-datamate-preprocessing` (chưa commit, team duyệt): answer-path 09, 13, 17, 18; ticket mới answer-path 49 (few-shot theo dạng câu; số cũ 23), 50 (catalog cho luật mới trong rulebook public; số cũ 24); gold-cleaning 12 (dựng `gold_payment`).

> [!INFO] **Agent Attribution**
> Nghiên cứu bởi **Claude Code (anthropic/claude-opus-5-5)** ngày 2026-11-14 qua HF Papers API, PapersWithCode chat, OpenReview API và web search (ACL Anthology, PVLDB, SIGMOD, AAAI, WWW). Mục 7 (Cube) bổ sung bởi **Claude Code (claude-sonnet-5-5)** cùng ngày, từ tài liệu chính thức Cube và web search; chỉ đọc được abstract của 2604.25149. Chưa chạy thử phương pháp nào. Mục 1, 4–6 và 8 được đính chính cùng ngày (Claude Sonnet 5.5) sau khi đọc tài liệu pipeline của team. Mục 9 và 10 viết bởi **Claude Code (claude-opus-5-5)** cùng ngày, sau khi đọc 5 notebook EDA, code đường trả lời, các ticket mở của team và thể lệ chính thức; không chạy code.
