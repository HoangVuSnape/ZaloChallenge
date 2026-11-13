---
id: "07_paper_survey_vs_architecture_v2"
title: "Khảo sát paper có code cho Table QA và đề xuất điều chỉnh kiến trúc v2 (còn 2 ngày)"
category: "research"
status: "draft"
last_updated: "2026-11-14"
author: "Claude Code"
model: "anthropic/claude-opus-5-5"
role: "Researcher"
source_ref: "Yêu cầu của Tuấn: tìm paper uy tín có code, effort thấp, đối chiếu với kiến trúc đã lên kế hoạch"
tags: [research, papers, table-qa, text-to-sql, abstention, architecture]
---

# Khảo sát paper có code cho Table QA và đề xuất điều chỉnh kiến trúc v2

## 1. Kết luận nhanh

1. **Bài toán gần nhất đã có lời giải công khai là SemEval-2025 Task 8 (DataBench):** hỏi đáp trên bảng thật, đáp án có kiểu (boolean, category, number, list), có hạng mục riêng cho model mở < 9B. Hệ thống thắng ở cả hạng mục nhỏ lẫn hạng mục chung đều dùng cùng một khuôn: **tóm tắt bảng + vài dòng mẫu → LLM sinh code (pandas/SQL) → chạy → sửa lỗi theo thông báo lỗi → bỏ phiếu giữa nhiều ứng viên**. Kiến trúc v2 đã có phần lớn khuôn này, trừ phần bỏ phiếu.
2. **Thay đổi đáng làm nhất trong 2 ngày:** sinh nhiều ứng viên (SQL và pandas), chạy hết, **bỏ phiếu theo kết quả thực thi**; trả lời khi đa số > 1/2 đồng ý, ngược lại abstain. Cách này vừa tăng độ chính xác (Query and Conquer, ReFoRCE, Samsung), vừa là bộ abstain không cần huấn luyện, khớp trực tiếp luật P(đúng) > 0,5. Nó có thể thay d3-mini và giải phóng ~4,5B tham số.
3. **Phase 1 cần cắt mạnh.** Spec Phase 1 (91 KB, 20 ticket) chưa có code chạy được. Các hệ thống SemEval chỉ dùng tiền xử lý tối thiểu (làm sạch tên cột, parse giá trị, bản tóm tắt bảng). Với 2 ngày, chỉ nên làm phần loader + DuckDB + profile bảng + tìm giá trị (entity) bằng so khớp mờ không dấu.
4. **Đừng tách thành nhiều agent cho model nhỏ.** ScottyPoseidon (hạng 1 nhóm model nhỏ) đo được rằng một LLM vừa suy luận vừa viết code tốt hơn chuỗi "LLM lập kế hoạch → LLM khác viết code", vì lỗi lan truyền qua các bước.

## 2. Cách tìm

- **HF Papers** (`huggingface.co/papers`, tìm kiếm ngữ nghĩa qua `/api/papers/search`): 37 truy vấn chia theo 9 bài toán con (bảng dưới).
- **PapersWithCode** (`paperswithcode.co`, ô chat AI, đăng nhập bằng HF): 2 lượt hỏi; lượt 2 yêu cầu chỉ liệt kê paper có repo GitHub, làm được bằng prompting/inference, dùng được với model ≤ 15B.
- **Exa**: đọc toàn văn bài tổng kết SemEval-2025 Task 8, ScottyPoseidon, Samsung Research Poland, TrustSQL, Query and Conquer; README repo ReFoRCE, XiYan-DateResolver, ProbGate, DPC.

### Bộ keyword đã dùng (tái sử dụng được)

| Bài toán con | Keyword |
|---|---|
| Agent QA trên bảng bằng code | `table question answering agent python code execution`; `LLM agent data analysis spreadsheet pandas`; `SemEval-2025 Task 8 DataBench question answering tabular data`; `program of thought table reasoning small language model` |
| Text-to-SQL với model nhỏ | `text-to-SQL small open-source model execution feedback self-correction`; `OmniSQL synthesizing text-to-SQL data`; `MAC-SQL`, `DIN-SQL`, `CHESS`, `XiYan-SQL`, `ReFoRCE` |
| Bảng tính lộn xộn | `spreadsheet table detection header LLM encoding`; `messy table normalization cleaning LLM`; `multi-table question answering real-world messy spreadsheets` |
| Liên kết giá trị / entity | `schema linking database value retrieval text-to-SQL`; `entity linking question to table cell values` |
| Chọn ứng viên | `self-consistency execution-based voting SQL candidates selection` |
| Abstain | `text-to-SQL abstention unanswerable ambiguous questions`; `TrustSQL penalty-based scoring`; `selective prediction calibration confidence LLM abstain` |
| Luật nghiệp vụ | `domain knowledge business rules evidence text-to-SQL`; `semantic layer metrics LLM analytics` |
| Thời gian tương đối | `temporal expression relative date resolution text-to-SQL` |
| Định dạng đầu ra | `structured output constrained decoding JSON schema LLM accuracy` |
| Tiếng Việt / nhiễu | `Vietnamese text-to-SQL`; `Vietnamese table question answering`; `code-switching noisy user query normalization text-to-SQL robustness` |

Phương pháp text-to-SQL tiếng Việt duy nhất có dữ liệu công khai là ViText2SQL (EMNLP Findings 2020, dịch từ Spider, giấy phép chỉ nghiên cứu); xem [08_venue_paper_checklist.md](08_venue_paper_checklist.md). Phần tiếng Việt vẫn phải dựa vào model đa ngữ và tiền xử lý câu hỏi của nhóm.

## 3. Paper có code, xếp theo giá trị cho DataMate

Effort: **T** = vài giờ, **TB** = khoảng 1 ngày, **C** = cần huấn luyện hoặc hạ tầng lớn, không kịp.

| # | Paper | Repo | Ý tưởng dùng được | Effort |
|---|---|---|---|---|
| 1 | Samsung Research Poland @ SemEval-2025 Task 8 (hạng 2/100, 86,21%) | [SamsungLabs/semeval2025-task8](https://github.com/SamsungLabs/semeval2025-task8) | Bản tóm tắt bảng (kiểu cột, rỗng, min/max/mean, giá trị hay gặp) + 20 dòng mẫu; chọn cột cần thiết; dự đoán **answer type** riêng; sinh pandas **và** SQL (DuckDB); vòng sửa lỗi theo thông báo lỗi; **bỏ phiếu, kết luận nếu > 1/2 đồng ý**; giới hạn token thinking | T–TB |
| 2 | ScottyPoseidon @ SemEval-2025 Task 8 (hạng 1 nhóm model ≤ 8B, 73,18%) | link GitHub trong paper | Một LLM vừa suy luận vừa viết code thắng chuỗi CoT nhiều agent; đưa rất ít dòng vào prompt; retry kèm mã lỗi | T |
| 3 | Query and Conquer: Execution-Guided SQL Generation (Snowflake, 2503.24364) | không có repo; thuật toán ngắn | Self-consistency theo **kết quả thực thi** (MBR): chọn ứng viên có kết quả giống nhiều ứng viên khác nhất. Qwen2.5-Coder-7B tăng gần 10 điểm, ngang o1 | T |
| 4 | ReFoRCE (Spider 2.0 SOTA) | [hao-ai-lab/ReFoRCE](https://github.com/hao-ai-lab/ReFoRCE) | Nén thông tin DB; **format restriction** (ép dạng đáp án); bỏ phiếu đa số, **hoãn ca mơ hồ** rồi cho khám phá cột thêm (truy vấn thử `SELECT DISTINCT … LIMIT`) | T (ý tưởng), TB (port) |
| 5 | CHESS | [ShayanTalaei/CHESS](https://github.com/ShayanTalaei/CHESS) | Information retriever: LLM tách keyword → tra **giá trị trong DB** (LSH + độ tương tự chuỗi) → đưa giá trị khớp vào prompt; cắt schema theo câu hỏi | TB (ý tưởng đơn giản hóa: T) |
| 6 | DPC: Dual-Paradigm Consistency (ACL 2026) | [HKUSTDial/DPC](https://github.com/HKUSTDial/DPC) | Kiểm chéo SQL bằng lời giải pandas; khác biệt giữa hai "ngôn ngữ" bắt được lỗi mà bỏ phiếu cùng dạng bỏ sót | TB |
| 7 | ProbGate @ EHRSQL 2024 | [venzino-han/probgate_ehrsql](https://github.com/venzino-han/probgate_ehrsql) | Lọc câu trả lời theo log-prob token của SQL; ngưỡng chọn trên tập dev. Phần lọc dùng được ngay với vLLM (`logprobs`) | T |
| 8 | TrustSQL (penalty-based scoring) | [glee4810/TrustSQL](https://github.com/glee4810/TrustSQL) | Thước đo đúng như cuộc thi (sai bị phạt); kết luận: điểm cao dưới phạt nặng đòi hỏi bộ phát hiện câu không khả thi + phát hiện lỗi SQL | T (dùng để đánh giá) |
| 9 | XiYan-DateResolver | [XGenerationLab/XiYan-DateResolver](https://github.com/XGenerationLab/XiYan-DateResolver) | Tách hai bước: LLM chỉ trích **biểu thức thời gian chuẩn hóa** (vd. `上周星期3`), script tất định tính ra ngày. Xác nhận thiết kế calendar resolver của v2. Model 7B tiếng Trung, không dùng trực tiếp | T (ý tưởng) |
| 10 | Generating Structured Outputs (JSONSchemaBench) + 2609.23742 | [guidance-ai/jsonschemabench](https://github.com/guidance-ai/jsonschemabench) | Constrained decoding loại bỏ hết lỗi cấu trúc nhưng **không** sửa lỗi nội dung; nên để code tính giá trị, chỉ ép dạng ở bước cuối | T |
| 11 | SpreadsheetLLM (Microsoft) | PwC liệt kê `microsoft/SpreadsheetLLM` (chưa kiểm repo) | Mã hóa bảng tính gọn cho LLM; dùng cho dò header/vùng bảng nếu cần | TB |
| 12 | Dataground @ SemEval-2025 Task 8 | không thấy repo | ORPO trên model ≤ 8B, code của GPT-4o làm "chosen": dev 71% → 85% | C (không kịp 2 ngày) |
| 13 | OmniSQL, CSC-SQL, SLM-SQL, ReEx-SQL, TRUST-SQL | có repo | Đều cần SFT/RL hoặc model tiếng Anh chuyên SQL | C |

Bài tổng kết SemEval-2025 Task 8 xác nhận: phần lớn đội thành công dùng LLM sinh code với few-shot; model mở lớn ngang model đóng; model < 9B tụt sau rõ rệt (đội nhỏ tốt nhất 76,63%, chỉ 3 đội khác vượt 60%). Câu hỏi dạng **list category** khó nhất, **boolean** dễ nhất.

## 4. Đối chiếu với kiến trúc v2

Kiến trúc v2 ([03_architecture_v2_calendar_context_formatter.md](03_architecture_v2_calendar_context_formatter.md)): preprocess → validate → DuckDB → semantic catalog; mỗi câu: chuẩn hóa → calendar resolver → retrieval (catalog, rule cards, entity) → planner → DuckDB → evaluate → policy → formatter; lặp ≤ 3 khi SQL lỗi/rỗng; d3-mini làm tín hiệu phụ.

| Thành phần v2 | Paper nói gì | Đề xuất |
|---|---|---|
| Preprocess nhiều tầng (Phase 1: catalog, candidate table, column role, relationship…) | Samsung/ScottyPoseidon chỉ làm sạch tên cột, parse giá trị, rồi đưa **tóm tắt bảng + dòng mẫu** vào prompt | **Cắt.** Giữ: đọc mọi sheet/CSV/SQLite → bảng DuckDB giữ header gốc; gộp sheet theo tháng nếu cùng header; dò dòng tiêu đề đơn giản. Thay column role/relationship bằng bản profile bảng kiểu Samsung §3.4. Phần còn lại của spec để sau cuộc thi |
| Semantic catalog | Samsung: chọn cột cần thiết bằng LLM (~95% recall); CHESS cắt schema | Giữ, đơn giản hóa thành "danh sách bảng + cột + kiểu + 3 giá trị mẫu"; nếu > ngân sách token, cho LLM chọn bảng/cột trước |
| Entity linking (ticket 11, 19) | CHESS: tra giá trị trong DB theo keyword | Làm bản nhẹ: chỉ mục `DISTINCT` các cột chuỗi, so khớp mờ trên chuỗi **không dấu, lowercase** (rapidfuzz), đưa top-k giá trị khớp vào prompt. Không cần LSH với dữ liệu ≤ 300k dòng |
| Calendar resolver (tất định, tính trước khi sinh SQL) | XiYan-DateResolver dùng đúng cách tách này | **Giữ nguyên.** Đã có prototype 12 ca đúng. Ưu tiên commit vào `src/` |
| Planner một đường SQL, lặp ≤ 3 khi lỗi | Retry theo lỗi là chuẩn chung; nhưng cả 4 nguồn đều cho thấy **nhiều ứng viên + bỏ phiếu theo kết quả** là bước tăng lớn nhất | **Thêm** N ứng viên (vd. 3 SQL + 2 pandas, hoặc 5 SQL với nhiệt độ > 0 và seed cố định), mỗi ứng viên có vòng sửa lỗi riêng, rồi bỏ phiếu theo kết quả đã chuẩn hóa |
| Evaluate (luật cứng) + d3-mini làm tín hiệu phụ | TrustSQL, ReFoRCE, Samsung: đồng thuận giữa ứng viên là tín hiệu tin cậy rẻ; ProbGate: log-prob | **Policy = tỷ lệ đồng thuận** (+ log-prob trung bình làm tín hiệu phụ). Chọn ngưỡng trên train holdout để tối đa PA. Bỏ d3-mini nếu đồng thuận đủ tốt → còn ~5B tham số cho model chính lớn hơn hoặc nhiều mẫu hơn |
| Rule cards từ rulebook | BIRD "evidence", Knowledge-to-SQL: đưa kiến thức miền dạng văn bản vào prompt | Giữ. Mỗi split đọc `/data/rulebook.md` lúc chạy |
| Formatter (guided_json, gọi lại ≤ 2 lần) | Constrained decoding đúng dạng nhưng không đúng nội dung; Samsung dự đoán answer type riêng (98% với voting) | LLM **không** viết JSON đáp án cuối. Dự đoán `type` một lần (ép `guided_choice`), code tính giá trị, formatter tất định làm tròn/đổi phần trăm/chuỗi |
| Qwen3.5-9B thinking | Samsung: model reasoning nghĩ quá dài ở câu mơ hồ → giới hạn token thinking | Đặt trần token thinking (vd. 2–4k) để giữ ~40 s/câu |
| Nhiều agent chuyên trách | ScottyPoseidon: một LLM thống nhất tốt hơn chuỗi agent | Giữ một prompt sinh code duy nhất (kèm suy luận); chỉ tách bước type và chọn cột nếu đo thấy lợi |

## 5. Kế hoạch 2 ngày đề xuất

**Ngày 1 — pipeline chạy được end-to-end trên train**

1. Loader tối thiểu → DuckDB (mọi sheet, CSV, SQLite; header gốc; gộp sheet tháng cùng header).
2. Profile bảng (kiểu, rỗng, min/max, top giá trị, 3 dòng mẫu) + chỉ mục giá trị chuỗi không dấu.
3. Calendar resolver từ prototype → `src/`.
4. Prompt duy nhất: câu hỏi (raw + chuẩn hóa) + khoảng ngày đã tính + rule cards + profile + giá trị khớp → **một** truy vấn SQL; vòng sửa lỗi ≤ 2.
5. Formatter tất định theo `type`; ghi `submission.jsonl` + log từng câu.
6. Chấm trên holdout train theo business (script so khớp theo `Evaluation.md`).

**Ngày 2 — độ chính xác và abstain**

7. Sinh N ứng viên (thêm pandas nếu còn thời gian), bỏ phiếu theo kết quả thực thi.
8. Chọn ngưỡng đồng thuận (và log-prob) tối đa PA trên holdout; dưới ngưỡng → abstain.
9. Few-shot: lấy các câu train chạy **đúng** làm kho ví dụ, truy hồi top-k theo độ tương tự câu hỏi (tinh thần MaP-SQL, không huấn luyện).
10. Đo giây/câu, VRAM trên RTX 5090; khóa seed, cố định tham số trong `predict.sh`.

## 6. Rủi ro và giới hạn

- **Không có bằng chứng tiếng Việt:** mọi con số trong paper là tiếng Anh. Lợi ích phải đo lại trên train holdout.
- **Bỏ phiếu cần đa dạng thật:** nếu các mẫu cùng sai một kiểu (vd. hiểu sai luật huỷ đơn), đồng thuận cao vẫn sai. DPC (pandas đối chiếu SQL) giảm rủi ro này nhưng tốn thêm thời gian.
- **Thời gian:** N ứng viên × vòng sửa lỗi tăng thời gian/câu; vLLM batch theo prefix chung giúp giảm, nhưng phải đo.
- **Chưa kiểm:** repo `microsoft/SpreadsheetLLM` (PwC liệt kê); link GitHub của ScottyPoseidon (paper ghi có, chưa mở). Con số trong bảng 3 lấy từ abstract/bài tổng kết, chưa tái lập.
- Một số paper ID trong [06_hf_skills_deep_research_update.md](06_hf_skills_deep_research_update.md) (vd. `2610.12274`, `2607.23340`, `2601.04711`) không được kiểm lại trong lần này.

## 7. Nguồn

1. SemEval-2025 Task 8 overview — https://aclanthology.org/2025.semeval-1.324/
2. ScottyPoseidon — https://aclanthology.org/2025.semeval-1.285/
3. Samsung Research Poland — https://aclanthology.org/2025.semeval-1.163/ ; https://github.com/SamsungLabs/semeval2025-task8
4. Dataground — https://aclanthology.org/2025.semeval-1.173/
5. Query and Conquer — https://arxiv.org/abs/2503.24364
6. ReFoRCE — https://arxiv.org/abs/2502.00675 ; https://github.com/hao-ai-lab/ReFoRCE
7. CHESS — https://arxiv.org/abs/2405.16755 ; https://github.com/ShayanTalaei/CHESS
8. DPC — https://arxiv.org/abs/2604.15163 ; https://github.com/HKUSTDial/DPC
9. ProbGate — https://arxiv.org/abs/2404.16659 ; https://github.com/venzino-han/probgate_ehrsql
10. TrustSQL — https://arxiv.org/abs/2403.15879 ; https://github.com/glee4810/TrustSQL
11. XiYan-SQL / DateResolver — https://arxiv.org/abs/2411.08599 ; https://github.com/XGenerationLab/XiYan-DateResolver
12. JSONSchemaBench — https://arxiv.org/abs/2501.10868 ; 2609.23742 (constrained decoding ở model nhỏ)
13. MaP-SQL (listwise selection bằng memory) — https://arxiv.org/abs/2609.00834 ; https://github.com/ldilab/MAP-SQL
14. PapersWithCode chat (2 lượt hỏi, 2026-11-14) và HF Papers search API

> [!INFO] **Agent Attribution**
> Nghiên cứu bởi **Claude Code (anthropic/claude-opus-5-5)** ngày 2026-11-14, dùng HF Papers search, PapersWithCode AI chat và Exa. Chưa chạy thử nghiệm nào; mọi đề xuất cần đo trên train holdout trước khi chốt.
