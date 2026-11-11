---
id: "00_cube_semantic_layer_research"
title: "Cube semantic layer và DataMate"
category: "research"
status: "analysis"
last_updated: "2026-11-10"
author: "Codex"
model: "GPT-6"
role: "Researcher"
source_ref: "Đánh giá Cube.dev cho DataMate theo yêu cầu người dùng"
tags: [research, semantic-layer, cube, datamate]
---

# Cube semantic layer và DataMate

## 1. Mục tiêu và kết luận sơ bộ

Đối chiếu Cube.dev với bài toán trả lời câu hỏi trên file doanh nghiệp chưa biết trước và với [map Phase 1](../../.scratch/phase1-preprocessing/map.md). Đây là khảo sát tài liệu, **không phải benchmark hoặc quyết định đưa Cube vào image**.

**Đề xuất:** giữ hướng Phase 1 hiện tại, nghiên cứu thêm một semantic layer linh hoạt ở ranh giới business rules/querying, và so sánh Cube Core với một semantic layer nhẹ và baseline truy vấn nguồn. Không đủ dữ liệu để kết luận công cụ hoặc kiến trúc nào cho điểm PA tốt nhất.

## 2. Cube là gì?

Cube Core là phần semantic layer open-source, có thể tự host. Trong Cube, một *cube* mô tả bảng hoặc truy vấn cùng các dimension, measure và quan hệ; *view* đưa ra các phần được chọn của mô hình. Cube biên dịch truy vấn theo mô hình ra SQL cho nguồn dữ liệu. Nó là phần mềm tạo/thi hành semantic model, không đồng nghĩa với việc phải tính sẵn mọi tổ hợp của một OLAP cube. [Cube Core repository](https://github.com/cube-js/cube), [Cube data modeling](https://cube.dev/product/data-modeling), [Cube modeling reference](https://docs.cube.dev/reference/data-modeling/cube).

Ví dụ khái niệm trong DataMate, nếu nguồn thực sự hỗ trợ:

- **Dimension**: tên sản phẩm, mã sản phẩm, ngày giao dịch.
- **Measure**: số lượng đã bán, hoặc doanh thu được định nghĩa theo rulebook của split đang chạy.
- **Relationship**: liên hệ giữa dòng hàng và đơn hàng, *chỉ khi có đủ bằng chứng về khóa và hạt dữ liệu*.

Các định nghĩa này cần được tạo từ dữ liệu, README và rulebook đang dùng. Cube không tự xác nhận rằng một cột tên `thành tiền` là doanh thu hợp lệ hay một khóa join là duy nhất. Đây là suy luận về yêu cầu tích hợp, không phải kết quả thử nghiệm. Nhà tổ chức nêu quy tắc mặc định về doanh thu, loại đơn hủy/trả và rulebook khác theo split: [Data](../00_reviews/Data.md), [rulebook của train](../../data/raw/train/rulebook.md).

Một semantic layer có thể được xây bằng metadata và SQL views riêng mà không dùng Cube Core; Cube Core là một lựa chọn triển khai cụ thể, không phải tên của toàn bộ ý tưởng. [Giới thiệu semantic layer của Cube](https://cube.dev/articles/what-is-a-semantic-layer).

Ví dụ về lý do không đặt một bộ lọc “đơn hợp lệ” duy nhất cho mọi measure: rulebook train loại cả đơn có hàng trả khi tính **doanh thu**, nhưng đơn trả hàng vẫn có thể được tính vào **công nợ**. Tương tự, giá bán theo ngày có quy tắc riêng với đơn hủy/trả. Đây là các ví dụ của split train; phải đọc rulebook thực tế khi chạy và tôn trọng yêu cầu cụ thể của câu hỏi. [Rulebook train, mục 1, 4 và 5](../../data/raw/train/rulebook.md).

## 3. Tính năng có liên quan và giới hạn xác minh

| Chủ đề | Bằng chứng từ nguồn chính thức | Hệ quả dự kiến với DataMate |
|---|---|---|
| Model | Cubes định nghĩa measures, dimensions, joins và nguồn `sql`/`sql_table`; YAML/JavaScript được minh họa trong tài liệu. [Cube reference](https://docs.cube.dev/reference/data-modeling/cube) | Biểu diễn định nghĩa dùng lại được, nhưng cần một cơ chế tự động tạo/kiểm tra model cho business chưa thấy trước. |
| API | SQL API dùng giao thức tương thích Postgres; Cube cũng mô tả REST và GraphQL. [SQL API](https://docs.cube.dev/reference/core-data-apis/sql-api/index), [Cube Core repository](https://github.com/cube-js/cube) | Một interface cho agent hoặc công cụ khác; phạm vi truy vấn hỗ trợ và overhead với workload này cần đo. |
| Join | Quan hệ được khai báo trong data model để Cube dựng truy vấn kết hợp. [Joins](https://docs.cube.dev/docs/data-modeling/joins) | Có thể ghi rõ đường join, song join sai cardinality/fan-out vẫn cho kết quả sai; cần kiểm chứng bằng dữ liệu. |
| DuckDB | Tài liệu Cube cho biết có thể cấu hình đường dẫn database DuckDB cục bộ qua `CUBEJS_DB_DUCKDB_DATABASE_PATH`. [DuckDB data source](https://docs.cube.dev/admin/connect-to-data/data-sources/duckdb) | Có tiềm năng tận dụng DuckDB; chưa chứng minh image của dự án, driver và mọi query cụ thể chạy được offline. |
| Cache | Cube có cache kết quả và pre-aggregations; pre-aggregation là kết quả tổng hợp được vật hóa và dùng khi query phù hợp. [Pre-aggregations](https://docs.cube.dev/docs/pre-aggregations/index), [matching](https://docs.cube.dev/docs/pre-aggregations/matching-pre-aggregations) | Có thể giúp khi câu hỏi lặp lại, nhưng xây/lưu/khởi động cũng tốn tài nguyên; không mặc định nhanh hơn query trực tiếp với cỡ dữ liệu challenge. |
| Tự host & licence | Repository nêu Cube Backend Apache-2.0 và Cube Client MIT; Cube Core chạy local hoặc self-host. [Repository và licence](https://github.com/cube-js/cube) | Cần rà soát licence của **toàn bộ** image, driver và dependencies dự định phân phối. Cube Cloud và tính năng thương mại không tự trở thành tính năng offline của Core. |

### Lưu ý offline và đóng gói

Tự host và có driver DuckDB local **không chứng minh** một image Cube đã chạy đúng dưới `--network none`. Tài liệu Cube Core mô tả Cube Store được bật mặc định trong development và là process riêng trong production; quy trình Docker nhiều container trong tài liệu không tự tương đương với image một container của cuộc thi. [Chạy Cube Core trong production](https://docs.cube.dev/cube-core/running-in-production), [Docker guideline của BTC](../00_reviews/Docker_guideline.md).

Mã driver DuckDB tại commit [`778f84ebe875915f4d7212c68bdfbb2933ad7136`](https://github.com/cube-js/cube/blob/778f84ebe875915f4d7212c68bdfbb2933ad7136/packages/cubejs-duckdb-driver/src/DuckDBDriver.ts) có đường gọi `INSTALL` và `LOAD` cho các extension được cấu hình; hành vi thực tế phụ thuộc version/cấu hình và các extension hiện có. Cần khóa phiên bản, chuẩn bị mọi dependency/extension cần thiết trước inference và kiểm thử cold start/query thực tế với network bị ngắt. Khảo sát này **chưa chạy Cube** và chưa kết luận cấu hình offline nào hoạt động.

Cube Core là phần mềm hạ tầng, không tự là một model ngôn ngữ; mọi model thực sự được dùng để sinh hay truy vấn semantic model vẫn tính vào tổng 15B. Toàn bộ khởi động, chuẩn bị data/model và trả lời nằm trong sáu giờ. [Quy định cuộc thi](../00_reviews/Rule_submission.md), [Docker guideline](../00_reviews/Docker_guideline.md).

Hai chi tiết cần kiểm thử riêng:

- Tài liệu Cube yêu cầu primary-key dimensions cho các cube tham gia join nhằm tránh nhân bản dữ liệu. Trong khi đó, báo cáo Phase 1 ghi nhận cả hai SQLite được khảo sát không khai báo primary/foreign key; điều này không chứng minh chúng không có khóa logic, nhưng không được tự coi một cột hoặc vị trí dòng là khóa nghiệp vụ đúng. [Cube joins](https://docs.cube.dev/docs/data-modeling/joins), [raw-table profile](../02_data_normalization/00_raw_table_profile.md).
- Tài liệu DuckDB driver ghi chiến lược batching mặc định để build pre-aggregations không hoạt động với database ở read-only mode. Nếu thử pre-aggregation, phải kiểm chứng version và cấu hình với dữ liệu/cache ghi được trong `/tmp`; không ghi vào `/data`. Điều này không khẳng định mọi truy vấn Cube đều cần ghi vào nguồn. [Cube DuckDB data source](https://docs.cube.dev/admin/connect-to-data/data-sources/duckdb), [Docker guideline](../00_reviews/Docker_guideline.md).

## 4. Đối chiếu các ticket và phase

| Công việc hiện tại | Quan hệ với semantic layer | Cần lưu ý |
|---|---|---|
| [Business-data preparation contract](../../.scratch/phase1-preprocessing/issues/15-what-is-the-business-data-preparation-contract.md) và [header/sheet](../../.scratch/phase1-preprocessing/issues/06-how-are-header-rows-banners-footers-and-multi-sheet-workbook.md) | Cung cấp nguồn, candidate tables, provenance, coverage và bất định cho một model ngữ nghĩa. | Bổ trợ trực tiếp; Cube không thay thế đọc XLSX lộn xộn, xác minh header hoặc bảo toàn nguồn. |
| [Số/ngày](../../.scratch/phase1-preprocessing/issues/07-how-are-vietnamese-numbers-and-dates-parsed.md), [column-role hints](../../.scratch/phase1-preprocessing/issues/08-what-is-the-column-role-vocabulary-and-its-assignment-rules.md), [lookup/conversion tables](../../.scratch/phase1-preprocessing/issues/16-how-are-lookup-and-unit-conversion-tables-represented.md) | Là thông tin đầu vào để đề xuất dimensions, measures và joins. | Hint chưa được xác nhận không nên mặc định thành một measure/join đáng tin. |
| [Từ điển](../../.scratch/phase1-preprocessing/issues/09-what-goes-into-the-teencode-dictionary-and-how-are-ambiguous.md), [Telex](../../.scratch/phase1-preprocessing/issues/10-how-are-telex-typing-artifacts-detected-and-repaired.md), [entity linking](../../.scratch/phase1-preprocessing/issues/11-how-does-entity-linking-map-question-phrases-to-exact-data-v.md) | Giúp nối question với terms, entity và giá trị trong data/semantic model. | Cube không tự bảo đảm sửa tiếng Việt hay entity linking của challenge. |
| [Consumer interface](../../.scratch/phase1-preprocessing/issues/17-what-is-the-concrete-phase-1-consumer-interface.md), [cache](../../.scratch/phase1-preprocessing/issues/18-how-are-phase-1-data-and-caches-stored-and-invalidated.md), [resource budgets](../../.scratch/phase1-preprocessing/issues/19-how-are-phase-1-resource-budgets-selected-and-verified.md) | Có thể cung cấp metadata và vận hành cho một semantic layer. | Cần interface cho nguồn, model ứng viên, chứng cứ, uncertainty, coverage; cache phải phân biệt input, rulebook và cấu hình. |
| Phase 2/3 trong map | Map **dự kiến** để business rules ở Phase 2 và text-to-SQL/question-time reasoning ở Phase 3. Semantic layer có thể nằm tại ranh giới này. | Không coi Phase 2/3 là spec hay implementation đã hoàn thành. Chưa có bằng chứng rằng các ticket hiện tại đã quyết định measures, grain, join graph và precedence đầy đủ. |

Hướng hiện tại không đối lập với Cube: nó đang xây nền để có thể dùng Cube hoặc một semantic layer khác. Tuy nhiên semantic model không thể chỉ là danh sách column roles; còn cần grain, relationships/cardinality, measures, filters, nguồn và trạng thái kiểm chứng, phạm vi áp dụng, precedence của question/README/rulebook, và cách xử lý thiếu bằng chứng. Đây là đề xuất bổ sung để đánh giá, không phải quyết định đã chốt.

## 5. Rủi ro và trường hợp biên

1. **Tự động tạo model sai:** description và kiểu cột không chứng minh `line_amount` đã trừ chiết khấu, một mã là khóa duy nhất, hoặc join 1-n không nhân bản doanh thu. Cần kiểm tra cardinality và truy vết; kiểm tra cấu trúc không chứng minh ngữ nghĩa.
2. **Rulebook và thời gian:** Không cố định rulebook train hoặc ngày hiện tại; đọc rulebook runtime, tính theo `as_of_date`, và cho phép câu hỏi chỉ định cách tính khác nếu rulebook cho phép. [Data](../00_reviews/Data.md).
3. **Không thể chỉ có measure định sẵn:** Câu hỏi có thể cần giá trị gốc, mã sản phẩm, danh sách theo thứ tự, công thức động hoặc dữ liệu lookup. Cần một đường truy vấn nguồn có kiểm tra và xử lý bất định; không hứa schema cố định bao phủ tất cả.
4. **Aggregation và độ chính xác:** pre-aggregation chỉ an toàn khi grain, dimensions, filters và aggregate tương thích; distinct count, weighted average và dữ liệu trả/hủy cần xử lý có kiểm chứng. [Cube: non-additive measures](https://docs.cube.dev/recipes/pre-aggregations/non-additivity).
5. **Cache và phân tách business:** giá trị tính hoặc model cũ không được dùng sai business, file, rulebook, as-of date hoặc cấu hình. Điều này không cho phép hard-code logic theo `business_id`.
6. **Các khả năng cloud:** giao diện cloud/AI của nhà cung cấp không phải bằng chứng rằng một image Core có các tính năng đó, hoặc có thể gọi bất kỳ dịch vụ nào trong lúc chấm offline.

## 6. Thí nghiệm đề xuất — chưa chạy

Đánh giá trên business train được giữ riêng theo business và dữ liệu tự tạo; không train/tune bằng public/private test. Cùng đầu vào nguồn, cùng rulebook runtime, cùng model suy luận nếu có, và cùng tiêu chí thời gian cho ba nhánh:

1. **A — Baseline nguồn:** agent đọc catalog rồi truy vấn dữ liệu trực tiếp, không có semantic layer riêng.
2. **B — Semantic layer nhẹ:** sinh metadata/SQL views có provenance và uncertainty, agent chọn hoặc truy vấn nguồn khi cần.
3. **C — Cube Core:** tạo semantic model động từ cùng bằng chứng của B, chạy Cube Core + DuckDB local đã đóng gói, và giữ đường quay lại nguồn khi model không bao phủ câu hỏi.

Đo PA theo [Evaluation](../00_reviews/Evaluation.md), accuracy/abstain/sai theo loại câu hỏi, false-confidence, độ bao phủ model và chi phí tạo/kiểm tra model; đo tổng thời gian cold start, load, preparation, câu hỏi, tổng RAM, image size và độ lặp lại. Kiểm tra riêng: split rulebook khác, as-of date, join 1-n, trả/hủy, code có số 0 ở đầu, khoảng thời gian chồng lấn, sheet thiếu cột và câu hỏi cần dữ liệu ngoài measures. Đo thời gian query thuần không đủ; mọi chi phí đều nằm trong sáu giờ. Kết quả là điều kiện cần cho quyết định, không cam kết nhánh nào thắng.

### Checklist nếu thực hiện proof of concept

- [ ] Có semantic model cho từng business bằng quy trình tổng quát, không can thiệp người trong inference, không hard-code ID.
- [ ] Bảo toàn provenance, uncertainty, coverage; phân biệt missing source với chưa đọc.
- [ ] Quy tắc, phép tính và khoảng thời gian lấy từ ngữ cảnh runtime; kiểm thử join và grain.
- [ ] Đóng gói version, driver và extensions; kiểm thử image dưới `--network none` với `/data` chỉ đọc.
- [ ] Đo ba nhánh trong cùng điều kiện và ghi nhận hạn chế; không tune trên đáp án public/private test.

## 7. Kỹ thuật sinh semantic model tự động (bổ sung 2026-11-10)

Trả lời câu hỏi: để AI đọc context rồi sinh ra file kiểu Cube thì cần những kỹ thuật gì. Phần 7.1 là dữ kiện từ tài liệu Cube. Phần 7.2 và 7.3 là suy luận cho DataMate, chưa thử nghiệm.

### 7.1 Cube tạo và dùng file model như thế nào

| Cơ chế | Dữ kiện | Nguồn |
|---|---|---|
| Định dạng file | YAML: `cubes` (bảng gốc `sql_table` hoặc `sql`, `measures` có `type`/`sql`/`filters`, `dimensions`), measure tính từ measure khác, `views` chọn member qua `join_path` + `includes`. Measure có `filters` được biên dịch thành `CASE WHEN` bên trong hàm tổng hợp. | [Data modeling overview](https://docs.cube.dev/docs/data-modeling/overview) |
| Sinh từ bảng có sẵn | Playground của Cube Core (development mode) liệt kê bảng của nguồn dữ liệu và có nút **Generate Data Model** sinh YAML cho bảng được chọn. Đây là thao tác trên giao diện, không phải lệnh chạy không người. | [Create a project](https://docs.cube.dev/cube-core/getting-started/create-a-project) |
| Sinh bằng chương trình | YAML hỗ trợ Jinja. Hàm Python đăng ký qua `TemplateContext` trong `model/globals.py` trả về danh sách cube, template lặp qua để sinh model lúc biên dịch. Model đã biên dịch đọc lại được qua `/v1/meta`. | [YAML, Jinja, Python](https://docs.cube.dev/docs/data-modeling/dynamic/jinja) |
| Context cho AI | `description` trên cube, view, measure, dimension; `meta.ai_context` trên view và member (không có hiệu lực ở cấp cube, tối đa 2.000 ký tự) để ghi từ đồng nghĩa, viết tắt, measure nên dùng. | [AI context](https://docs.cube.dev/docs/data-modeling/ai-context) |
| Ví dụ tin cậy | Certified query: file Markdown có `user_request` và câu SQL. Agent có thể dùng nguyên, sửa lại, hoặc tự viết query khác. | [Certified queries](https://docs.cube.dev/admin/ai/certified-queries) |
| Đo lường | Evals: bộ câu hỏi kèm SQL chuẩn, chấm `exact` hoặc `ai`, accuracy = passed/total. Nằm trong IDE của Cube Cloud. | [Evals](https://docs.cube.dev/admin/ai/evals) |

Semantic Model Agent, Analytics Chat và Evals được mô tả như tính năng của nền tảng Cube; không có bằng chứng chúng chạy trong Cube Core offline. [Cube agentic AI](https://cube.dev/agentic-ai).

### 7.2 Kỹ thuật DataMate cần để tự sinh các artifact tương đương

Với business chưa thấy trước, không có người viết YAML. Chuỗi kỹ thuật đề xuất, theo thứ tự chạy lúc khởi tạo:

1. **Profiling xác định.** Kiểu, tỉ lệ rỗng, số giá trị khác nhau, min/max, khoảng ngày, mẫu giá trị cho từng cột. Đây là dữ kiện đầu vào cho mọi bước sau.
2. **Dò hạt dữ liệu và khóa.** Kiểm tra tính duy nhất của khóa ứng viên. Kiểm tra bao hàm giá trị (giá trị cột con nằm trong cột cha) cho khóa ngoại ứng viên. Xác định cardinality 1-1 hay 1-n. Kiểm tra fan-out: số dòng và tổng tiền trước và sau join phải khớp kỳ vọng.
3. **Phân loại bảng.** Fact (dòng hàng, thanh toán, phiếu nhập), dimension (danh mục hàng, khách), lookup (quy đổi đơn vị). Quy tắc trên profile trước, LLM đề xuất cho trường hợp còn lại.
4. **Gán vai trò cột.** Tiếp nối [spec Phase 1 §3.4](../02_data_normalization/01_phase_1_preprocessing_spec.md): header, mẫu giá trị và README là bằng chứng cho dimension hoặc measure ứng viên.
5. **LLM đề xuất, code kiểm.** LLM đọc profile + README + header + mẫu rồi sinh model theo một JSON schema cố định (structured output). Code kiểm từng mục: cột tham chiếu có tồn tại; biểu thức measure biên dịch và chạy được trên DuckDB; join qua được kiểm tra khóa ở bước 2. Mục không qua thì giữ trạng thái `candidate`, không dùng làm mặc định.
6. **Biên dịch rulebook thành định nghĩa metric.** Đọc `/data/rulebook.md` lúc chạy, tách thành rule card: bộ lọc trạng thái, cột ngày xác định kỳ, cột tiền dùng cho doanh thu. Mỗi metric là một tổng hợp có bộ lọc, cùng dạng với measure `filters` của Cube. Doanh thu và công nợ dùng bộ lọc khác nhau nên không gộp thành một bộ lọc "đơn hợp lệ".
7. **Context cho agent.** Từ đồng nghĩa và viết tắt lấy từ README và từ điển câu hỏi, gắn vào từng member. Chỉ mục giá trị thực thể (tên hàng, mã, khách) có bản bỏ dấu để retrieval khớp câu hỏi không dấu.
8. **Ví dụ query mẫu.** Chỉ lấy từ train và dữ liệu tự sinh, viết trên khái niệm chung (đơn hàng, dòng hàng, sản phẩm) chứ không trên tên bảng của một business.
9. **Đo.** PA trên train chia theo business, so nhánh có và không có semantic layer như mục 6.

### 7.3 Hệ quả cho kiến trúc

- Có thể nghiên cứu sinh YAML tương thích để PoC Cube Core nạp. Một nhánh khác là semantic layer nhẹ tự biên dịch các định nghĩa metric và view được hỗ trợ thành SQL DuckDB, không cần Cube server; đây là phương án cần triển khai và kiểm thử, không mặc nhiên tương đương Cube.
- Bước 5 dùng LLM chính, nên không thêm tham số vào ngân sách 15B. Chi phí là thời gian khởi tạo cho mỗi business và nằm trong sáu giờ.
- Hạn nộp Docker là 16/11/2026 ([Rule_submission](../00_reviews/Rule_submission.md)). Chạy Cube Core cùng Cube Store trong một container offline là rủi ro tiến độ; chưa có phép đo nào ủng hộ việc đưa nó vào đường chạy chính.

> [!INFO] **Agent Attribution**
> Mục 7 bổ sung bởi **OpenAI Codex (GPT-6.1 Terra)** vào ngày 2026-11-10 từ tài liệu Cube. Chưa chạy Cube, chưa đo trên dữ liệu.

> [!INFO] **Agent Attribution**
> Nghiên cứu bởi **Codex (GPT-6)** vào ngày 2026-11-08 từ tài liệu chính thức Cube và tài liệu DataMate trong repo. Chưa thực hiện benchmark hay kiểm thử runtime Cube.
