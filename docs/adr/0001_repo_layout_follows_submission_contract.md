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

1. Tên project trong `pyproject.toml` và namespace package là **`datamate`**. Thư mục gốc repo **hiện vẫn là `ZaloChallenge`**, giữ nguyên để không mất session chat AI gắn với đường dẫn; sẽ đổi thành `datamate` sau (xem Hệ quả).
2. Code chạy lúc inference nằm trong **`src/datamate/`** (src layout). Gốc repo không phải package Python.
3. Cấu trúc repo ánh xạ trực tiếp sang `/code/` trong image theo [Docker guideline §4](../00_reviews/Docker_guideline.md). Mọi thứ được nộp nằm ở một số vị trí cố định; mọi thứ còn lại không vào image.

## Lý do

Ban tổ chức cố định cấu trúc `/code/` và Dockerfile mẫu chỉ `COPY` các mục sau. Layout repo bám sát để ranh giới "cái nào được nộp" là ranh giới thư mục, không phải danh sách ngoại lệ.

| Trong repo | Trong image | Ghi chú |
|---|---|---|
| `predict.sh` | `/code/predict.sh` | Chạy không tham số; mặc định (model, seed, batch...) cố định trong script. |
| `requirements.txt` | `/code/requirements.txt` | **Sinh từ `uv.lock`** (`uv export`), không sửa tay. |
| `README.md` | `/code/README.md` | Phải có approach, khai báo model (tên, nguồn, revision, ngày phát hành, license, số tham số) và cách chạy. Mục "Submission" trong README đã có khung; điền khi có inference. |
| `src/datamate/` | `/code/src/datamate/` | Code inference. `predict.sh` đặt `PYTHONPATH=/code/src` và chạy `python -m datamate`. |
| `models/` | `/code/models/` | Trọng số; git-ignored. Mọi thứ cần cho inference phải ở trong image. |
| `training_code/` | `/code/training_code/` | Đủ khung theo §4: `README.md`, `requirements.txt`, `train.sh`, `configs/`, `src/`, `data_generation/`, `data/`, `logs/`, `checkpoints/`, `data_manifest.json`. `data/`, `logs/`, `checkpoints/` bị git-ignore vì chứa dữ liệu dẫn xuất từ cuộc thi, được tạo lúc đóng gói. Chứa script và log tạo dữ liệu bằng API, ví dụ `reference_questions.py`, khi dữ liệu đó được dùng. |

Không vào image: `data/` (nguyên thư mục), `docs/`, `notebooks/`, `scripts/`, `tests/`, `.scratch/`, `.env`, `.archify/`. Dockerfile mẫu chỉ `COPY` `models/`, `training_code/`, `predict.sh`, `README.md`, `src/`.

**Dữ liệu lúc chạy và lúc đóng gói** (Docker guideline §1, §3, §8, §9; Rule 6):

| Dữ liệu | Ở repo | Trong image | Ghi chú |
|---|---|---|---|
| Bộ test mà ban tổ chức chấm (public hoặc private) | `data/raw/<split>/` chỉ để chạy thử | **Không.** Tổ chức gắn vào `/data:ro` lúc chạy | Code inference chỉ đọc `/data`, không bao giờ đọc `data/` của repo. |
| Thứ inference cần khi chạy (từ điển, ví dụ few-shot rút từ train...) | `src/datamate/resources/` | `/code/src/datamate/resources/` | "Mọi thứ cần cho inference phải ở trong image"; nạp qua đường dẫn tương đối với package. |
| Dữ liệu dùng để huấn luyện hoặc sinh dữ liệu, kèm prompt và response API | `data/derived/`, `data/labels/` | `/code/training_code/data/` kèm `data_manifest.json` (đường dẫn, nguồn, kích thước, SHA-256) | Bước đóng gói xuất sang `training_code/data/`. `.dockerignore` **không được** loại trừ nó. |
| Kết quả chạy trên public/private test | `data/derived/runs/<split>/<run-id>/` | Không | Chỉ để upload và chấm; không bao giờ dùng để huấn luyện hay chỉnh tham số (Rule 6). |

Vì vậy bộ test thật nằm ngoài `src/` và ngoài image là đúng. Cái phải đi theo bài nộp là dữ liệu huấn luyện và tài nguyên inference, mỗi loại ở đúng chỗ ở bảng trên, không phải thư mục `data/`.

**Vì sao thêm tầng `datamate/` trong `src/`.** Docker chỉ bắt buộc `/code/src/`. Tầng `datamate` là namespace: package như `contracts`, `storage`, `runtime` không trùng với thư viện bên thứ ba, và import luôn là `from datamate.<miền> import ...`. Src layout cũng ngăn import nhầm code ở thư mục làm việc khi test.

**Vì sao hướng tới tên gốc repo `datamate`.** Gốc repo là kho chứa (dữ liệu, tài liệu, script, thí nghiệm), còn `datamate` là tên sản phẩm và tên package. Một tên duy nhất ở tên repo, tên project và namespace tránh nhầm lẫn. Đây là đích; không cần đổi ngay vì code nộp chỉ phụ thuộc `src/datamate/`, không phụ thuộc tên thư mục gốc.

## Hệ quả

- `src/datamate/` (hiện có `contracts/` và `__main__.py` báo lỗi vì pipeline chưa có), `tests/`, build backend `uv_build` trong `pyproject.toml` và test quy tắc import đã có; thêm gói mới không phải đổi cấu trúc. Cấu trúc bên trong package và quy tắc phụ thuộc xem [cấu trúc nhóm](../02_data_normalization/02_team_project_structure.md). Các mục bắt buộc của bài nộp (`predict.sh`, `requirements.txt`, `Dockerfile`, `.dockerignore`, `training_code/`) đã được tạo sẵn với nội dung trung thực: chúng báo "chưa cài đặt" chứ không giả vờ chạy. `tests/test_submission_layout.py` kiểm tra chúng không bị xóa hay hỏng.
- `scripts/` có thể gọi `datamate`, nhưng `src/datamate/` không được import `scripts/` (test kiểm tra). `scripts/experiments/` giữ tự đủ để sao chép vào `training_code/data_generation/` mà không sửa import. Thí nghiệm Phase 0 trong `scripts/experiments/` bị đóng băng; xem `scripts/README.md`.
- **Đổi tên thư mục gốc đang hoãn.** Khi đổi: (1) đổi thư mục, (2) `deactivate`, `uv sync` và kích hoạt lại `.venv` vì `VIRTUAL_ENV` và shebang giữ đường dẫn tuyệt đối cũ, (3) mở lại session AI ở thư mục mới, (4) chủ repo đổi tên remote GitHub (hiện `HoangVuSnape/ZaloChallenge`) rồi `git remote set-url origin <url mới>`. `.archify/` có receipt chứa đường dẫn cũ; không sửa tay vì sẽ sai sha256.

## Phương án đã loại

- **`src/` phẳng** (`src/contracts/`, `src/storage/`...): đúng Docker nhưng package top-level có thể trùng tên thư viện khác và phải đặt `PYTHONPATH` thủ công.
- **Package ở gốc repo**: trộn code nộp với dữ liệu, tài liệu và thí nghiệm; `COPY` phải liệt kê từng thư mục con.
- **`configs/` ở gốc repo**: hiện không có gì để đặt vào. Tham số ảnh hưởng hành vi nằm trong code kèm version và đi vào fingerprint (spec §3.10–3.11); đường dẫn do hợp đồng cố định (`/data`, `/result`); luật nghiệp vụ đọc từ `/data/rulebook.md` lúc chạy; từ điển là dữ liệu có version trong `src/datamate/resources/`. Một file cấu hình thứ hai chỉ làm hành vi khó tái lập hơn. Cấu hình huấn luyện nếu có sẽ ở `training_code/configs/` theo Docker guideline, tức là một thư mục huấn luyện duy nhất, không phải `configs/` gốc rồi sao chép. Ngoại lệ có chủ đích: danh mục và công tắc model trong `models/manifest.toml`, xem [ADR 0002](0002_model_registry_and_selection.md).
- **`artifacts/`**: trọng số đã có chỗ là `models/` (tên Docker bắt buộc, git-ignored); không có preprocessor đã huấn luyện vì chuẩn hóa dựa trên luật và từ điển; output chạy thử vào `data/derived/` hoặc `/tmp`. Thêm `artifacts/` chỉ tạo hai nơi cho cùng một thứ.
- **`data/interim/` + `data/processed/`**: `processed` ngụ ý "sẵn sàng huấn luyện", không đúng với đề xuất chưa duyệt; `interim` và `processed` khó phân ranh giới. Repo dùng `derived/` (sinh lại được) và `labels/` (người đã duyệt, không sinh lại được), phân theo khả năng sinh lại chứ không theo giai đoạn.

> [!INFO] **Agent Attribution**
> Prepared by **Claude Code (anthropic/claude-sonnet-5-5)** on 2026-11-10 from the Docker guideline §4/§9 and the repository layout decision confirmed by the driver.
