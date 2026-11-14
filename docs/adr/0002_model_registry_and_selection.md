---
id: "adr_0002_model_registry"
title: "ADR 0002: Model manifest, selection switch and engine adapters"
category: "architecture"
status: "accepted"
last_updated: "2026-11-10"
author: "Claude Code"
model: "anthropic/claude-sonnet-5-5"
role: "Implementation engineer"
tags: [adr, models, registry, offline, inference]
---

# ADR 0002: Model manifest, selection switch and engine adapters

## Quyết định

1. **Danh mục model** là `models/manifest.toml`, được commit và đóng gói cùng weights (`/code/models/`). Mỗi mục mô tả một model có thể được dùng; nó không chứa cài đặt chạy.
2. **Công tắc chọn model** là bảng `[select]` trong cùng file: một dòng cho mỗi vai trò (`role`). Đổi model là đổi dòng này, qua review.
3. **Adapter chạy model** nằm trong gói `src/datamate/engines/`, chỉ import `contracts`. Các gói nghiệp vụ không import `engines`: mỗi gói khai báo một `Protocol` nhỏ cho thứ nó cần, và `runtime` nối backend đã chọn vào.
4. **So sánh nhiều model** là công cụ dev trong `scripts/experiments/model_comparison/`, ghi kết quả vào `data/derived/model_comparison/<run>/`.
5. Model gọi qua API (ví dụ OpenRouter trong `reference_questions.py`) **không** vào manifest. Chúng không đủ điều kiện chạy suy luận nên chỉ tồn tại trong `scripts/`.

## Lý do

Code nghiệp vụ không được biết tên model: khi đó thử model mới không cần sửa code và không làm đổi hành vi ở chỗ khác. Điều kiện của cuộc thi (README, Official_competition_rules, Docker guideline §8) yêu cầu khai báo từng model với nguồn, revision, ngày phát hành, licence và số tham số, nên danh mục có nguồn gốc là dữ liệu cần theo dõi, không phải tham số tinh chỉnh. Đặt công tắc trong file được commit thì mọi lần đổi model đều có lịch sử, được review, và được đóng gói vào image; `predict.sh` vẫn chạy không đối số và mặc định không đổi.

`engines` chỉ phụ thuộc `contracts` và không ai khác import nó, nên không làm đổi quy tắc phụ thuộc giữa nhóm câu hỏi và nhóm dữ liệu. Kiểm thử dùng model giả qua `Protocol`.

## Schema `models/manifest.toml`

Tên trường cố định; giá trị dưới đây là chỗ giữ chỗ trong tài liệu, không phải model thật.

```toml
[select]
question_normalizer = "<name>"      # một dòng cho mỗi role; đây là công tắc

[[model]]
name = "<name>"                     # duy nhất
role = "question_normalizer"        # vai trò; tập role do chủ gói đặt, không cố định ở đây
status = "candidate"                # candidate | selected | rejected
source = "<url hoặc repo>"
revision = "<commit hash>"
release_date = "YYYY-MM-DD"
licence = "<spdx>"
params_b = 0.0                      # tỷ tham số, tổng mọi tham số của model
path = "<thư mục dưới models/>"
sha256 = "<băm của weights>"
notes = ""                          # lý do loại hoặc giới hạn đã biết
```

## Kiểm tra khi khởi động (do `engines` thực hiện)

Vi phạm thì dừng với lỗi rõ ràng, không chạy tiếp với model khác:

- model được chọn tồn tại trong manifest, `path` ở dưới `models/`, `sha256` khớp, và không có truy cập mạng hay tải model lúc chạy;
- `release_date` trước 26/10/2026 và `licence` nằm trong danh sách cho phép;
- tổng `params_b` của mọi model được chọn (mọi role) không vượt 15B;
- `name` và `revision` của từng model được ghi vào `run.json`, log từng câu hỏi và fingerprint, để kết quả của hai model không lẫn nhau.

Ghi đè lúc thử (`--model <name>`, như generator đang làm) chỉ có trong dev script và không đi qua `predict.sh`.

## Hệ quả

- Công tắc model là ngoại lệ có chủ đích với quyết định "không có file cấu hình thứ hai" trong [ADR 0001](0001_repo_layout_follows_submission_contract.md), vì model là dữ liệu có nguồn gốc phải khai báo.
- `.gitignore` bỏ qua weights nhưng cho phép `models/manifest.toml`.
- Gói `engines` đã được khai báo trong quy tắc phụ thuộc (`tests/test_import_boundaries.py`) nhưng **chưa được tạo**, và `models/manifest.toml` cũng chưa tồn tại: một manifest rỗng hay một backend chưa chạy model thật chỉ là chỗ giữ chỗ. Người tích hợp model đầu tiên tạo cả hai cùng với model thật và test của nó, và thêm danh sách model vào README gốc.
- Người sở hữu `engines/` là nhóm tích hợp (cùng `runtime/`).

## Phương án đã loại

- **Tên model nằm trong code nghiệp vụ hoặc trong `predict.sh`**: đổi model phải sửa code; không có lịch sử review cho từng lần đổi.
- **`configs/` ở gốc repo chứa lựa chọn model**: xem ADR 0001; hai nơi mô tả cùng một model sẽ lệch nhau.
- **Một `models/` Python package**: trùng tên với thư mục weights `models/` ở gốc repo.
- **Đưa model hosted vào manifest để so sánh**: vi phạm điều kiện chạy offline và 15B, và làm manifest đánh lừa về những gì thực sự có thể nộp.

> [!INFO] **Agent Attribution**
> Prepared by **Claude Code (anthropic/claude-sonnet-5-5)** on 2026-11-10 from the model-switching design discussed with the driver, the README hard constraints and the Docker guideline §8.
