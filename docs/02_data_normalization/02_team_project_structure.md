---
id: "02_team_project_structure"
title: "Cấu trúc dự án và phối hợp Phase 1"
category: "architecture"
status: "development"
last_updated: "2026-11-11"
author: "OpenAI Codex"
model: "openai-codex/gpt-6.1-terra"
role: "Implementation engineer"
tags: [team, phase-1, question-preprocessing, business-data, duckdb]
---

# Cấu trúc dự án và phối hợp Phase 1

## Mục tiêu

Giúp hai nhóm làm việc độc lập trên chuẩn hóa câu hỏi và chuẩn bị dữ liệu doanh nghiệp, sau đó tích hợp qua các thao tác và dữ liệu có nguồn gốc rõ ràng. Tài liệu này quy định vị trí công việc; [đặc tả Phase 1](01_phase_1_preprocessing_spec.md) quyết định hành vi và hợp đồng chi tiết.

## Cấu trúc hiện tại

```text
README.md, AGENTS.md, CLAUDE.md, CONTEXT.md   Bắt đầu, quy tắc cho agent, thuật ngữ miền
pyproject.toml, uv.lock, .python-version      Môi trường Python; `datamate` là package src-layout cài được
skills-lock.json, .agents/skills/             Skill dùng chung của team
predict.sh, Dockerfile, .dockerignore         Bài nộp: entry point, image, build context (báo lỗi cho đến khi có pipeline)
requirements.txt                              Sinh từ uv.lock bằng `uv export --no-dev --no-emit-project`, không sửa tay
src/datamate/                                 Code inference (được nộp). Hiện có `contracts/` và `__main__.py`
training_code/                                Khung bắt buộc của ban tổ chức (§4); `data/`, `logs/`, `checkpoints/` git-ignored
tests/                                        Test của src/: contracts, quy tắc import và đường dẫn, bố cục bài nộp
models/                                       Trọng số model, git-ignored (chỉ `.gitkeep`)
data/raw/<split>/                             Dữ liệu chính thức, chỉ đọc; mỗi split có cùng hình dạng với `/data` của container
data/derived/<artifact>/<run>/                Output do code sinh từ raw, xoá và sinh lại được
data/labels/<artifact>/                       Nhãn đã được người duyệt, không sinh lại được (tạo khi có review đầu tiên)
data/datazip/                                 File zip tải về. Cả `data/` đều git-ignored; quy tắc xem README
docs/00_reviews/                              Đề bài, chấm điểm, quy định chính thức
docs/02_data_normalization/                   Đặc tả Phase 1 và hướng dẫn nhóm
docs/04_experiments/                          Phương pháp và kết quả thí nghiệm
docs/adr/, docs/agents/, docs/research/       Quyết định kiến trúc, cấu hình skill, tài liệu tham khảo
scripts/                                      Tool phát triển, không nộp; xem scripts/README.md
scripts/experiments/question_preprocessing/   Tool online tạo reference (đang dùng)
scripts/experiments/*.py, archive/, tests/    Thí nghiệm Phase 0: ĐÓNG BĂNG, không di chuyển
.scratch/                                     Spec, ticket, bản đồ công việc (issue tracker cục bộ)
.archify/                                     Output của skill Archify, git-ignored (không commit); diagram muốn chia sẻ để vào `docs/diagrams/`
notebooks/                                    Khám phá, không chứa logic production
```

`docs/adr/`, `docs/agents/`, `docs/research/` không đánh số vì skill và công cụ mong đợi đúng tên thư mục này; các thư mục còn lại giữ quy ước đánh số.

`reference_questions.py` không phải inference normalizer: nó gửi câu hỏi train tới OpenRouter, tạo proposal `unreviewed` và cần người duyệt. Chạy theo [hướng dẫn tạo reference](../04_experiments/09_phase_1_reference_generation.md). `materialize_train_sources.py` là prototype SQLite in-memory cho thí nghiệm train, không phải pipeline DuckDB production.

**Chưa có** pipeline đọc nguồn hay nạp DuckDB. `src/datamate/` mới có `contracts/`; các gói còn lại được thêm khi có tính năng đầu tiên (xem bên dưới). Prototype online không bao giờ là code inference.

## Cấu trúc runtime đã chốt

Package đặt theo **miền chức năng**, không theo số phase: tên phase đổi, miền thì không. Cài đặt: `uv sync` (editable, build backend `uv_build`). Chạy test: `python -m unittest discover -s tests -t .`.

```text
src/datamate/
  contracts/                CÓ SẴN. Kiểu dùng chung, chỉ dữ liệu: Scope, SourceRef, Region, Budget, Coverage,
                            Issue, OperationResult và các tập giá trị cố định của spec §3.0.
                            Chủ gói sẽ thêm Interpretation, QuestionRecord, EntityLink, Trace khi cần.
  values/                   Parse số/ngày thành candidate (§3.3); hàm thuần, dùng cho cả cột dữ liệu và span câu hỏi.
  question_preprocessing/   NFC + span, teencode, Telex/VNI, prepare_question, refine_question (§3.6–3.7).
  business_data/            Catalog, đọc nguồn (csv/xlsx/sqlite), vùng bảng/header/view, column role,
                            relationship, coverage (§3.1–3.5).
  storage/                  DuckDB một-writer, manifest artifact, fingerprint, publish, eviction (§3.10).
  linking/                  search_entity_links: ghép câu hỏi với dữ liệu business (§3.8). Điểm nối hai nhóm.
  query/                    Đường trả lời (ADR 0004): metric query, compiler sang SQL trên cube/gold, giải time label,
                            dựng context, hard/soft abstain. Model nối vào qua Protocol từ `runtime`.
  runtime/                  Đọc rulebook/calendar của split, deadline/budget, vòng lặp theo câu hỏi,
                            ghi submission.jsonl (append + flush) và log theo Docker guideline.
  engines/                  CHƯA CÓ (tạo khi có model đầu tiên). Nạp `models/manifest.toml`, kiểm tra offline/hash/15B,
                            tạo backend cho model đã chọn. Xem ADR 0002.
  resources/                Từ điển có version đóng gói cùng package (teencode...).
  __main__.py               Điểm vào cho predict.sh.
tests/                      Phản chiếu package; thêm integration/ và fixtures/ tổng hợp khi có.
```

Cấu hình build, thư mục `tests/` và test quy tắc import đã có, nên **thêm một gói không cần đổi cấu trúc**. Người làm tính năng đầu tiên của gói tạo `src/datamate/<gói>/` cùng test của nó. Test `tests/test_import_boundaries.py` áp dụng quy tắc phụ thuộc dưới đây và thất bại với gói chưa được khai báo, nên khai báo gói vào `ALLOWED` và vào tài liệu này trong cùng thay đổi. Không tạo gói hay thư mục rỗng chỉ để giữ chỗ, trừ các mục bắt buộc của bài nộp bên dưới vì ban tổ chức cố định chúng.

Phần nộp bài (`predict.sh`, `requirements.txt`, `Dockerfile`, `.dockerignore`, `training_code/`) đã có đủ khung; nội dung thật được điền khi có inference và huấn luyện. Ánh xạ repo → `/code/` ở [ADR 0001](../adr/0001_repo_layout_follows_submission_contract.md). `scripts/` có thể gọi `datamate`; `src/datamate/` **không** import `scripts/`, thư viện mạng hay công cụ phát triển (test kiểm tra).

### Quy tắc phụ thuộc

```text
contracts                 → (không import gói nào khác)
values                    → contracts
question_preprocessing    → contracts, values
storage                   → contracts
business_data             → contracts, values, storage
linking                   → contracts, values, core, semantic (gold distinct values, ADR 0004)
query                     → contracts, core, storage, semantic, linking
engines                   → contracts (chỉ `runtime` nối vào các gói khác)
runtime                   → tất cả
```

- `question_preprocessing` **không** import `business_data`/`storage`/`linking`: `prepare_question` chỉ phụ thuộc câu hỏi và từ điển (§3.0). `refine_question` nhận kết quả search dưới dạng kiểu trong `contracts`.
- `business_data` không import `question_preprocessing`. Chỉ `linking` và `runtime` thấy cả hai nhánh.
- `contracts` chỉ đổi khi cả hai nhóm đồng ý (cùng PR cập nhật consumer và đặc tả §3.9). `tests/test_import_boundaries.py` đọc AST để kiểm các quy tắc này.
- Không có `utils/`: mỗi hàm thuộc miền nào thì ở miền đó. Chưa có `cleaning`: spec không có chế độ "bảng sạch tốt nhất"; chỉ có view/interpretation được chọn tường minh.
- Số liệu budget chưa đo (§3.11) nên không đặt vào file cấu hình; giá trị mặc định nằm trong code, kèm version vào fingerprint. Ngoại lệ có chủ đích duy nhất là `models/manifest.toml` ([ADR 0002](../adr/0002_model_registry_and_selection.md)).
- Gói nghiệp vụ không import `engines`: chúng khai báo Protocol cho thứ cần, `runtime` nối model vào.

> [!IMPORTANT] **Cập nhật 2026-11-11 ([ADR 0003](../adr/0003_silver_lossless_gold_interprets.md))**
> Code thực tế dùng các gói `core/`, `ingestion/` (silver), `semantic/` (binding, gold, metrics), `storage/`, `testing/` (oracle, invariant gate), khai báo trong `tests/test_import_boundaries.py`. Lập trường "chưa có `cleaning`" được thay bằng: silver chỉ khôi phục cấu trúc và không mất thông tin; mọi diễn giải (loại dòng tổng, ffill, ép kiểu, khử trùng) nằm ở gold, theo khái niệm và có bằng chứng. Quyền sở hữu:
>
> | Gói | Chủ |
> |---|---|
> | `ingestion/`, `storage/`, `semantic/`, `resources/semantic/` | Business data |
> | `testing/` (oracle độc lập, gate 44 SME) | Tích hợp |
> | `resources/` từ điển câu hỏi | Question preprocessing |
>
> **Cập nhật 2026-11-12 ([ADR 0004](../adr/0004_metric_query_ir_answer_path.md)):** thêm gói `query/` (đường trả lời: metric query → compiler → đáp án hoặc abstain), phụ thuộc `contracts, core, storage, semantic, linking`, chủ là nhóm Tích hợp. `linking/` nay phụ thuộc `core, semantic` thay cho `business_data`: entity linking chạy trên distinct values của gold.

## Ranh giới công việc

| Nhóm | Sở hữu | Không tự quyết thay nhóm khác |
|---|---|---|
| Question preprocessing | `question_preprocessing/`, `resources/` (từ điển): raw question, NFC và span, candidate Telex/VNI/teencode; refinement khi có evidence hợp lệ. | Không suy đoán schema hoặc chỉnh dữ liệu doanh nghiệp; không tự quyết quy tắc nghiệp vụ hay thời gian tương đối. |
| Business data + DuckDB | `business_data/`, `storage/`: catalog, đọc CSV/XLSX/SQLite, source reference, coverage/failure, artifact DuckDB theo scope. | Không xóa thông tin nguồn theo giả định header/type; không coi mọi bảng hoặc join là đã xác nhận. |
| Tích hợp | `contracts/`, `values/`, `linking/`, `engines/`, `runtime/`, `tests/integration/`: hợp đồng chung, chạy và chọn model, orchestration, runtime rulebook, đánh giá xuyên hai nhóm. | Không phụ thuộc OpenRouter lúc inference hoặc coi dữ liệu thiếu là `unanswerable` chỉ vì preprocessing thất bại. |

Các nhóm có thể làm song song: question preparation ban đầu không phụ thuộc dữ liệu business; source search và refinement là seam tích hợp sau đó. Không gắn logic vào ID câu hỏi hay business.

## Hợp đồng bàn giao giữa hai nhóm

Đây là các **thao tác logic trong đặc tả**, không phải API Python đã triển khai. Tên hàm, kiểu Python và cách lưu vật lý cần được hai nhóm chốt khi triển khai; không tạo adapter giả trước khi có consumer thực tế.

1. Đầu vào câu hỏi giữ `id`, `business_id`, nguyên văn `question` và `as_of_date`. Question preparation giữ nguyên raw text, tạo bản NFC, ánh xạ span và candidate; không sửa tên, mã hoặc số khi thiếu evidence.
2. Business data cung cấp catalog và quyền đọc nguồn theo business/scope. `SourceRef` phải truy vết được nguồn, sheet/table, vị trí và fingerprint liên quan; giá trị gốc vẫn truy cập được.
3. Search trả candidates kèm scope, nguồn, transformation và coverage `not_started`, `completed`, `partial` hoặc `failed`. Không diễn giải `partial`/`failed` thành không có dữ liệu. `completed` chỉ xác nhận phạm vi đã đọc, không chứng minh candidate đúng.
4. Question refinement chỉ promote theo gate và evidence trong [đặc tả §3.0](01_phase_1_preprocessing_spec.md#30-integration-and-closure-decisions). Giữ alternatives và xung đột; khi evidence không đủ thì không tự chọn.
5. DuckDB là nơi làm việc/cache do nhóm business data quản lý, không phải nguồn sự thật thay thế file gốc. Không áp đặt một schema nghiệp vụ chung hoặc silent cast/dedup/merge. Thiết kế source reader và lưu trữ phải giữ provenance, mức coverage và lỗi; chi tiết ở [§3.1](01_phase_1_preprocessing_spec.md#31-business-data-preparation) và §3.9.

Quy tắc business, lịch và câu trả lời thuộc các phase sau. Runtime phải đọc rulebook của split hiện tại; không hard-code rulebook train.

## Quy trình làm việc nhóm

1. Trước khi code, chọn issue trong `.scratch/phase1-implementation/issues/` và đọc phần tương ứng của đặc tả. Mô tả input/output, nguồn evidence, lỗi/coverage và ai sở hữu phần thay đổi.
2. Với logic runtime mới, đặt code trong package runtime tương ứng và test hành vi bằng dữ liệu tổng hợp. Với thử nghiệm chỉ dùng train hoặc API ngoài, đặt dưới `scripts/experiments/`, ghi rõ mục đích và giới hạn; không import ngược từ runtime.
3. Khi đổi seam giữa nhóm, cập nhật đặc tả/tài liệu liên quan, consumer và test tích hợp trong cùng thay đổi. Không hard-code business ID để xử lý dữ liệu.
4. Chạy test hẹp của phần thay đổi và một kịch bản tích hợp thực tế khi có đủ implementation. Báo rõ phần chưa triển khai; không tuyên bố có DuckDB ingestion chỉ vì dependency đã được cài.
5. Không commit dữ liệu cuộc thi, key, database, output hoặc log chứa dữ liệu. Ghi cách tái lập và các phiên bản liên quan. Generator reference xử lý toàn bộ câu train; [holdout manifest](../04_experiments/08_phase_1_evaluation_holdout.md) đã retired.

## Ràng buộc khi tích hợp inference

- Inference offline hoàn toàn; dependency, model và SQLite extension của DuckDB cần sẵn trong image. Không tải extension lúc chạy.
- `/data` chỉ đọc; database/cache tạm ghi ở `/tmp`. Cần giữ source gốc và báo phạm vi đọc thất bại hoặc chưa xử lý.
- Ngân sách sáu giờ gồm khởi tạo và chuẩn bị dữ liệu; thực hiện có giới hạn và đo trên workload phù hợp, không giả định import toàn bộ là miễn phí.
- Pipeline cuối phải ghi từng câu trả lời và log theo [Docker guideline](../00_reviews/Docker_guideline.md). Các yêu cầu output chưa được thực hiện chỉ nhờ cấu trúc thư mục này.

> [!INFO] **Agent Attribution**
> Prepared by **OpenAI Codex (openai-codex/gpt-6.1-terra)** on 2026-11-09 from the Phase 1 specification and existing repository workflows.
