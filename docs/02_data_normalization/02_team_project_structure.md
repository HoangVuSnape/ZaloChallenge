---
id: "02_team_project_structure"
title: "Cấu trúc dự án và phối hợp Phase 1"
category: "architecture"
status: "development"
last_updated: "2026-11-09"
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
README.md                                 Bắt đầu, ràng buộc và bản đồ repo
pyproject.toml                            Môi trường Python và dependency dùng chung
data/                                     Dữ liệu cuộc thi, output cục bộ; không commit
docs/00_reviews/                          Đề bài, chấm điểm và quy định chính thức
docs/02_data_normalization/               Đặc tả preprocessing và hướng dẫn nhóm
docs/04_experiments/                      Phương pháp và kết quả thí nghiệm
scripts/experiments/question_preprocessing/
  reference_questions.py                  Tạo đề xuất tham chiếu online, chỉ dùng khi phát triển
scripts/experiments/tests/                Kiểm thử các script thí nghiệm
scripts/experiments/                      Các prototype và thí nghiệm hiện có
scripts/profile_raw_tables.py             Thống kê cấu trúc dữ liệu, không phải loader
notebook/                                 Khám phá và thử nghiệm
```

`reference_questions.py` không phải inference normalizer: nó gửi câu hỏi train tới OpenRouter, tạo proposal `unreviewed` và cần người duyệt. Chạy theo [hướng dẫn tạo reference](../04_experiments/09_phase_1_reference_generation.md). `materialize_train_sources.py` là prototype SQLite in-memory cho thí nghiệm train, không phải pipeline DuckDB production.

**Chưa có** package runtime preprocessing hoặc pipeline insert dữ liệu vào DuckDB trong repository hiện tại. Các tên trong phần dưới là vị trí thống nhất cho code mới, không khẳng định chúng đã chạy được. Không tạo module rỗng hay dùng prototype online làm inference.

## Vị trí cho code runtime mới

Khi triển khai inference, tạo package cài đặt được theo `src/` và cấu hình build tương ứng trong `pyproject.toml`. Nhóm triển khai tính năng đầu tiên chịu trách nhiệm tạo package và test của chính tính năng đó, không thêm placeholder.

```text
src/datamate/
  question_preprocessing/    Giữ raw question, tạo candidate và refine có evidence
  business_data/             Catalog, đọc nguồn, provenance, coverage
  storage/                   Quản lý DuckDB/artifact cục bộ và vòng đời cache
  ...                        Các phase khác chỉ thêm khi được triển khai
tests/                       Test runtime theo cùng phạm vi module
```

`src/datamate/` và `tests/` ở sơ đồ này là **đích dự kiến**, chưa tồn tại; không có lệnh import hay entrypoint runtime nào được đảm bảo trước khi code thực sự được tích hợp. Không di chuyển các prototype đang được dùng chỉ để khớp sơ đồ: mỗi lần chuyển phải cập nhật toàn bộ import, lệnh, test và fingerprint liên quan.

## Ranh giới công việc

| Nhóm | Sở hữu | Không tự quyết thay nhóm khác |
|---|---|---|
| Question preprocessing | Raw question, NFC và span, candidate Telex/VNI/teencode và dạng tìm kiếm; refinement khi có evidence hợp lệ. | Không suy đoán schema hoặc chỉnh dữ liệu doanh nghiệp; không tự quyết quy tắc nghiệp vụ hay thời gian tương đối. |
| Business data + DuckDB | Catalog business, đọc CSV/XLSX/SQLite, source reference, coverage/failure, dữ liệu và artifact DuckDB theo scope. | Không xóa thông tin nguồn theo giả định header/type; không coi mọi bảng hoặc join là đã xác nhận. |
| Tích hợp | Hợp đồng shared, orchestration, runtime rulebook, kiểm thử và đánh giá xuyên hai nhóm. | Không phụ thuộc OpenRouter lúc inference hoặc coi dữ liệu thiếu là `unanswerable` chỉ vì preprocessing thất bại. |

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
