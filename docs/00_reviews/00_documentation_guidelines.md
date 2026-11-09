---
id: "00_documentation_guidelines"
title: "Quy chuẩn tổ chức tài liệu và xây dựng Rulebook"
category: "guidelines"
status: "approved"
last_updated: "2026-11-03"
author: "Antigravity"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
tags:
  - guidelines
  - documentation
  - rulebook
  - obsidian
  - multi-agent
---

# Quy chuẩn tổ chức tài liệu và xây dựng Rulebook (Zalo AI Challenge - DataMate)

Tài liệu này quy định cấu trúc thư mục, định dạng tên file, và cú pháp chuẩn cho toàn bộ tài liệu kỹ thuật, kiến trúc và quy tắc nghiệp vụ trong dự án.

---

## 1. Cấu trúc thư mục & Quy ước đặt tên file

Tất cả các thư mục và file Markdown đều sử dụng tiền tố số hai chữ số (`00_`, `01_`, `02_`...) theo định dạng snake_case:

```text
docs/
├── 00_reviews/              # Đề bài, luật thi, chấm điểm, quy chuẩn
│   ├── 00_documentation_guidelines.md
│   ├── 01_open_questions.md # Câu hỏi mở & câu trả lời đã chốt
│   ├── Desc.md              # Mô tả đề bài gốc
│   ├── Evaluation.md        # Thang đo điểm PA (+1/0/-1), luật so khớp từng type
│   ├── Data.md              # Mô tả dữ liệu, splits, rulebook mặc định, format nộp
│   ├── Rule_submission.md   # Quy chế thi & giới hạn tài nguyên
│   ├── Docker_guideline.md  # Hướng dẫn đóng gói Docker (bản text của PDF)
│   └── assets/              # PDF & ảnh gốc từ BTC
│
│   # Các thư mục 01_–05_ dưới đây là KẾ HOẠCH, chưa được tạo.
├── 01_architecture/         # Thiết kế kiến trúc hệ thống
│   ├── 00_system_blueprint.md
│   ├── 01_routing_strategy.md
│   └── 02_abstain_framework.md
│
├── 02_data_normalization/   # Xử lý và làm sạch dữ liệu bảng tính
│   ├── 00_spreadsheet_parsing.md
│   ├── 01_cell_formatting_vn.md
│   └── 02_duckdb_schema.md
│
├── 03_business_rules/       # Trích xuất quy tắc nghiệp vụ từ README
│   └── 00_rule_compilation_spec.md
│
├── 04_experiments/          # Nhật ký đánh giá & Dev set
│   ├── 00_dev_set_taxonomy.md
│   └── 01_experiment_log.md
│
└── 05_deployment/           # Đóng gói nghiệm thu Docker
    ├── 00_docker_guideline.md
    └── 01_reproducibility_check.md
```

---

## 2. Quy chuẩn gán định danh AI (Multi-Agent Attribution)

Vì dự án sử dụng nhiều mô hình AI (ChatGPT, Claude, DeepSeek, Gemini, Perplexity...) để phản biện chéo, **mỗi file markdown khi sinh ra BẮT BUỘC phải khai báo nguồn gốc trong Frontmatter**:

```yaml
---
author: "Tên Agent / Chat"        # Ví dụ: Antigravity, ChatGPT, Claude, DeepSeek
model: "Tên mô hình cụ thể"       # Ví dụ: Gemini 3.8 Flash, GPT-4o, Claude 3.7 Sonnet
role: "Vai trò trong tài liệu"   # Ví dụ: Architect, Reviewer, Debater, Coder
source_ref: "Ngữ cảnh / Prompt"  # Tùy chọn: Link phiên chat hoặc mục đích
---
```

Cuối mỗi tài liệu hoặc đóng góp quan trọng, chèn một **Callout đóng góp** (Obsidian Callout):
> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo / phản biện bởi **Antigravity (Gemini 3.8 Flash)** vào ngày 2026-11-03.

---

## 3. Cấu trúc chuẩn của một tài liệu kỹ thuật

Mỗi tài liệu kỹ thuật cần bao gồm các phần:
1. **Frontmatter YAML**: Chứa `id`, `title`, `category`, `status`, `last_updated`, `tags`.
2. **Mục tiêu (Objective)**: Tóm tắt 1-2 câu nội dung file giải quyết.
3. **Bối cảnh & Ràng buộc (Context & Constraints)**: Ràng buộc phần cứng, thời gian, quy chế thi.
4. **Đặc tả kỹ thuật (Specification)**: Thuật toán, logic, sơ đồ Mermaid.
5. **Code mẫu (Implementation)**: Đoạn code mẫu thực thi.
6. **Rủi ro & Trường hợp biên (Edge Cases & Risks)**: Các điểm dễ gây sai sót.
7. **Checklist kiểm thử (Acceptance Criteria)**: Các tiêu chí hoàn thành.

---

## 4. Cấu trúc chuẩn của một "Rule Card" (Nghiệp vụ SME)

Mỗi quy tắc nghiệp vụ trích xuất từ `README.md` cần được chuẩn hóa để sinh ra SQL View tương ứng:

```yaml
---
rule_id: "RULE_<METRIC>_<ID>"
business_id: "biz_xxx"
name: "Tên quy tắc nghiệp vụ"
aliases:
  - "từ khóa 1"
  - "từ khóa viết tắt"
formula: "Công thức toán học"
default_filters:
  - "điều_kiện_lọc_1"
  - "điều_kiện_lọc_2"
sql_view_template: |
  CREATE VIEW v_view_name AS ...
gold_verification:
  test_query: "SELECT ..."
  expected_value: 0
---
```
