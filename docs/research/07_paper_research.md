---
id: "07_paper_research"
title: "Nghiên cứu paper cho DataMate: kết luận và đối chiếu kiến trúc v2"
category: "research"
status: "active"
last_updated: "2026-11-14"
author: "Claude Code"
model: "anthropic/claude-opus-5-5"
role: "Researcher"
source_ref: "Gộp hai đợt nghiên cứu paper ngày 2026-11-14 (HF Papers, PapersWithCode, hội nghị) thành một tài liệu"
tags: [research, papers, table-qa, text-to-sql, abstention, architecture]
---

# Nghiên cứu paper cho DataMate: kết luận và đối chiếu kiến trúc v2

Tài liệu duy nhất cho phần nghiên cứu paper. Danh sách từng paper đã xem và kết luận nằm ở [08_paper_checklist.md](08_paper_checklist.md).

## 1. Kết luận

1. **Bài toán gần nhất đã có lời giải công khai là SemEval-2025 Task 8 (DataBench):** hỏi đáp trên bảng thật, đáp án có kiểu, có hạng mục riêng cho model < 9B. Các đội đứng đầu đều dùng một khuôn: tóm tắt bảng + vài dòng mẫu → LLM sinh code (pandas/SQL) → chạy → sửa theo thông báo lỗi → bỏ phiếu giữa nhiều ứng viên. Kiến trúc v2 đã có gần đủ, trừ bỏ phiếu.
2. **Thay đổi đáng làm nhất:** sinh nhiều ứng viên, chạy hết, **bỏ phiếu theo kết quả thực thi**, trả lời khi đa số > 1/2 đồng ý, ngược lại abstain. Ý này xuất hiện độc lập ở SIGMOD (DeepEye-SQL), ICLR workshop (ReFoRCE), SemEval (Samsung) và Snowflake (Query and Conquer). Không cần huấn luyện; có thể thay d3-mini và trả lại ~4,5B tham số.
3. **Cắt Phase 1** xuống loader tối thiểu: các hệ thống SemEval chỉ làm sạch tên cột, parse giá trị và lập bản tóm tắt bảng.
4. **Một LLM vừa suy luận vừa viết code** tốt hơn chuỗi nhiều agent với model nhỏ (ScottyPoseidon, hạng 1 nhóm ≤ 8B).
5. **Tiếng Việt:** không có phương pháp text-to-SQL/Table QA tiếng Việt cần áp dụng riêng; chỉ có ViText2SQL (dịch từ Spider, giấy phép chỉ nghiên cứu).

## 2. Phạm vi và ràng buộc

Ràng buộc dùng để xếp loại paper: còn 2 ngày; offline; tổng ≤ 15B tham số; không kịp huấn luyện; câu hỏi tiếng Việt nhiễu; sai bị −1, abstain 0. Paper phương pháp phải có số trên benchmark so với baseline mới được xét.

## 3. Cách tìm

| Nguồn | Cách dùng | Ghi chú |
|---|---|---|
| HF Papers ("Search any paper with AI") | API `/api/papers/search`, 37 truy vấn ngắn theo 9 bài toán con | Truy vấn tối đa 250 ký tự; tìm theo ngữ nghĩa nên câu dài nhiều ý cho kết quả chung chung |
| PapersWithCode (chat AI) | 2 lượt hỏi, lượt 2 lọc "chỉ paper có repo, inference-time, ≤ 15B" | Cần đăng nhập HF và cấp quyền OAuth |
| OpenReview (ICLR, NeurIPS, ICML, TMLR, workshop) | API `notes/search`, 13 truy vấn, chỉ giữ bài đã nhận | PDF và `/notes?id=` bị chặn bằng bot check |
| ACL Anthology (ACL, EMNLP, NAACL, Findings, SemEval) | Web search theo site, đọc PDF | Nguồn quan trọng nhất cho Table QA |
| PVLDB, SIGMOD, AAAI, WWW | Web search | Bài DB thường kèm code |
| Hội nghị Việt Nam (VLSP, RIVF, KSE, PACLIC) | Web search | Chỉ thấy ViText2SQL |
| DBLP, Semantic Scholar | — | DBLP chặn bot, Semantic Scholar lỗi 429 khi không có key |

Keyword theo bài toán con:

| Bài toán con | Keyword |
|---|---|
| Agent QA trên bảng bằng code | `table question answering agent python code execution`; `SemEval-2025 Task 8 DataBench`; `LLM agent data analysis spreadsheet pandas` |
| Text-to-SQL với model nhỏ | `text-to-SQL small open-source language model`; `text-to-SQL self-correction execution feedback` |
| Chọn ứng viên | `execution-based self-consistency text-to-SQL`; `SQL candidate selection` |
| Liên kết giá trị | `schema linking database value retrieval text-to-SQL` |
| Abstain | `text-to-SQL abstention unanswerable`; `TrustSQL penalty-based scoring` |
| Bảng tính lộn xộn | `spreadsheet table detection header LLM`; `messy table normalization LLM` |
| Luật nghiệp vụ | `domain knowledge evidence text-to-SQL` |
| Thời gian | `temporal expression relative date resolution` |
| Định dạng đầu ra | `constrained decoding JSON schema` |
| Tiếng Việt | `Vietnamese text-to-SQL`; `Vietnamese table question answering` |

## 4. Đối chiếu kiến trúc v2

Kiến trúc v2 ([03_architecture_v2_calendar_context_formatter.md](03_architecture_v2_calendar_context_formatter.md)): preprocess → DuckDB → semantic catalog; mỗi câu: chuẩn hóa → calendar resolver → retrieval → planner → DuckDB → evaluate → policy → formatter; lặp ≤ 3 khi SQL lỗi; d3-mini làm tín hiệu phụ.

| Thành phần v2 | Paper cho thấy | Đề xuất |
|---|---|---|
| Preprocess nhiều tầng (Phase 1: catalog, column role, relationship…) | Samsung, ScottyPoseidon chỉ làm sạch tên cột, parse giá trị, đưa tóm tắt bảng + dòng mẫu | **Cắt** còn: mọi sheet/CSV/SQLite → DuckDB giữ header gốc, gộp sheet tháng cùng header, dò dòng tiêu đề đơn giản, profile bảng |
| Semantic catalog | Samsung chọn cột bằng LLM (~95% recall); "Death of Schema Linking": schema nhỏ thì đưa hết | **Giữ, đơn giản hóa**: bảng + cột + kiểu + 3 giá trị mẫu; chỉ cắt khi vượt ngân sách token |
| Entity linking | CHESS tra giá trị trong DB theo keyword | **Bản nhẹ**: so khớp mờ trên giá trị không dấu, đưa top-k vào prompt |
| Calendar resolver tất định | XiYan-DateResolver tách đúng như vậy | **Giữ nguyên**, commit prototype vào `src/` |
| Planner một đường SQL, lặp khi lỗi | Mọi hệ thống mạnh: nhiều ứng viên + bỏ phiếu theo kết quả | **Thêm** N ứng viên (SQL, có thể thêm pandas), mỗi ứng viên có vòng sửa lỗi |
| Evaluate + d3-mini | DeepEye-SQL, ReFoRCE, Samsung: đồng thuận là tín hiệu tin cậy; ProbGate: log-prob | **Policy = tỷ lệ đồng thuận** (+ log-prob phụ), ngưỡng chọn trên holdout train; bỏ d3-mini nếu đủ |
| Rule cards | Evidence trong BIRD, SEED | **Giữ**, đọc `/data/rulebook.md` lúc chạy |
| Formatter guided_json | Constrained decoding đúng dạng, không đúng nội dung | LLM chỉ chọn `type`; code tính giá trị; formatter tất định |
| Thinking không giới hạn | Samsung: model reasoning nghĩ quá dài ở câu mơ hồ | **Đặt trần** token thinking |
| Nhiều agent | ScottyPoseidon: một LLM thống nhất tốt hơn | **Một prompt** sinh code |

## 5. Kế hoạch 2 ngày

**Ngày 1 — pipeline chạy hết trên train**

1. Loader tối thiểu → DuckDB.
2. Profile bảng + chỉ mục giá trị chuỗi không dấu.
3. Calendar resolver vào `src/`.
4. Một prompt: câu hỏi (raw + chuẩn hóa) + khoảng ngày + rule cards + profile + giá trị khớp → SQL; sửa lỗi ≤ 2 lần.
5. Formatter theo `type`; ghi `submission.jsonl` + log.
6. Chấm trên holdout train theo business.

**Ngày 2 — chính xác và abstain**

7. N ứng viên, bỏ phiếu theo kết quả thực thi.
8. Chọn ngưỡng đồng thuận (và log-prob) tối đa PA; dưới ngưỡng → abstain.
9. Few-shot từ các câu train chạy đúng, truy hồi theo độ tương tự.
10. Đo giây/câu, VRAM trên RTX 5090; khóa seed.

## 6. Rủi ro và giới hạn

- Mọi con số trong paper là tiếng Anh; phải đo lại trên holdout train.
- Bỏ phiếu chỉ hiệu quả khi các ứng viên đa dạng; nếu cùng hiểu sai một luật nghiệp vụ, đồng thuận cao vẫn sai. DPC (pandas đối chiếu SQL) giảm rủi ro này nhưng tốn thời gian.
- N ứng viên × vòng sửa lỗi làm tăng thời gian/câu.
- Một số paper ✅ chưa ghi đủ số benchmark (đánh dấu trong checklist).
- Một số paper ID trong [06_hf_skills_deep_research_update.md](06_hf_skills_deep_research_update.md) chưa được kiểm lại.

> [!INFO] **Agent Attribution**
> Nghiên cứu bởi **Claude Code (anthropic/claude-opus-5-5)** ngày 2026-11-14 qua HF Papers API, PapersWithCode chat, OpenReview API và web search (ACL Anthology, PVLDB, SIGMOD, AAAI, WWW). Chưa chạy thử phương pháp nào.
