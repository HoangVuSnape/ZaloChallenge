---
id: "03_knowledge_graph_layer"
title: "Knowledge Graph Layer — Semantic Layer, không phải Answer Path"
category: "architecture"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Researcher / Reviewer"
source_ref: "Đối chiếu góc nhìn 'Lightweight Schema Graph + Relational Engine' (Antigravity)"
tags:
  - knowledge-graph
  - semantic-layer
  - entity-resolution
  - unanswerable
---

# Knowledge Graph Layer — Semantic Layer, không phải Answer Path

## 1. Mục tiêu (Objective)

Trả lời câu hỏi "có nên xây dựng data theo hướng knowledge graph không", và chốt **ranh giới**: graph được phép làm gì trong kiến trúc 9 tầng, bị cấm làm gì. Kết luận một dòng: **graph quyết định "tìm ở đâu" và "có tồn tại không"; graph không bao giờ quyết định "giá trị bằng bao nhiêu".**

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

- Offline, `/data` read-only, 15B tham số cộng dồn, 6 giờ wall-clock.
- **Không có query logs.** Đây là điểm quyết định: paper KG mạnh nhất cho enterprise text-to-SQL khai thác query logs — tài nguyên ta không có (§3.2).
- Chấm PA có dấu ⇒ giá trị lớn nhất của graph không phải accuracy mà là tín hiệu `unanswerable` (§3.6).
- SME quy mô nhỏ (5–30 bảng): graph DB là overkill về mọi mặt trừ marketing.

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Bốn nghĩa của "KG" — phải tách trước khi quyết

| Ký hiệu | Nội dung | Nguồn | Chi phí | Rủi ro |
|---|---|---|---|---|
| **A** | **Schema graph** — node = table/column, edge = FK / cùng workbook / cùng header path | `duckdb` catalog + `data_card` | O(schema), < 1 s/SME, **0 token** | Không có "bịa cạnh" vì là *quan sát* |
| **B** | **Instance entity graph** — node = entity thực, edge = khoá ngoại thực | `GROUP BY` trên cột `identifier_like` | O(distinct key), có cap | Nổ node nếu không cap |
| **C** | **Business-rule / metric DAG** — node = metric/grain/đơn vị, edge = precedence + `valid_from/valid_to` | `README.md` → Rule Card | vài KB/SME | Rule sai → sai hàng loạt |
| **D** | **LLM-extracted GraphRAG triples** — LLM đọc text → `(s, r, o)` → embed | LLM extraction | O(chunk × call) | Extraction sai lan sang mọi câu dùng node đó |

**A, B, C là kỹ thuật đúng và rẻ. D là cái gây tranh cãi.** Mọi kết luận dưới đây nói về việc phân biệt chúng.

### 3.2. Bằng chứng ủng hộ — và chi tiết làm nó yếu đi rất nhiều

**Kết quả mạnh nhất.** Schema-Free Text-to-SQL (arXiv:2610.33946) parse query logs để dựng KG (bảng nào hay query cùng nhau, join thế nào, cột nào ứng concept nào), rồi dùng **entity-driven GraphRAG** để grounding vào thuật ngữ domain. Báo cáo: execution validity **95.7% vs 60.8%** của similarity-based retrieval, và **70% vs 10%** expert preference trong triển khai công nghiệp.

**Nhưng:** graph của họ xây từ **historical query logs**. Trong cuộc thi này ta **không có query logs** — chỉ có README + file dữ liệu + bộ câu hỏi chưa thấy. Nguồn tri thức ngầm mà paper khai thác ("người dùng thực tế hỏi gì, join gì") **biến mất**. Vì vậy **không được trích 95.7% như bằng chứng transferable**.

**Những gì thực sự transferable:**

- Schema linking bằng graph là đủ tốt: AutoLink đạt **97.4% recall** trên BIRD-Dev (DOI `10.1609/aaai.v40i40.40672`), không cần LLM extraction.
- Query-aware traversal giảm **81.9%** số path (MOSAIC, arXiv:2609.11065) → traversal không cần duyệt toàn bộ.
- **Graph-of-artifacts thắng graph-of-triples**: Beyond the Harness (arXiv:2608.22830) dựng query-DAG của context artifact, đo AST similarity ~12–25% vs ~3–12% của harness tuning. Nhưng trên BEAVER chỉ **9.00% vs 6.33%, p = 0.12** — **không** có ý nghĩa thống kê. Đây là ví dụ của "hướng đúng, effect nhỏ".

### 3.3. Bằng chứng phản đối — phần quan trọng hơn

**(a) Biểu diễn graph làm mất thông tin bảng, và mất rất đắt.** FiCo (arXiv:2610.03958, Bảng 1 tr.2): top-5 text representation **15%** vs full-table execution **78%**. Chênh **63 điểm**. Đây định nghĩa invariant: nếu graph là *representation của dữ liệu*, bạn trả giá đúng khoảng cách đó; nếu graph chỉ là *index để tìm bảng*, bạn trả giá 0.

**(b) Graph dẫn xuất không bao giờ đầy đủ.**

- ENTLORE (arXiv:2608.10679): ngay cả với **gold documents**, còn **30.4%** câu hỏi latent không trả lời được — trần của mọi hệ "extract rồi trả lời từ bản trích".
- SALT-KG (arXiv:2601.07638): metadata KG chỉ cho **modest gains**.
- GraphRAGProv (arXiv:2610.37237): lỗi extraction và query xảy ra **ngay cả khi câu trả lời cuối đúng** → không thể dùng "answer đúng" làm proxy pipeline sạch.
- Signal or Noise (arXiv:2609.35304): trong multimodal GraphRAG, **redundancy chiếm ưu thế** hơn synergy — phần lớn "graph giúp được" là lặp lại thông tin đã có.

**(c) Cypher / graph DB sai ngân sách.** KG2Cypher (arXiv:2606.27742) đạt **0.806 → 0.950 F1** bằng LoRA SFT, 95.2% EM trong thiết lập 11 class. Nhưng đó là **supervised fine-tuning** trên tập nhỏ class cố định; ta không có data đó, 13.4B tham số đã chia hết, và thêm graph DB = thêm process, cold-start, failure mode trong Docker offline.

**(d) Materialized graph tạo bài toán consistency** (RDB2RDF, arXiv:2603.04184): với `as_of_date` và bảng có version, graph materialized có thể lệch bảng gốc đúng ở câu hỏi về mốc thời gian.

> [!DANGER] Kết luận rút ra
> Kết luận "không dùng graph DB" là **đúng**, nhưng lý do phải là **ngân sách + failure mode + hallucination**, không phải "chậm/ngốn RAM". Với dữ liệu SME, graph DB không tràn bộ nhớ. Biện luận bằng tốc độ sẽ dẫn tới kết luận sai ở chỗ khác ("cần máy khoẻ hơn").

### 3.4. Invariant thiết kế

> **Mọi giá trị trong output JSONL phải đến từ một `SELECT` trên bảng canonical trong DuckDB. Graph chỉ được trả về *tên bảng/cột/join path/boolean tồn tại*, không bao giờ trả về *giá trị*.**

Ba lý do, xếp theo mức nghiêm trọng:

1. **Mất cell-level fidelity** (FiCo 15% vs 78%). Graph node không mang định dạng số VN, header đa tầng, đơn vị triệu/tỷ, ô ghi chú chéo.
2. **Error compounding.** Extraction sai → traversal sai → SQL sai. Không bước nào tự phát hiện vì không có oracle. Guard hiện tại chỉ bắt lỗi *hình dạng*.
3. **Không kiểm chứng được.** Answer từ graph không truy vết được về một ô trong file gốc → không debug được, mà trong 6 giờ offline bạn sẽ cần debug.

### 3.5. Join-path planning

Đây là chỗ graph tiết kiệm token rõ nhất. Với câu hỏi cần 2–3 bảng, LLM 8B phải *đoán* join path từ danh sách cột — chính là `WRONG_SCOPE` (14.4%) và một phần `WRONG_FILTER` (54.6%) trong EntSQL (tr.7).

BFS trên schema graph trả 2–3 path ứng viên trong ~0 token, ~0 ms. Model chỉ cần **chọn** trong 2–3 path thay vì **sinh** từ đầu. Đây là "structured decoding" ở mức kế hoạch, tương thích với kết luận beam > sample+vote (arXiv:2608.25761).

**Điều kiện:** path phải **verify bằng dữ liệu**, không chỉ bằng declared FK. Trong Excel/CSV thường không có FK khai báo; một edge chỉ nên tồn tại nếu $\lvert A.key \cap B.key\rvert / \lvert A.key\rvert$ vượt ngưỡng. Nếu không, `fanout_check` sẽ nổ.

### 3.6. Chỗ KG thắng thật: structural absence cho `unanswerable`

Nhắc lại: `unanswerable` là canh bạc ±1, `abstain` là hoà chắc chắn. Cần $u > 0.5$ mới được bet. Với base rate 8% ⇒ prior odds $\approx 0.087$ ⇒ cần **LR > ~11.5**. Tín hiệu mềm (embedding thấp, model do dự, retrieval rỗng) chỉ có LR 2–4.

**Structural absence có LR cao vì closed-world và exhaustive:**

| Loại absence | Vì sao LR cao |
|---|---|
| Cột/metric không tồn tại ở **bất kỳ** bảng nào | Đã liệt kê toàn bộ schema; không có chỗ giấu |
| Entity không có trong **bất kỳ** bảng entity nào | Closed-world trên tập key |
| Grain không tồn tại ("theo từng nhân viên" nhưng chỉ có cấp phòng ban) | Grain là thuộc tính schema, kiểm tra được |
| Kỳ so sánh ngoài `as_of_date` / ngoài range dữ liệu | Range là quan sát deterministic |

**LLM-extracted graph mất hết tính chất này:** "không tìm thấy trong graph" không phân biệt được "không tồn tại" với "extraction bỏ sót". LR gần 1, tệ hơn là tạo *false absence* → bắn `unanswerable` vào câu trả lời được → −1 oan.

*(Lưu ý: absence là **evidence**, không phải quyết định. Nếu $u$ chỉ 0.5–0.6 và $c$ thấp, `abstain` vẫn đúng hơn.)*

### 3.7. Temporal edges và alias resolution

**`as_of_date` + lịch âm dương** ⇒ mỗi rule và metric có **hiệu lực theo thời gian**. Cạnh `valid_from` / `valid_to` là nơi tự nhiên để biểu diễn "quy định này áp dụng từ 2024-Q3", và tránh đúng lỗi RDB2RDF cảnh báo.

**Alias tiếng Việt:** "Cty ABC" / "Công ty TNHH ABC" / "ABC" — ba chuỗi, một entity. Graph giải tự nhiên bằng connected component của alias, và **deterministic**: chuẩn hoá dấu + token-set similarity + so khớp trên cột `identifier_like`.

Bỏ dấu mất **9.51–15.47** macro-F1 (arXiv:2610.31422) ⇒ **giữ dấu trong prompt, bỏ dấu chỉ cho match key**. Graph là nơi lý tưởng để tách "khoá so khớp" khỏi "nhãn hiển thị".

### 3.8. Routing feature

Bậc của schema graph, độ sâu path, star vs snowflake — đó là feature cho quyết định `SQL` vs `Pandas` ở `01_routing_strategy.md`. Chính xác hơn census heuristic, không thêm chi phí.

### 3.9. Khuyến nghị theo tầng

| Tầng | Nội dung | Nguồn | Chi phí | Quyết định |
|---|---|---|---|---|
| **T0** | Schema graph: table/column/header-path; edge = FK khai báo **hoặc** shared-key verified | `duckdb` catalog + `data_card` | O(schema), < 1 s/SME, 0 token | **Làm** |
| **T1** | Rule-card / metric DAG có `valid_from`/`valid_to` | README → Rule Card | vài KB/SME | **Làm** (đã có một phần) |
| **T2** | Entity graph deterministic: node = key value, edge = overlap verified, alias component | `GROUP BY` trên `identifier_like` | ~2 s/SME | **Làm có điều kiện** — chỉ khi ≥2 bảng share key |
| **T3** | LLM-extracted GraphRAG triples | LLM extraction | > 2 giờ *(ước lượng)* | **Không** |

**Cost math với ~500 SME:** T0 ≈ 10 giây; T1 ≈ 25 phút (thay thế một phần reasoning → gần net-zero); T2 ≈ 17 phút. Tổng **~45 phút ≈ 12% ngân sách 6 giờ**. T3 ăn **> 2 giờ** cộng variance lớn — không bảo vệ được.

**Điều kiện tiên quyết (không thoả thì bỏ T2):**

1. Edge chỉ tạo khi overlap verified trên dữ liệu thực, không dựa vào tên cột giống nhau.
2. Cap số node; quá cap thì **hạ xuống summary node** (theo prefix/level), không cắt bừa.
3. Mọi traversal phải qua `src/validators.py` trước khi sinh SQL — đặc biệt fan-out.
4. Graph **read-only** đối với answer path.

### 3.10. Ba thứ không làm

1. **Không convert bảng thành triples rồi trả lời từ triples.** FiCo 15% vs 78%; ENTLORE 30.4% unanswered với gold docs là trần.
2. **Không Cypher / graph DB.** KG2Cypher cần SFT ta không có; graph DB thêm failure mode offline. `networkx` in-memory hoặc DuckDB recursive CTE là đủ.
3. **Không để graph tự sinh rule nghiệp vụ.** Rule Card phải qua review — một rule sai biến một lỗi thành $k$ lỗi, thứ tệ nhất dưới PA có dấu.

### 3.11. Đối chiếu với góc nhìn "Lightweight Schema Graph + Relational Engine"

Một góc nhìn khác (Antigravity) đề xuất **đúng kiến trúc đích**: schema graph + entity graph ở tầng metadata, DuckDB ở tầng tính toán, không graph DB, không Cypher. Hội tụ kiến trúc là đúng. Ghi lại bốn chỗ kết luận đúng nhưng lý do sai, và ba chỗ thiếu, vì lý do sai vẫn dẫn tới quyết định sai ở chỗ khác.

**Đúng kết luận, sai lý do**

| Phát biểu | Vấn đề |
|---|---|
| "Graph DB chậm và ngốn RAM khi GROUP BY" | Đúng hướng, sai độ lớn. Dữ liệu SME không tràn bộ nhớ. Lý do thật: failure mode + dependency + hallucination |
| "DuckDB SUM 500k dòng mất 1–2 ms" | Số hợp lý nhưng sai trọng số: DB chiếm ~0.1% ngân sách; bottleneck là **decode của LLM** |
| "Model ≤ 15B viết Cypher rất tệ" | Lỗi thật là *relationship hallucination*, không phải cú pháp — và cũng xảy ra với SQL. KG2Cypher chứng minh model nhỏ + SFT đạt 0.950 F1. Lập luận đúng phải là **ngân sách**, không phải **năng lực** |
| "README là tập edge rules" | Rule là **predicate có tham số** (ngưỡng, khoảng ngày, precedence), không phải **fact là edge**. Ép predicate thành edge làm mất precedence và tham số |

**Thiếu hẳn**

1. Không có nhánh `unanswerable` / `abstain` — sơ đồ là happy-path, trong khi nhánh này có EV cao hơn toàn bộ phần còn lại.
2. Không có cost math — khẳng định "graph DB vượt 6 tiếng" mà không có số.
3. Không có validation gate — không fan-out, không `empty_scalar`, không unit conflict.

**Sai thật**

- *"Khoảng 80% câu hỏi là tính toán số liệu"* — không nguồn, và sai theo hướng nguy hiểm: dồn hết vào scalar aggregate, bỏ đói `list`/`table`/`boolean`/`string`/`date`. Một câu `table` sai cũng là −1. Xem `docs/04_experiments/00_dev_set_taxonomy.md` §2.
- *Entity resolution như từ điển cho trước* — ví dụ `{"sting dâu": "SP0021"}` ngụ ý từ điển **soạn tay**, không làm được cho SME chưa thấy. Phải **dẫn xuất tại inference time**.

**Lấy được:** cách phát biểu alias graph `(sp0042) -[:HAS_ALIAS]-> ("Sting dâu") -[:BELONGS_TO]-> (Nước ngọt)` rõ hơn, và đúng ở chỗ **alias là cạnh, category là cạnh — hai loại quan hệ khác nhau, không nên gộp**.

## 4. Code mẫu (Implementation)

Chưa implement (tài liệu này là phân tích). Khi implement T0, phác thảo API:

```python
build_schema_graph(catalog)      -> nx.DiGraph   # node: (table, column); edge: fk|shared_key
build_entity_graph(con, cols)    -> nx.Graph     # node: key value; edge: verified overlap
alias_components(entity_graph)   -> dict[str, str]  # alias -> canonical key
absent_columns(frame, graph)     -> list[str]    # tín hiệu cho nhánh unanswerable
candidate_join_paths(graph, src, dst, k=3) -> list[list[str]]
```

Ràng buộc: hàm nào trả về **giá trị dữ liệu** đều bị cấm theo §3.4.

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Edge dựa trên tên cột giống nhau | Fan-out, `SUM` thổi phồng | Chỉ tạo edge khi overlap verified |
| Entity graph nổ node trên bảng lớn | Hết RAM, quá 6 giờ | Cap + summary node theo prefix |
| Alias component gộp nhầm hai entity khác nhau | Trả lời đúng số nhưng sai đối tượng | Ngưỡng similarity cao + kiểm tra trên cột mã |
| Dùng graph làm answer path | Rơi về 15% (FiCo) | Invariant §3.4, review code |
| Chỉ dùng absence mà bỏ payload | Bắn `unanswerable` bừa | Absence là evidence; quyết định vẫn qua `Policy.decide` |
| Materialized graph lệch bảng gốc theo thời gian | Sai ở câu hỏi `as_of_date` | Graph rebuild mỗi SME, không cache cross-date |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] T0: schema graph của một SME 20 bảng build < 1 s và edge count khớp `PRAGMA foreign_keys`.
- [ ] Mỗi edge `shared_key` có `overlap_ratio` được log; edge dưới ngưỡng bị loại.
- [ ] T2: chạy trên SME không có shared key → **không** build entity graph (skip, không fail).
- [ ] `absent_columns` phát hiện đúng 5 ca test: cột không tồn tại, entity không tồn tại, grain không tồn tại, kỳ ngoài range, câu trả lời được (phải **không** báo absent).
- [ ] `candidate_join_paths` trả ≤ 3 path, không trả path qua bảng `__totals`.
- [ ] Không có hàm nào trong module trả về giá trị scalar từ dữ liệu (review §3.4).
- [ ] Đo wall-clock T0+T1+T2 trên 20 SME, ngoại suy ≤ 45 phút cho 500 SME.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03, để phản biện và mở rộng góc nhìn "Lightweight Schema Graph + Relational Engine" của **Antigravity (Gemini 3.8 Flash)**.
