---
id: "adr_0001_repo_layout"
title: "ADR 0001: Repo layout follows the organizers' submission contract"
category: "architecture"
status: "accepted"
last_updated: "2026-11-10"
author: "Claude Code"
model: "anthropic/claude-sonnet-5-5"
role: "Implementation engineer"
tags: [adr, layout, docker, src-layout]
---

# ADR 0001: Repo layout follows the organizers' submission contract

## Quyết định

1. Thư mục gốc của repo tên **`datamate`** (trước đây `ZaloChallenge`). Tên project trong `pyproject.toml` cũng là `datamate`.
2. Code chạy lúc inference nằm trong **`src/datamate/`** (src layout). Gốc repo không phải package Python.
3. Cấu trúc repo ánh xạ trực tiếp sang `/code/` trong image theo [Docker guideline §4](../00_reviews/Docker_guideline.md). Mọi thứ được nộp nằm ở một số vị trí cố định; mọi thứ còn lại không vào image.

## Lý do

Ban tổ chức cố định cấu trúc `/code/` và Dockerfile mẫu chỉ `COPY` các mục sau. Layout repo bám sát để ranh giới "cái nào được nộp" là ranh giới thư mục, không phải danh sách ngoại lệ.

| Trong repo | Trong image | Ghi chú |
|---|---|---|
| `predict.sh` | `/code/predict.sh` | Chạy không tham số; mặc định (model, seed, batch...) cố định trong script. |
| `requirements.txt` | `/code/requirements.txt` | **Sinh từ `uv.lock`** (`uv export`), không sửa tay. |
| `README.md` | `/code/README.md` | Phải có approach, khai báo model (tên, nguồn, revision, ngày phát hành, license, số tham số) và cách chạy. Bổ sung khi có inference. |
| `src/datamate/` | `/code/src/datamate/` | Code inference. `predict.sh` đặt `PYTHONPATH=/code/src` và chạy `python -m datamate`. |
| `models/` | `/code/models/` | Trọng số; git-ignored. Mọi thứ cần cho inference phải ở trong image. |
| `training_code/` | `/code/training_code/` | Lắp lúc đóng gói (`README.md`, `requirements.txt`, `configs/`, `data_generation/`, `data/`, `logs/`...). Chứa script và log tạo dữ liệu bằng API, ví dụ `reference_questions.py`. Không tạo sớm. |

Không vào image: `data/`, `docs/`, `notebook/`, `scripts/`, `tests/`, `.scratch/`, `.env`, `.archify/`. Cần `.dockerignore` tương ứng khi viết Dockerfile.

**Vì sao thêm tầng `datamate/` trong `src/`.** Docker chỉ bắt buộc `/code/src/`. Tầng `datamate` là namespace: package như `contracts`, `storage`, `runtime` không trùng với thư viện bên thứ ba, và import luôn là `from datamate.<miền> import ...`. Src layout cũng ngăn import nhầm code ở thư mục làm việc khi test.

**Vì sao gốc repo tên `datamate`.** Gốc repo là kho chứa (dữ liệu, tài liệu, script, thí nghiệm), còn `datamate` là tên sản phẩm và tên package. Một tên duy nhất ở tên repo, tên project và namespace tránh nhầm lẫn.

## Hệ quả

- `src/datamate/` và `tests/` **chưa tồn tại**. Người triển khai tính năng runtime đầu tiên tạo chúng cùng cấu hình build trong `pyproject.toml` (hiện `package = false`). Cấu trúc bên trong package và quy tắc phụ thuộc xem [cấu trúc nhóm](../02_data_normalization/02_team_project_structure.md).
- `scripts/experiments/` giữ tự đủ để có thể sao chép vào `training_code/data_generation/` mà không phải sửa import.
- Remote GitHub hiện vẫn là `HoangVuSnape/ZaloChallenge`. Đổi tên remote là việc của chủ repo; đổi xong chạy `git remote set-url origin <url mới>`.
- Môi trường ảo và đường dẫn tuyệt đối gắn với thư mục cũ phải tạo lại: sau khi đổi tên, `deactivate`, rồi `uv sync` và kích hoạt lại `.venv`.

## Phương án đã loại

- **`src/` phẳng** (`src/contracts/`, `src/storage/`...): đúng Docker nhưng package top-level có thể trùng tên thư viện khác và phải đặt `PYTHONPATH` thủ công.
- **Package ở gốc repo**: trộn code nộp với dữ liệu, tài liệu và thí nghiệm; `COPY` phải liệt kê từng thư mục con.

> [!INFO] **Agent Attribution**
> Prepared by **Claude Code (anthropic/claude-sonnet-5-5)** on 2026-11-10 from the Docker guideline §4/§9 and the repository layout decision confirmed by the driver.
