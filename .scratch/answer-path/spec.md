# Answer path: từ câu hỏi tới đáp án qua metric query trên gold

Status: ready-for-agent

Effort thực hiện [ADR 0004](../../docs/adr/0004_metric_query_ir_answer_path.md). Thuật ngữ theo `CONTEXT.md`, mục *Answering*: metric query, metric catalog, available catalog, entity candidate, time label, hard abstain, soft abstain, data absence. ADR 0004 và các doc official là nguồn sự thật; spec này không chép lại lý do của các quyết định.

## Problem Statement

Gold đã cho mọi SME cùng một bộ bảng, nhưng chưa có đường nào đi từ câu hỏi tiếng Việt lỏng lẻo (26% không dấu, teencode, viết tắt) tới một đáp án đúng kiểu. Khó khăn nằm ở mấy chỗ:

- **Điểm phạt nặng.** Sai bị −1, sai format cũng bị −1. Vì vậy mỗi bước giao cho LLM đều là rủi ro.
- **Model nhỏ hay sai đúng những chỗ quan trọng.** Model ≤ 15B chạy offline thường áp sai luật nghiệp vụ (huỷ, trả hàng, tuần bắt đầu từ thứ Hai), tính sai ngày tương đối và bịa ra tên cột hoặc giá trị không có trong data.
- **Ngân sách thời gian chặt.** Khoảng 500 câu phải xong trong 6 giờ, kể cả thời gian load model và dựng gold.
- **Private test có loại SME chưa từng gặp, và rulebook đổi theo split.**

Người vận hành cần một pipeline vừa trả lời đúng phần lớn câu hỏi, vừa biết khi nào nên im lặng.

## Solution

Mỗi câu hỏi đi qua đúng một đường:

1. Code tất định chuẩn bị context nhỏ, dưới khoảng 4k token: available catalog, profile SME, entity candidate, few-shot từ train và đoạn rulebook liên quan.
2. LLM đọc câu hỏi và sinh **một metric query** dạng JSON. Output bị ràng buộc bởi schema, trong đó tên measure, dimension, toán tử và giá trị entity đều là `enum`.
3. Compiler tất định dịch metric query sang SQL trên cube/gold, áp luật §1–§7 từ `metrics.yaml` và rulebook đọc lúc chạy.
4. Resolver giải time label ra khoảng ngày.
5. Formatter quyết định `answer_type` và viết đáp án theo rulebook.

Ngoài các trường hợp trên:

- Khi kiểm tra tất định thất bại hoặc độ tin cậy đã hiệu chỉnh không vượt 0.5, pipeline **abstain**.
- `unanswerable` chỉ được trả khi đã xác lập được data absence.

Người phát triển có thêm hai công cụ dev:

- gán nhãn metric query cho câu train, bằng cách giữ query nào chạy ra đúng `answers.jsonl`;
- đo accuracy theo từng tầng: LLM chọn đúng query hay chưa, compiler tính đúng hay chưa.

## User Stories

### Trả lời

1. As a người vận hành, I want mỗi câu hỏi trả về đúng một đáp án có kiểu (`number`, `percent`, `string`, `date`, `boolean`, `list`, `table`), `unanswerable` hoặc `abstain`, so that file submission luôn hợp lệ.
2. As a người vận hành, I want đáp án được ghi vào `/result/submission.jsonl` ngay khi chốt (append + flush), so that timeout không làm mất các câu đã xong.
3. As a người vận hành, I want mỗi câu có một bản ghi log gồm `id`, `answer`, `elapsed_ms`, `thinking` nguyên văn, metric query, SQL đã chạy và output, so that bài nộp đúng Docker guideline và tôi debug được.
4. As a người vận hành, I want pipeline chạy hoàn toàn offline và tất định (greedy, seed cố định), so that chạy lại cho cùng kết quả trong ngưỡng 0.03 PA.
5. As a người vận hành, I want mỗi câu tốn đúng một lượt sinh chính của LLM (cộng các lượt self-consistency nếu bật), so that p50 nằm quanh 15 s và không câu nào vượt 40 s.
6. As a người vận hành, I want một câu bị lỗi bất ngờ thì abstain câu đó rồi chạy tiếp, so that một exception không giết cả lượt chạy.

### Context cho LLM

7. As a LLM sinh metric query, I want chỉ thấy những measure, dimension và toán tử mà SME này phục vụ được (available catalog), so that tôi không chọn thứ không có data.
8. As a LLM, I want mỗi measure và dimension có mô tả ngắn bằng tiếng Việt kèm alias lấy từ `vocabulary.yaml`, so that tôi khớp được "dthu", "sp", "bn" với đúng mục.
9. As a LLM, I want một profile SME ngắn (khoảng ngày có data, các bảng gold dùng được, các dimension có giá trị), so that tôi biết câu hỏi có nằm trong phạm vi data không.
10. As a LLM, I want danh sách entity candidate kèm điểm cho từng cụm trong câu hỏi, so that tôi chọn giá trị đúng nguyên văn trong data thay vì tự viết.
11. As a LLM, I want 3–5 ví dụ few-shot là câu train giống nhất, đi kèm metric query đúng của chúng, so that tôi học được cách diễn đạt metric query cho kiểu câu này.
12. As a LLM, I want đoạn rulebook liên quan tới measure ứng viên, so that tôi hiểu nghĩa nghiệp vụ mà không phải tự áp luật.
13. As a người vận hành, I want context không bao giờ chứa sample rows hay bảng thô, và luôn dưới ngân sách token đã đặt, so that latency thấp và ổn định.
14. As a người vận hành, I want few-shot pool không chứa câu nào của business holdout và không bao giờ chứa câu public/private test, so that đánh giá không bị rò.

### Metric query và schema ràng buộc

15. As a LLM, I want output schema có trường `reasoning` ngắn (có trần token) đứng trước metric query, so that tôi suy luận được trước khi bị ép vào JSON.
16. As a người vận hành, I want trường `reasoning` được ghi nguyên văn vào `thinking` của log, so that đúng yêu cầu log.
17. As a người vận hành, I want schema của metric query được sinh cho từng câu từ available catalog và entity candidate, so that decoding có ràng buộc loại bỏ hẳn lỗi bịa cột và bịa giá trị.
18. As a người phát triển, I want metric query diễn đạt được: measure; group-by theo dimension; filter theo giá trị entity; filter theo ngưỡng giá trị; time label; top-k hoặc argmax/argmin; so sánh hai kỳ; so sánh hai thành viên; share of total; đếm có ngưỡng; kiểm tra xu hướng đơn điệu; và trường `output` (`value | top_k | argmax | compare | yes_no`), so that khoảng 96% câu train có dạng biểu diễn được.
19. As a người phát triển, I want metric query không hợp lệ (tham chiếu treo, kết hợp toán tử không cho phép, measure không khả dụng) bị validator từ chối với lý do rõ, so that nó dẫn tới hard abstain chứ không phải SQL sai.

### Entity linking

20. As a người vận hành, I want index entity dựng từ giá trị distinct của các cột chiều gold (sản phẩm, mã hàng, khách, nhân viên, nhóm, hoạt chất, kênh, phương thức thanh toán, nhà cung cấp), so that giá trị được chọn là giá trị filter thật trên gold.
21. As a người hỏi gõ không dấu hoặc teencode, I want "sting dau" khớp được "Sting dâu 330ml" và "dd" khớp được "đ", so that câu không dấu vẫn được trả lời.
22. As a người vận hành, I want mã có số 0 đầu và mã chữ-số được so khớp nguyên văn, không bị ép kiểu, so that "00123" không thành 123.
23. As a người vận hành, I want khi top-1 không vượt top-2 đủ xa, hoặc không có ứng viên nào vượt ngưỡng, thì hard abstain, so that không trả lời trên một entity đoán mò.
24. As a người vận hành, I want alias chỉ đến từ chính data hoặc README, không từ từ điển thương hiệu viết tay, so that không có tri thức gắn với SME cụ thể.
25. As a người phát triển, I want hàm so khớp dùng chung với ticket Phase 1 số 12 (`.scratch/phase1-implementation/issues/12-…`), so that không có hai thuật toán chuẩn hoá lệch nhau.

### Thời gian

26. As a người hỏi, I want "hôm nay", "hôm qua", "tuần rồi", "tháng trước", "quý này", "từ đầu năm", "N ngày gần nhất", "tính đến hết ngày D" được giải theo `as_of_date`, so that đáp án đúng kỳ.
27. As a người vận hành, I want resolver đọc định nghĩa tuần, ca và kỳ từ `/data/rulebook.md` và ngày lễ âm lịch từ `/data/calendar.csv` lúc chạy, so that rulebook private khác train vẫn đúng.
28. As a người vận hành, I want time label lạ hoặc mốc nằm ngoài khoảng data thì hard abstain (trừ khi measure cho phép kết quả 0 có nghĩa), so that không trả lời trên kỳ sai.

### Compiler và luật nghiệp vụ

29. As a người vận hành, I want compiler áp các predicate gắn luật (`counts_as_revenue`, `is_cancelled`, `as_of`…) từ `metrics.yaml`, so that LLM không bao giờ phải tự áp luật.
30. As a người vận hành, I want measure nào có luật bị báo `rule_changed` ở rulebook của split thì hard abstain, so that luật mới không bị áp sai một cách im lặng.
31. As a người vận hành, I want compiler chỉ sinh SQL đọc (read-only) trên DuckDB của run, so that không thể ghi vào `/data`.
32. As a người vận hành, I want kết quả rỗng hoặc NULL không giải thích được thì hard abstain, còn kết quả 0 có nghĩa (ví dụ không có đơn huỷ trong kỳ có data) thì trả 0, so that phân biệt được "không có" với "không tính được".

### Kiểu đáp án và format

33. As a người vận hành, I want `answer_type` suy ra tất định từ measure, toán tử và `output` của metric query, so that LLM không làm sai format.
34. As a người vận hành, I want tiền là số nguyên VND, số khác làm tròn 2 chữ số, phần trăm ở đơn vị phần trăm (âm khi giảm), ngày dạng `YYYY-MM-DD` hoặc `YYYY-MM`, đúng theo rulebook của split, so that không mất điểm vì format.
35. As a người vận hành, I want `string` và `list` dùng tên đúng nguyên văn trong gold, và `table` có cột đầu là tên entity, so that khớp quy tắc chấm.
36. As a người vận hành, I want thứ tự và cách phá hoà trong `list`/top-k theo rulebook, so that đáp án danh sách khớp thứ tự.

### Abstain và unanswerable

37. As a người vận hành, I want mọi điều kiện hard abstain (entity, time label, validator, `rule_changed`, kết quả rỗng không giải thích được, lỗi compiler) đều được ghi lý do vào log, so that tôi đếm được abstain theo nguyên nhân.
38. As a người vận hành, I want một calibrator nhận các tín hiệu (độ đồng thuận giữa k lần sinh, điểm link entity, log-prob, regex classifier có đồng ý không) và trả xác suất đúng, so that chỉ trả lời khi P(đúng) > 0.5.
39. As a người phát triển, I want calibrator được fit trên train với validation chia theo business, và hệ số được đóng gói tĩnh vào image, so that không fit trên test và chạy offline.
40. As a người vận hành, I want `unanswerable` chỉ khi data absence được xác lập (khái niệm không được bind, không cột bị từ chối nào là ứng viên, README không nhắc) và metric query đồng thuận cao, so that lỗi của pipeline không thành −1.
41. As a người vận hành, I want lỗi binding hay lỗi dựng gold của một SME dẫn tới abstain cho các câu phụ thuộc, không phải `unanswerable`, so that lỗi của mình không bị tính thành data thiếu.

### Self-consistency

42. As a người vận hành, I want có thể bật k lần sinh với đa dạng đến từ hoán vị few-shot hoặc biến thể chuẩn hoá câu hỏi (vẫn greedy), sau đó bỏ phiếu theo kết quả thực thi, so that tăng độ đúng mà vẫn tất định.
43. As a người vận hành, I want k và trần token `reasoning` là tham số đặt mặc định trong `predict.sh`, so that đổi được sau khi đo mà không sửa code.

### Công cụ dev: nhãn, đánh giá, catalog

44. As a người phát triển, I want gọi được việc thực thi một metric query mà không qua LLM, so that gán nhãn và đánh giá compiler độc lập với model.
45. As a người phát triển, I want một script gán nhãn đề xuất vài metric query cho mỗi câu train (được dùng model API, vì chỉ nằm trong `scripts/`) và chỉ giữ những query chạy ra đúng `answers.jsonl` theo luật chấm của `Evaluation.md`, so that có nhãn đúng mà không cần người viết tay.
46. As a người phát triển, I want câu train không có query nào khớp được cờ lại kèm lý do nghi ngờ (catalog thiếu, gold sai, link sai), so that đó là việc cần làm có thứ tự ưu tiên.
47. As a người phát triển, I want nhãn sinh ra được lưu dưới `data/labels/` hoặc `data/derived/`, không commit, kèm provenance (model, ngày, phiên bản catalog), so that tái lập được.
48. As a người phát triển, I want harness đánh giá end-to-end trên train báo PA, tỉ lệ trả lời, tỉ lệ abstain theo lý do, accuracy của metric query so với nhãn, accuracy của compiler và giây/câu, tách riêng phần holdout theo business, so that biết lỗi nằm ở tầng nào.
49. As a người phát triển, I want mỗi measure, dimension hay toán tử mới thêm vào catalog đi kèm test dữ liệu tổng hợp và nâng số câu train có nhãn khớp, so that catalog mở rộng có kiểm soát.
50. As a người phát triển, I want catalog vẫn không chứa `biz_`/`dev_` và không rẽ nhánh theo business, so that đúng luật cuộc thi.
51. As a người phát triển, I want model sinh được nối vào qua Protocol, và test chạy được với model giả, so that test không cần GPU.
52. As a người phát triển, I want model được chọn khai báo trong `models/manifest.toml` (ADR 0002) và tổng tham số ≤ 15B, so that bài nộp hợp lệ.

## Implementation Decisions

- **Hai seam công khai**, đã chốt với user:
  - **`answer_question`**: nhận câu hỏi (thô và dạng đã chuẩn hoá nếu có), `as_of_date`, gold của SME (kết nối DuckDB đã dựng gold, binding và availability), rulebook và calendar đã đọc của split, và một model thoả Protocol sinh có ràng buộc. Trả về đáp án có kiểu, hoặc `unanswerable`/`abstain` kèm lý do, cùng một bản ghi log.
  - **`execute_metric_query`**: nhận metric query, gold của SME, `as_of_date` và rulebook. Trả về đáp án đã format, hoặc lỗi có lý do (không hợp lệ, không khả dụng, rỗng, `rule_changed`). `answer_question` dùng chính seam này bên trong.
- **Gói mới `query/`**: model của metric query, validator, sinh JSON schema theo câu, compiler sang SQL, resolver thời gian, formatter, các luật hard abstain. Gói này được import `contracts, core, storage, semantic`.
- **`linking/`**: index entity trên gold và hàm so khớp dùng chung. Phụ thuộc đổi từ `business_data` sang `semantic`.
- **`runtime/`**: vòng lặp theo câu, nối model, ghi submission và log, deadline, calibrator.
- Ticket đầu tiên cập nhật `ALLOWED` trong test ranh giới import và doc cấu trúc team, đồng thời ghi chú rằng doc 04 §3 đã bị ADR 0004 thay thế.
- **Metric catalog** vẫn là `metrics.yaml` (một nguồn sự thật):
  - mở rộng thêm toán tử có tên và các measure, dimension còn thiếu, theo thứ tự tần suất trên train;
  - mỗi mục có mô tả tiếng Việt, alias và kiểu output dùng để suy `answer_type`;
  - loader hiện tại (kiểm tra cột cube, `rule.expect`) mở rộng để kiểm thêm toán tử.
- **Thứ tự ưu tiên mở rộng catalog**, theo số câu train:
  1. toán tử: top-k/argmax theo ngày, tháng, sản phẩm, khách; so sánh hai kỳ (179); so sánh hai thành viên (77); share of total (183); cửa sổ quanh ngày tăng giá (66); đếm có ngưỡng (58); xu hướng đơn điệu (23); filter giá trị cấp đơn (18); tách tồn kho [đơn vị lớn, đơn vị cơ bản] (18);
  2. measure: giá nhập trung bình (63), đơn giá theo ngày (63), tồn kho (60), các loại công nợ (~140), tiền nhập (48), số đợt giao (16), lô sắp hết hạn (~13);
  3. dimension: hoạt chất (46), size đồ uống (46), nhóm khách (45), kê đơn (44), kênh (29), nhân viên (21).

  Nhóm tính tự do (hàng ế, tỉ lệ hai đếm có ngưỡng, nhập trừ bán) chỉ làm sau, dưới dạng toán tử có tên.
- **Dạng metric query.** Một object JSON gồm: `reasoning`, `measure`, `group_by`, `filters` (dimension + giá trị lấy từ enum candidate), `value_filters`, `time` (time label), `operator` kèm tham số (`top_k`, `compare`, `share_of_total`, `having_count`, `is_monotonic`…) và `output`. Tên trường cụ thể và cách viết từng toán tử được chốt trong ticket đầu của `query/`, kèm test validator, sau khi `/prototype` cho biết dạng nào model 8–14B sinh đúng hơn.
- **Time label** là enum có cấu trúc:
  - mốc tuyệt đối: ngày, tháng, quý, năm, khoảng;
  - mốc tương đối: hôm nay, hôm qua, tuần/tháng/quý/năm này hoặc trước, N ngày gần nhất, từ đầu tháng/năm, tính đến hết ngày D;
  - ngày lễ theo `calendar.csv`.

  Resolver không chứa định nghĩa tuần hay ca viết cứng nếu rulebook có định nghĩa.
- **Decoding có ràng buộc** dùng backend structured output của engine (xgrammar hoặc tương đương, chọn ở prototype).
- **Few-shot retrieval** dùng câu đã chuẩn hoá, lấy top-k câu train có nhãn trong pool, không thuộc business đang hỏi và không thuộc holdout. Phương pháp (lexical hay embedding) chọn ở prototype; embedding model nếu dùng thì tính vào 15B.
- **Calibrator** là logistic/Platt trên vài tín hiệu, hệ số đóng gói tĩnh. Ngưỡng là P > 0.5 trên xác suất đã hiệu chỉnh.
- **Rulebook** đọc lúc chạy từ `/data/rulebook.md`. Luật format và luật nghiệp vụ được ánh xạ qua `rule` của `metrics.yaml` (cơ chế `rule.expect` đã có).
- **Không** có fallback SQL tự do, fast-path regex 0-LLM, sample rows trong prompt, hay từ điển alias viết tay (ADR 0004).

## Testing Decisions

- **Test tốt là test hành vi quan sát được qua seam,** không test layout nội bộ hay heuristic cụ thể. Ví dụ: "câu X trên gold tổng hợp Y với model giả trả query Z thì ra đáp án W, kiểu T" hoặc "ra abstain với lý do R".
- **Qua `answer_question`, dùng gold tổng hợp và model giả** (model giả trả metric query cố định, hoặc trả query sai để kiểm validator):
  - mỗi kiểu đáp án;
  - mỗi điều kiện hard abstain;
  - data absence → `unanswerable`, và lỗi binding → abstain;
  - entity không dấu, mã có số 0 đầu;
  - mỗi time label so với `as_of_date`, kể cả rulebook tổng hợp đổi định nghĩa tuần;
  - log có đủ trường.
- **Qua `execute_metric_query`:** mỗi measure và toán tử của catalog trên gold tổng hợp có đáp án tính tay; luật `rule_changed`; kết quả 0 có nghĩa so với rỗng không giải thích được.
- **Test schema:** enum của schema chỉ chứa available catalog và candidate; validator từ chối các metric query hỏng (dạng giống bộ 19 kiểu file hỏng trong `test_gold_spec`).
- **Unit test riêng** cho matcher và resolver chỉ khi lỗi khó chẩn đoán qua seam.
- **Prior art:**
  - `tests/test_gold_cubes.py`, `tests/test_gold_binding.py`, `tests/test_row_as_order.py`: gold tổng hợp trong DuckDB;
  - `tests/test_gold_spec.py`, `tests/test_semantic_metadata.py`: loader YAML và các kiểu file hỏng;
  - `tests/test_no_business_id_logic.py`, `tests/test_import_boundaries.py`, `tests/test_submission_layout.py`: luật chung.
- **Đánh giá chất lượng** (không phải unit test) là harness dev trong `scripts/`, cùng kiểu với `scripts/experiments/business_data/audit_all_smes.py`:
  - chạy trên train;
  - báo PA, tỉ lệ trả lời, abstain theo lý do, accuracy theo tầng, giây/câu;
  - tách holdout theo business;
  - ngưỡng và calibrator chỉ fit trên phần không holdout.
- **Mốc hồi quy:** số câu train có nhãn metric query khớp, và PA trên holdout train, không được giảm khi đổi catalog hay compiler.

## Out of Scope

- Chọn model cụ thể, trần token `reasoning`, k, phương pháp few-shot retrieval, số liệu latency: để `/prototype` đo. Spec chỉ cần chúng là tham số.
- Fine-tune model (SFT/GRPO) trên nhãn metric query.
- Chuẩn hoá câu hỏi (teencode, Telex/VNI): thuộc Phase 1 `question_preprocessing`. Đường trả lời nhận câu thô và câu đã chuẩn hoá nếu có.
- Sửa lớp gold, binding hay invariant gate (effort gold-cleaning), trừ khi nhãn train chỉ ra gold sai: khi đó mở ticket bên gold-cleaning.
- Nhóm câu tính tự do (~1.4%) ngoài các toán tử có tên.
- Docker image, `predict.sh` đầy đủ và đóng gói weights, trừ phần tham số mặc định của đường trả lời.

## Further Notes

- Số liệu nền (ngày 2026-11-12): độ phủ 3.000 câu train và research tài liệu gốc, tóm tắt trong ADR 0004 §Bối cảnh. File gốc ở thư mục ghi chú phiên, chưa nằm trong repo. Nếu cần lưu lâu dài thì đưa vào `docs/research/`.
- Ứng viên `/prototype`, nên chạy trước hoặc song song với các ticket đầu:
  1. model sinh (Qwen3-8B / Qwen3-14B / Qwen3.5-9B): accuracy của metric query và giây/câu trên 2×RTX 5090;
  2. trần token `reasoning`;
  3. k của self-consistency và AUROC abstain;
  4. recall entity linking với câu không dấu và teencode;
  5. số few-shot và cách chọn;
  6. độ dài context khi catalog đầy đủ.
- Model card Qwen3 cảnh báo greedy kết hợp thinking mode dễ lặp, nên dùng non-thinking kèm trường `reasoning` có trần.
- Tracker files commit cùng nhánh với code của effort (`docs/agents/issue-tracker.md`).
