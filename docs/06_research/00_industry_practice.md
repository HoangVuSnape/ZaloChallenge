---
id: "00_industry_practice"
title: "Industry Practice — Giải pháp NL-analytics thực chiến của các công ty lớn"
category: "research"
status: "draft"
last_updated: "2026-11-06"
author: "Big Pickle"
model: "big-pickle"
role: "Researcher / Reviewer"
source_ref: "Databricks Genie One; Uber QueryGPT; LinkedIn arXiv:2507.14372; Snowflake Cortex Analyst; Google Looker Conversational Analytics; Kensho FLINT arXiv:2610.03524; arXiv:2610.33946; arXiv:2611.03551"
tags:
  - industry-practice
  - semantic-layer
  - verified-queries
  - entity-resolution
  - transferability
---

# Industry Practice — Giải pháp NL-analytics thực chiến của các công ty lớn

## 1. Mục tiêu (Objective)

Phân tích **cách các công ty lớn thực sự làm** natural-language analytics trong production — không phải bản demo, không phải benchmark — và trả lời một câu duy nhất: **pattern nào transfer được sang bài toán DataMate (offline, 15B tham số, 6 giờ, chấm +1/0/−1), pattern nào không, và tại sao.**

Kết luận một dòng: *sáu hệ thống độc lập hội tụ về cùng bốn thành phần — semantic layer có quản trị, phân rã ý định trước khi sinh SQL, subsystem resolution cho literal/entity, và ngân hàng verified query do người viết. Bốn thành phần này đều transfer được. Thứ họ có mà ta không có là **query logs** và **người dùng quay lại hỏi tiếp** — và đó chính là hai thứ sinh ra phần lớn lợi ích trong các bài báo tăng cao nhất.*

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

### 2.1. Ràng buộc của ta, tóm tắt lại để so sánh

| Chiều | DataMate (ta) | Production NL-analytics (họ) |
|---|---|---|
| Người dùng | Không có — chấm tự động | Analyst / PM, hỏi lặp lại hằng ngày |
| Vòng lặp | **Một lượt**, ra JSONL, không hỏi lại được | Nhiều lượt, có clarifying question |
| Người sửa lỗi | Không có | Data analyst verify, thêm verified query |
| Tín hiệu học | README + dev set tự tạo | **Query logs**, feedback, wiki, code |
| Phần cứng | 2× RTX 5090, 15B cộng dồn, 6 giờ | Cluster không giới hạn, frontier API |
| Hàm mục tiêu | $\text{PA} = (C - W)/N$, abstain = 0 | Trust + adoption (không bị −1) |
| Ngân sách cho 1 câu | ~2–20 s (tuỳ $N$) | ~giây đến phút, không ai đếm |

Bảng này là **toàn bộ lý do** một số pattern không dùng được. Mỗi khi một con số của họ trông hấp dẫn, phải chiếu nó qua bảng này trước.

### 2.2. Cảnh báo về chất lượng nguồn

Ba loại nguồn trong tài liệu này **không cùng hạng**:

| Hạng | Nguồn | Dùng được để |
|---|---|---|
| A — primary, có kiến trúc chi tiết | Blog engineering của Databricks / Uber / Snowflake, docs Google Looker, paper có mô tả hệ thống (LinkedIn, FLINT) | Suy ra **pattern** và **cơ chế** |
| B — primary, chỉ có con số | Abstract paper production | Trích **con số kèm caveat** |
| C — secondary | Blog tổng hợp lại (ví dụ con số 78% vs 57% trên BIRD-SQL của Cortex Analyst) | **Không** dùng làm bằng chứng; chỉ ghi nhận để kiểm chứng sau |

Nguyên tắc: **hạng A quyết định kiến trúc, hạng B chỉ minh hoạ độ lớn, hạng C bị loại khỏi phần kết luận.**

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Sự hội tụ — bằng chứng mạnh nhất trong cả tài liệu này

Sáu hệ thống, sáu đội, sáu stack khác nhau, không tham chiếu nhau. Nếu họ độc lập đi đến cùng một bộ thành phần, thì đó không phải "vendor taste" — đó là **cấu trúc bắt buộc của bài toán**.

| Thành phần | Snowflake | Databricks | Uber | LinkedIn | Looker | FLINT (Kensho) |
|---|---|---|---|---|---|---|
| Semantic layer có quản trị | semantic model | UC metric views + ontology | workspace | knowledge graph | **LookML** | template bank |
| Phân rã ý định trước khi sinh | classification + feature extraction | Genie Agents | intent agent | intent routing | Fast / Thinking mode | lookup agent |
| Resolution literal / entity | relevant literals | ontology entity | — | KG entity | `allowed_value` + sample 100 + fuzzy | lookup agent |
| Ngân hàng query đã verify | verified queries | verified logic + benchmark / space | SQL samples | query logs | **golden queries** | **expert-authored bank** |
| Cắt bớt schema | logical schema | metric views | column-prune agent | clustering theo team | `hidden` fields | pruning theo chuỗi FK |
| Từ chối / làm rõ | reject ở classifier | disambiguation | — | — | clarifying question | — |
| Vòng sửa lỗi | error correction agent (SQL compiler) | — | — | auto-correct | — | — |

"Dấu —" nghĩa là **không được mô tả công khai**, không phải "không tồn tại".

Đọc bảng theo cột: **không hệ nào** ở production để LLM đọc raw schema rồi viết SQL trực tiếp. Cả sáu đều chèn ít nhất một lớp biểu diễn trung gian do người viết. Đọc theo hàng: **semantic layer + verified queries + literal resolution + pruning** có mặt ở 5–6/6 hệ.

> [!IMPORTANT] Kết luận kiến trúc
> Đây là bằng chứng độc lập cho quyết định đã chốt ở `docs/01_architecture/00_system_blueprint.md` §3.4 và `docs/03_business_rules/00_rule_compilation_spec.md`: **Rule Card + view là đường chính, không phải prompt engineering trên raw schema.** Tài liệu này không đổi hướng đó — nó nói rằng hướng đó là hướng duy nhất mà industry đã đi.

### 3.2. Pattern 1 — Semantic layer là **answer path**, không phải tài liệu tham khảo

Đây là điểm dễ hiểu sai nhất. "Có semantic layer" không có nghĩa là "đưa mô tả metric vào prompt". Looker nói rõ cơ chế:

> "Instead of querying your database directly, Conversational Analytics determines which fields, filters, sorts, and limits should be used in the query. Looker then composes and executes the query by using the underlying LookML model. […] Since the agent isn't writing the whole SQL query, it doesn't need to 'understand' the data and can operate more accurately and deterministically."
> — [Looker Conversational Analytics overview](https://docs.cloud.google.com/looker/docs/conversational-analytics-overview)

Mô hình sinh ra **một đặc tả** (field, filter, sort, limit), không sinh ra SQL. Semantic layer **biên dịch** đặc tả đó. Ba hệ quả, và cả ba đều là thứ ta cần:

1. **Join logic không nằm trong quyền quyết định của model** → không thể viết sai join. Với ta: chính là `sql_view_template` trong Rule Card.
2. **Aggregate/filter mặc định không thể bị quên** → Looker gọi đây là *default filters*: "always default to the last 6 months if no timeframe is mentioned". Với ta: chính là `default_filters` + guard `default_filter_check` (`docs/02_data_normalization/02_duckdb_schema.md` §3.2).
3. **Field bị ẩn thì model không thể dùng** → `hidden` của LookML. Với ta: "danh sách cột bị loại" trong schema card (`docs/01_architecture/01_routing_strategy.md` §3.3 điểm 5).

Điểm 3 đáng nhấn: **pruning không chỉ là tiết kiệm token, nó là cơ chế accuracy.** Loại một cột khỏi prompt là cách duy nhất để model *không thể* chọn nó. Đây là biện pháp deterministic, không phải xác suất.

Snowflake đi cùng hướng nhưng bằng cách khác — **hai bước logical → physical**:

> "The agents first construct a simpler logical schema over the underlying physical schema and ask the LLM to generate SQL against this logical schema. […] The agents then post-process the generated SQL to make it executable on the underlying physical schema. […] This two-step approach boosts SQL generation accuracy by hiding schema complexity from the LLMs."
> — [Snowflake Cortex Analyst: Behind the Scenes](https://www.snowflake.com/en/blog/engineering/snowflake-cortex-analyst-behind-the-scenes/)

Và họ nói thẳng vì sao cần semantic model, theo cách trùng khớp với thực tế SME Việt Nam:

> "Business users' vocabulary aligns more with business terms, while the database schema vocabulary is closer to the ETL pipelines. […] a raw table may include multiple versions of 'sales' number, while you only want to present one version to your end business users."

"Multiple versions of sales" là **chính xác** tình huống `Doanh thu` có 3 định nghĩa trong `docs/03_business_rules/00_rule_compilation_spec.md` §3.4. Vendor lớn gặp cùng vấn đề, ở quy mô lớn hơn.

**Số liệu, kèm caveat:** Snowflake báo "more than 90%+ SQL accuracy on real-world use cases" và "close to 2x more accurate than single-shot SQL generation using a state of the art LLM, like GPT-4o", trên **internal benchmark riêng**, không công bố $n$, không công bố định nghĩa "accuracy" (SQL chạy được? hay đúng kết quả?). Đây là **hạng B** — dùng để nói "hướng này đáng làm", không dùng để ước lượng điểm của ta.

### 3.3. Pattern 2 — Phân rã ý định **trước** khi sinh

Uber mô tả kiến trúc hiện tại gồm **workspace + intent agent + table agent + column-prune agent**, thay cho phiên bản 1 chỉ là RAG trên 3 bảng + 7 SQL sample ([Uber QueryGPT](https://www.uber.com/us/en/blog/query-gpt/)). Điều đáng chú ý không phải "có agent" mà là **thứ tự**: chọn workspace → chọn bảng → cắt cột → mới sinh SQL. Mỗi bước làm **không gian tìm kiếm nhỏ hơn** cho bước sau.

Snowflake cũng vậy, tường minh hơn: classification agent → feature extraction agent ("is it a time-series question? period-over-period? rank calculation?") → *rồi mới* tới SQL generation, và feature được dùng để chọn **prompt chuyên biệt** thay vì một prompt khổng lồ.

Lý do kỹ thuật: prompt càng dài, instruction càng dễ bị bỏ sót — Snowflake dẫn thẳng arXiv:2307.03172 ("Lost in the Middle"). Với ta, đây là lập luận định lượng cho việc **route theo `data_card`** thay vì một prompt vạn năng (`docs/01_architecture/01_routing_strategy.md` §3.1).

**Có nên thêm một router model?** Bằng chứng ủng hộ: COGNI dùng LoRA trên Qwen2.5-**1.5B** đạt **93.8%** modality-routing accuracy với chi phí **~7× rẻ hơn** frontier (arXiv:2606.28370). Nhưng xem phép tính ngân sách ở §3.11 — 1.5B không miễn phí.

### 3.4. Pattern 3 — Literal/entity resolution là **subsystem**, không phải chi tiết prompt

Đây là pattern **bị đánh giá thấp nhất** và **quan trọng nhất** cho dữ liệu Việt Nam. Snowflake nói không úp mở:

> "There's often a vocabulary gap between business users and the data values stored in a database. […] In fact, **incorrect literal generation is a common failure mode for text-to-SQL products.**"

Cơ chế của họ: semantic search trên tập literal để tìm giá trị thật khớp với từ ngữ người dùng ("USA" → "United States of America"). Looker làm ba tầng: `allowed_value` khai báo, **sample data tới 100 giá trị**, và **fuzzy search** — và thừa nhận giới hạn:

> "If a user asks for 'NY,' is that the **City** field or a **State** field? The agent may need to sample the data to see which field contains 'NY' or ask a clarifying question."

FLINT (Kensho, production tài chính) đẩy lên mức nghiêm trọng hơn — và đây là paper **gần bài toán của ta nhất**:

> "In production financial databases, where concepts are stored as **opaque integer keys rather than human-readable strings**, these methods fall **below 50%**, as even simple queries require multiple joins and filter predicates reference opaque IDs."
> — [arXiv:2610.03524](https://arxiv.org/abs/2610.03524), EMNLP Industry Track 2026

Giải pháp của FLINT đúng ba thành phần: (1) **lookup agent** resolve concept → ràng buộc trên reference table; (2) retrieval các **query template do chuyên gia viết**; (3) schema linking **cắt schema theo chuỗi FK**, không dựa vào tên cột giống nhau.

Ánh xạ sang ta, và đây là chỗ phải hành động:

| Cơ chế của họ | Tương đương trong dữ liệu SME Việt Nam | Đã có? |
|---|---|---|
| Opaque integer keys | `SP0021`, `KH_0042`, mã đơn, số điện thoại | Một phần: `identifier_like` (`src/cell_structure.py`) |
| Lookup agent | resolve "Sting dâu" → mã SP, "Cty ABC" → mã KH | **Chưa** — mới có `expand_abbreviations`, chưa có resolver dựa trên dữ liệu |
| Sample data + fuzzy | sample giá trị distinct của cột + fuzzy trên `normalize_key` | **Chưa** |
| Alias component / entity graph | gộp "Cty ABC" ≈ "Công ty TNHH ABC" | Chỉ trên giấy (`docs/01_architecture/03_knowledge_graph_layer.md` §3.7) |

Điểm cần nhấn: với dữ liệu SME, **literal resolution chính là 50% của bài toán**, không phải 5%. Câu hỏi "Còn ai nợ tiền chưa trả?" cần map "ai" → cột khách hàng, và "nợ" → cột `Công nợ` có chữ lẫn số. Nếu map sai literal, SQL đúng vẫn ra −1.

### 3.5. Pattern 4 — Ngân hàng verified query do **người** viết

Cả sáu hệ đều có, dưới sáu cái tên: *verified queries* (Snowflake), *verified logic + benchmark per space* (Databricks), *SQL samples* (Uber), *golden queries* (Looker), *expert-authored bank* (FLINT), *query logs + wiki* (LinkedIn).

Snowflake mô tả đúng lý do tồn tại:

> "These are queries that have been verified as correct by human analysts. When answering a new question, Cortex Analyst retrieves semantically similar verified queries […] Verified queries bring human analysts into the loop."

Cơ chế là **retrieval few-shot theo độ tương đồng**, không phải tra cứu đáp án. Đây là ranh giới pháp lý và kỹ thuật quan trọng nhất của cả tài liệu này:

| Cách dùng | Hợp lệ với Điều 4? | Vì sao |
|---|---|---|
| Verified query làm **prototype** cho câu mới cùng dạng | **Hợp lệ** | Model vẫn phải sinh SQL trên dữ liệu thật; prototype chỉ định hình cấu trúc |
| Verified query làm **bảng tra id → đáp án** | **Vi phạm** | Hard-code đáp án; re-run trên private test sẽ lệch > 0.03 và bị loại |

Với ta, nguồn prototype hợp lệ **duy nhất** là dev set tự tạo + README. Số lượng thực tế: 3–5 few-shot **theo từng doanh nghiệp**, không cross-domain — đúng bằng chứng EntSQL (evidence cô đọng 21.4% vs nhồi cả doc 15.9%, `docs/03_business_rules/00_rule_compilation_spec.md` §2).

> [!WARNING] Đừng bắt chước "verified queries" bằng cách chép đáp án
> Đây là pattern hiệu quả nhất *và* là pattern dễ biến thành gian lận nhất. Quy tắc: **verified query phải là một câu SQL tổng quát hoá được** (có tham số ngày/đơn vị), không phải một cặp `(câu hỏi, giá trị)`. Nếu không viết được dạng tổng quát, nó không được vào bank.

### 3.6. Pattern 5 — Từ chối là **feature**, không phải thất bại

Snowflake đặt hẳn một classification agent trước mọi thứ khác, và nói rõ triết lý:

> "User questions can sometimes be vague and difficult to answer reliably. For example, 'What was the best product last year?' can be ambiguous if the semantic model contains multiple metrics that can be used to compute the 'best' product. To avoid hallucinations and ensure a more trustworthy experience for business users, we believe that it's **crucial to reject such questions upfront, rather than responding with potentially misleading answers.**"

Looker chọn cách mềm hơn: hỏi lại ("ask a clarifying question"). Databricks có disambiguation. Cả ba đều coi *không trả lời* là hành vi đúng.

**Nhưng ta không được bắt chước nguyên xi**, và đây là chỗ phải cẩn thận nhất:

| | Họ | Ta |
|---|---|---|
| Câu mơ hồ | Hỏi lại, hoặc từ chối kèm gợi ý câu tương tự | **Không có lượt thứ hai** |
| Chi phí từ chối | Mất một lượt tương tác | **0 điểm** — nhưng an toàn |
| Chi phí trả lời sai | Mất trust | **−1** |
| Tối ưu | Precision của trải nghiệm | **Kỳ vọng có dấu** |

Hệ quả: "hỏi lại" của họ **không map** thành "abstain" của ta một cách máy móc. Một câu mà họ sẽ hỏi lại chính là câu mà **$c$ thấp và $u$ cũng thấp** — theo `docs/01_architecture/02_abstain_framework.md` §3.1, đó là vùng `abstain`, **không phải** vùng `unanswerable`. Phát `unanswerable` cho câu mơ hồ nhưng trả lời được là **−1**, không phải 0.

Cụ thể hoá: câu "sản phẩm nào bán tốt nhất năm ngoái" khi có 3 metric → $u \approx 0$ (dữ liệu có, chỉ là mơ hồ về định nghĩa) → **phải chọn một định nghĩa theo `precedence` trong Rule Card**, không được bet `unanswerable`. Đây là khác biệt thực chiến lớn nhất giữa production NL-analytics và cuộc thi này.

### 3.7. Pattern 6 — Vòng phản hồi từ **compiler**, không từ model

Snowflake dùng chính SQL compiler của họ làm oracle sửa lỗi:

> "The error correction agent takes the generated SQL and checks for both syntactic and semantic errors by utilizing core Snowflake services, such as the SQL compiler. […] This error correction module also addresses hallucinations, where the model might invent nonexistent entities or SQL functions."

Đây là dạng **deterministic feedback** — không phải "model tự chấm mình". Ta đã có đúng thứ này ở dạng thô: `sqlglot` parse + DuckDB error message → bước 3 của escalation ladder (`docs/01_architecture/01_routing_strategy.md` §3.4). Việc cần làm chỉ là **đảm bảo thông điệp lỗi thật sự được đưa ngược vào prompt**, chứ không nuốt lỗi rồi abstain.

GROUND (arXiv:2608.26157) là dạng mạnh nhất của pattern này: validate → retry → abstain, **0 hallucination đo được** trên 6 nhóm lỗi. Đó là kiến trúc ta đã chọn; industry practice xác nhận nó là chuẩn, không phải mẹo.

Giới hạn chi phí: tối đa **2 vòng** repair. Snowflake không đếm vì họ có cluster; ta có 6 giờ.

### 3.8. Pattern 7 — Đa ứng viên rồi **tổng hợp**, không phải "một model giỏi nhất"

Snowflake chạy **nhiều SQL generation agent, mỗi agent một LLM khác nhau**, rồi một synthesizer chọn/tổng hợp:

> "In our experience, different LLMs excel at answering different types of questions. For instance, some handle time-related concepts better, while others are more effective at multi-level aggregations. Hence, using multiple LLMs makes the overall query-generation process more robust and accurate."

Uber cũng nhiều tầng agent. Đây là pattern **không transfer được nguyên dạng**, vì hai lý do cứng:

1. **Ngân sách tham số cộng dồn ≤ 15B.** Ensemble nhiều LLM 7B+ là bất khả thi.
2. **Ngân sách thời gian.** 6 tầng LLM/câu × ~1 s = 6 s/câu chỉ cho orchestration, trước khi tính generation.

**Nhưng nguyên lý thì transfer được, và đã có bằng chứng thay thế rẻ hơn:** ở cùng ngân sách token, **beam search vượt sample-and-vote** trên text-to-SQL có grammar constraint, Qwen2.5 0.5B–7B 4-bit (arXiv:2608.25761). Beam cho **$k$ ứng viên trong một lần decode**, và cho "agreement" miễn phí — chính là feature quan trọng nhất của calibrator (`docs/01_architecture/02_abstain_framework.md` §3.3, `agree` có hệ số 0.8845, lớn nhất trong mô hình).

Nói cách khác: **ensemble của họ ≈ beam + agreement của ta.** Cùng mục đích (đa dạng ứng viên để ước lượng độ tin cậy), khác cơ chế (nhiều model vs nhiều hypothesis), và cơ chế của ta rẻ hơn ~$k$ lần.

### 3.9. Pattern 8 — Context artifact chưng cất từ lịch sử sử dụng

Đây là pattern **mạnh nhất về số** và **không transfer được** — phải nói rõ để không ai trích dẫn nó như bằng chứng.

| Hệ | Cơ chế | Số báo cáo | Phụ thuộc vào |
|---|---|---|---|
| Databricks Genie Ontology | ontology + authority scoring kiểu PageRank trên tài sản dữ liệu | 84.5% first-attempt correct trên **28 câu** nội bộ, so với 52.4% của coding agent mạnh nhất | **>1M Genie Spaces** — tức là lịch sử sử dụng khổng lồ |
| LinkedIn | knowledge graph index metadata + **query logs** + wiki + code; clustering để chọn bảng | **53% "correct or close"**, 300+ user/tuần | query logs nội bộ nhiều năm |
| Amazon (arXiv:2610.33946) | học cấu trúc DB **từ query logs**, entity-driven GraphRAG | execution validity **95.7% vs 60.8%**; **70% vs 10%** expert preference | query logs |

Cả ba đều lấy **hành vi người dùng thật** làm nguyên liệu. Ta **không có** query logs, không có wiki nội bộ, không có code base của doanh nghiệp. Ta có: file dữ liệu, README, và bộ câu hỏi chưa thấy.

Vì vậy:

- **95.7% không được trích như bằng chứng transferable.** Con số đó đo giá trị của query logs, không đo giá trị của knowledge graph.
- Cái **thay thế được**: schema graph (T0) + rule-card DAG (T1) + entity graph deterministic (T2) — tổng ~45 phút ≈ 12% ngân sách (`docs/01_architecture/03_knowledge_graph_layer.md` §3.9). Đây là phần *cấu trúc* của graph, không phải phần *hành vi*.
- Databricks "ontology authority" (PageRank trên tài sản) **không có nguồn thay thế** ở chế độ offline một lượt. Bỏ.

### 3.10. Bằng chứng phản biện — benchmark ≠ production

Phần này quan trọng ngang phần ủng hộ, vì nó chặn việc over-fit vào con số của vendor.

**(a) Chỉ 25% cấu hình agent pass hết tiêu chí nghiệm thu.** Nghiên cứu trên một engagement enterprise text-to-SQL thật: qua **15 model**, model mạnh nhất phát hiện >80% yêu cầu ẩn, model open-weight chỉ 40–50%; ở pha delivery, **chỉ 25% số lần chạy trên 8 cấu hình coding-agent pass toàn bộ acceptance criteria**. Kết luận của tác giả, nguyên văn:

> "benchmark accuracy does not guarantee production readiness."
> — [arXiv:2611.03551](https://arxiv.org/abs/2611.03551)

Với ta, đây là lời nhắc rằng **PA trên dev set không dự đoán PA trên private test** nếu phân bố SME khác. Đó chính là lý do `docs/04_experiments/00_dev_set_taxonomy.md` §3.7 yêu cầu ba proxy kiểm tra phân bố, và lý do không bê ngưỡng từ dev sang test.

**(b) 53% "correct or close" không phải 53% correct.** LinkedIn — một công ty có data lake, có đội data, có 300+ user/tuần — báo cáo **53% câu trả lời đúng hoặc gần đúng** trên benchmark nội bộ, theo expert review. "Gần đúng" không tồn tại trong thang điểm của ta: sai type là −1, sai một chữ số là −1.

**(c) Opaque keys làm sập cả hệ SOTA.** FLINT: trên schema tài chính production, phương pháp tổng quát **dưới 50%**, dù trên Spider/BIRD chúng rất cao. Đây là lời cảnh báo trực tiếp cho dữ liệu SME Việt Nam, nơi mã sản phẩm/khách hàng là chìa khoá chính.

**(d) Con số 84.5% có khoảng tin cậy rất rộng.** 28 câu ⇒ **1 câu = 3.57 điểm %**. Khoảng tin cậy Wilson 95% cho 84.5% với $n=28$ là **≈ [67.1%, 93.6%]** *(tính toán của tôi từ con số công bố)*. Khoảng cách 84.5 − 52.4 = 32.1 điểm % ≈ **9 câu**. Đó là effect thật, nhưng mức tuyệt đối không đủ chính xác để nói "Genie đạt 84.5% độ chính xác" như một thuộc tính của sản phẩm.

### 3.11. Bảng quyết định: pattern → tầng → chi phí → làm hay không

| # | Pattern | Tầng | Chi phí | Quyết định | Ghi chú |
|---|---|---|---|---|---|
| P1 | Semantic layer là answer path | 3 (rule) + 5 | đã có | **Đã chốt** | `00_rule_compilation_spec.md` |
| P2 | Model sinh **spec**, compiler sinh SQL | 5 | +0 token, +1 module | **LÀM — ưu tiên 1** | Xem §3.12; biến grammar-constrained decoding thành JSON schema |
| P3 | Routing theo feature câu hỏi | 4–5 | ~0 (deterministic) | **LÀM** | Rule-based trước; model chỉ khi đo được lợi |
| P4 | Literal/entity resolver | 2 + 4 | ~2 s/SME | **LÀM — ưu tiên 2** | Pattern quan trọng nhất cho data SME VN |
| P5 | Verified query bank | 3 + 5 | vài KB/SME | **LÀM có kiểm soát** | Chỉ dạng tổng quát hoá; xem §3.5 |
| P6 | Từ chối trước | 9 | 0 | **Đã có** | Nhưng map sang `abstain`, không phải `unanswerable` |
| P7 | Repair bằng compiler feedback | 6 | 1–2 lượt | **Đã có** | Cần đảm bảo error message vào prompt |
| P8 | Nhiều ứng viên + tổng hợp | 5 + 8 | beam $k$ | **LÀM bằng beam** | Ensemble đa model: **KHÔNG** |
| P9 | Context artifact từ lịch sử | — | — | **KHÔNG** | Không có query logs; 95.7% không transfer |
| P10 | Column pruning / hidden fields | 3 + 5 | ~0 | **LÀM** | Đã có "cột bị loại"; nâng thành cơ chế accuracy |

**Kiểm tra ngân sách tham số cho P3 (router model).** Hiện tại 13.4B (`docs/01_architecture/00_system_blueprint.md` §3.2). Thêm router 1.5B kiểu COGNI:

$$\underbrace{8.2}_{\text{gen}} + \underbrace{4.0}_{\text{verifier}} + \underbrace{0.57}_{\text{embed}} + \underbrace{0.57}_{\text{rerank}} + \underbrace{1.5}_{\text{router}} = 14.84\text{B} \le 15\text{B}$$

Vừa đủ, nhưng chỉ còn **0.16B** dự phòng. Ba lựa chọn, phải chọn một:

1. **Không thêm router** — dùng classifier deterministic (regex + từ điển + `data_card`). Chi phí 0. **Khuyến nghị**, vì routing ở đây là bài toán 3–5 lớp trên tín hiệu cấu trúc, không cần model.
2. Dùng chính **verifier 4B** làm router (prompt khác, cùng weight) — 0 tham số thêm, nhưng +1 lượt gọi/câu.
3. Bỏ **reranker** (0.57B) để lấy chỗ cho router 1.5B → 14.27B. Đánh đổi tệ: reranker phục vụ mọi câu, router chỉ phục vụ quyết định định tuyến.

**Kiểm tra ngân sách thời gian.** Kiến trúc Snowflake có **6 tầng agent/câu** (classification → feature extraction → context enrichment → nhiều SQL generation agent → error correction → synthesizer). Ở $N = 2.000$ (10.8 s/câu), 6 tầng là không khả thi nếu mỗi tầng đều gọi model. Cách chuyển đổi: **giữ nguyên sự phân rã, nhưng chỉ 2 tầng được dùng model** (generate + verify); classification, feature extraction, literal lookup, pruning đều deterministic. Đó là phiên bản 6 giờ của kiến trúc 6 agent.

### 3.12. P2 chi tiết — vì sao "sinh spec rồi biên dịch" là thay đổi lớn nhất

Đây là pattern duy nhất trong tài liệu này đề xuất **thay đổi cấu trúc** ở tầng 5, không chỉ xác nhận.

Hiện tại tầng 5 sinh SQL trực tiếp, có grammar constraint (GRID, +13 điểm ở 0.5B). Nếu thay bằng: model sinh **JSON spec** theo schema cố định, rồi một compiler deterministic sinh SQL — bốn lợi ích, cả bốn đều đo được:

| Lợi ích | Cơ chế | Đo bằng |
|---|---|---|
| Grammar constraint mạnh hơn | JSON schema chặt hơn SQL grammar rất nhiều; không thể sinh cú pháp sai | Tỉ lệ parse được (kỳ vọng → 100%) |
| Guard chạy **trước** khi sinh SQL | Kiểm tra metric tồn tại, cột bị loại, filter mặc định **trên spec** — rẻ hơn nhiều so với parse SQL | Số lỗi bắt được ở bước rẻ hơn |
| Join/fan-out không thể sai | Join nằm trong view/compiler, không trong output của model | `fanout_check` = 0 |
| Output ngắn hơn → nhanh hơn | Spec ~40–80 token vs SQL ~120–250 token | wall-clock/câu |

Chi phí: một module compiler + một JSON schema. Không tham số, không model, vài trăm dòng.

Rủi ro: spec **không đủ biểu đạt** cho câu phức tạp (multi-hop, window function). Cách xử lý: spec có trường `fallback: raw_sql` — nhưng đếm tỉ lệ dùng fallback; nếu >20% thì spec chưa đủ tốt và phải mở rộng, không được để fallback thành đường chính.

```mermaid
flowchart LR
    Q["query_frame + schema card"] --> S["Model sinh SPEC<br/>(JSON, grammar-constrained)"]
    S --> V{"Spec valid?<br/>metric ∈ rule card<br/>cột ∉ excluded<br/>filter mặc định đủ"}
    V -->|không| R["Repair 1–2 vòng<br/>(error message → prompt)"]
    R --> S
    V -->|có| C["Compiler deterministic"]
    C --> X["SQL"]
    X --> G["Execute & Guard"]
    S -.->|"fallback &lt; 20%"| X2["Raw SQL + GRID"]
    X2 --> G
```

Đối chiếu bằng chứng: đây đúng là cơ chế Looker ("determines which fields, filters, sorts, and limits… Looker then composes and executes") và một nửa cơ chế Snowflake ("logical schema construction → post-processing to physical"). Khác biệt: họ có semantic layer làm compiler; ta có Rule Card + DuckDB view. **Cùng hình dạng, khác vật liệu.**

## 4. Code mẫu (Implementation)

Chưa implement — tài liệu này là phân tích. Hai artifact dưới đây là **đặc tả**, không phải code đã chạy, và **không** nằm trong `src/`.

### 4.1. Spec schema cho P2 (tầng 5)

```json
{
  "metric": "doanh_thu",
  "grain": "thang",
  "time_window": {"kind": "relative_calendar", "value": "thang_truoc"},
  "filters": [{"dim": "khu_vuc", "op": "=", "value_ref": "mien_bac"}],
  "having": [{"agg": "sum", "op": ">", "value": 0}],
  "order_by": [{"key": "doanh_thu", "dir": "desc"}],
  "limit": 5,
  "answer_type": "table",
  "fallback": null
}
```

Ràng buộc: `metric` phải có trong `rule_cards/*.yaml` đã promote; `value_ref` phải resolve được qua literal resolver (§4.2); `answer_type` phải khớp type mà câu hỏi yêu cầu.

### 4.2. Literal resolver — hợp đồng tối thiểu

```python
def resolve_literal(mention, columns, style="vn"):
    """Trả về list[(column, value, score)] — KHÔNG trả về đáp án."""
    # 1. exact trên normalize_key(mention)      -> score 1.0
    # 2. alias component (T2)                   -> score 0.9
    # 3. fuzzy token-set trên distinct values    -> score = similarity
    # 4. sample distinct có cap (N <= 5000)      -> nếu vượt cap: chỉ prefix index
    ...
```

Bất biến (theo `docs/01_architecture/03_knowledge_graph_layer.md` §3.4): hàm này **chỉ trả về giá trị dùng trong `WHERE`**, không bao giờ trả về giá trị dùng làm đáp án.

### 4.3. Verified query entry — chỉ dạng tổng quát hoá

```json
{
  "id": "vq_doanh_thu_theo_thang",
  "business_id": "biz_118",
  "question_prototype": "doanh thu tháng {month} là bao nhiêu",
  "sql_template": "SELECT SUM(doanh_thu) FROM v_doanh_thu WHERE ngay >= :start AND ngay < :end",
  "params": ["start", "end"],
  "required_metric": "doanh_thu",
  "source": "dev_set_handwritten",
  "verified_by": "human",
  "generalizes": true
}
```

`generalizes: false` ⇒ **không được vào bank**. Đây là guard chống vi phạm Điều 4.

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Trích 95.7% / 84.5% / 90% như bằng chứng cho thiết kế của ta | Lập luận sai, ưu tiên sai nguồn lực | Mọi con số vendor phải kèm $n$, định nghĩa metric, và nhãn "internal benchmark" |
| Bắt chước "verified queries" bằng bảng tra đáp án | Vi phạm Điều 4, bị loại khi re-run | `generalizes: true` bắt buộc; review thủ công |
| Bắt chước kiến trúc 6-agent | Vượt 6 giờ, không kịp chạy hết test | Chỉ 2 tầng dùng model; còn lại deterministic |
| Map "hỏi lại" của vendor thành `unanswerable` | −1 oan trên câu mơ hồ nhưng trả lời được | Câu mơ hồ ⇒ `abstain`, chỉ `unanswerable` khi $u > 0.5$ |
| Thêm router 1.5B "vì paper bảo tốt" | 14.84B, chỉ còn 0.16B dự phòng cho mọi thay đổi sau | Router deterministic trước; đo rồi mới thêm |
| Spec (P2) không đủ biểu đạt | Fallback thành đường chính, mất hết lợi ích | Đếm tỉ lệ fallback; >20% thì mở rộng spec |
| Copy column pruning kiểu "ẩn field" nhưng quên cột phái sinh | Model dùng cột `__totals` hoặc cột trùng | Danh sách loại trừ sinh từ `data_card`, không viết tay |
| Tin rằng semantic layer tự động cho +2× | Kỳ vọng sai, thất vọng khi đo | Con số 2× là **của họ**, trên **suite của họ**, với **semantic model do người viết** |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] Mọi con số trong tài liệu này có link primary source, và mọi con số vendor có nhãn "internal benchmark".
- [ ] Mỗi pattern ở §3.11 có một dòng ngân sách (tham số + thời gian) hoặc lý do loại rõ ràng.
- [ ] P2 (spec → compiler) có spec schema chốt và một prototype compiler chạy được trên 20 câu dev, đo tỉ lệ fallback.
- [ ] P4 (literal resolver) resolve đúng ≥ 90% trên 30 câu dev có nhắc entity/mã sản phẩm.
- [ ] P5: 100% entry trong verified query bank có `generalizes: true` và `sql_template` có tham số; 0 entry chứa giá trị đáp án.
- [ ] Không có entry nào trong `src/` phụ thuộc vào `business_id`/`question_id` (Điều 4).
- [ ] Có báo cáo đo riêng: số tầng LLM/câu thực tế, và wall-clock/câu so với ngân sách ở §3.11.
- [ ] Bảng §3.1 được cập nhật nếu tìm thấy nguồn mới; "dấu —" phải được giữ nghĩa "không mô tả công khai", không đổi thành "không có".

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-06, dựa trên blog engineering của Databricks / Uber / Snowflake, tài liệu Google Looker, và các paper production (arXiv:2507.14372, 2610.03524, 2610.33946, 2611.03551). Các con số vendor là **internal benchmark tự công bố**, không phải đo độc lập.
