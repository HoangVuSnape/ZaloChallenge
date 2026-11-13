---
id: "08_venue_paper_checklist"
title: "Nguồn paper uy tín và checklist paper đã kiểm (chọn / cân nhắc / loại)"
category: "research"
status: "active"
last_updated: "2026-11-14"
author: "Claude Code"
model: "anthropic/claude-opus-5-5"
role: "Researcher"
source_ref: "Yêu cầu của Tuấn: mở rộng tìm kiếm sang các hội nghị ML/AI uy tín, ghi checklist để không tìm lại"
tags: [research, papers, venues, checklist, table-qa, text-to-sql, abstention]
---

# Nguồn paper uy tín và checklist paper đã kiểm

Bổ sung cho [07_paper_survey_vs_architecture_v2.md](07_paper_survey_vs_architecture_v2.md). Mục đích: ghi lại **paper nào đã xem, kết luận gì, vì sao**, để lần sau không tìm lại.

Ràng buộc dùng để đánh giá: còn 2 ngày; offline; tổng ≤ 15B tham số; tiếng Việt; không huấn luyện kịp; điểm phạt −1 khi sai.

## 1. Nơi công bố uy tín cho lĩnh vực này

| Nhóm | Nơi | Cách tìm đã dùng | Ghi chú |
|---|---|---|---|
| NLP (quan trọng nhất cho Table QA / text-to-SQL) | **ACL, EMNLP, NAACL, EACL, COLING, Findings, SemEval** — tất cả trong [ACL Anthology](https://aclanthology.org) | Exa (`site` ACL Anthology) | SemEval-2025 Task 8 là bài toán gần nhất với DataMate |
| ML tổng quát | **NeurIPS** (cả Datasets & Benchmarks), **ICLR**, **ICML**, **TMLR**, **COLM** | API OpenReview `api2.openreview.net/notes/search?term=…` (13 truy vấn, chỉ giữ bài đã nhận) | Workshop (vd. TRL @ NeurIPS) kém uy tín hơn main track nhưng hay có bài thực dụng |
| Cơ sở dữ liệu (text-to-SQL thực chiến) | **PVLDB/VLDB**, **SIGMOD (PACMMOD)**, **ICDE** | Exa | Hay kèm code (VLDB có mục "Artifact Availability") |
| AI tổng quát / Web | **AAAI**, **IJCAI**, **WWW**, **KDD** | Exa | SheetBrain (AAAI 2026), SheetAgent (WWW 2025) |
| Việt Nam / Đông Nam Á | **VLSP**, **RIVF**, **KSE**, **PACLIC**, Findings của ACL/EMNLP có bài từ VinAI | Exa | Chỉ thấy text-to-SQL tiếng Việt dịch từ Spider |
| Tổng hợp (không phải nơi bình duyệt) | arXiv, HF Papers, PapersWithCode, Semantic Scholar, DBLP, OpenReview | HF Papers API, PwC chat | Bài chỉ có trên arXiv (CoRR) = **chưa bình duyệt**, cần thận trọng |

Giới hạn công cụ ghi lại để lần sau khỏi thử:

- HF Papers search: truy vấn tối đa **250 ký tự** (dài hơn → lỗi 400), mỗi truy vấn trả tối đa 120 kết quả. Tìm theo ngữ nghĩa: câu dài nhiều ý cho kết quả chung chung, nên tìm từng keyword ngắn.
- DBLP API: chặn bằng trang kiểm tra bot. Semantic Scholar API: lỗi 429 khi không có key. Không dùng được trong lần này.
- OpenReview API: dùng được không cần đăng nhập; trả cả bản ghi DBLP (CoRR, IJCNN…) lẫn bài nộp chưa quyết định, phải lọc theo trường `venue`.
- PapersWithCode chat: cần đăng nhập HF (OAuth "public profile"); hữu ích để lọc "chỉ paper có repo".

## 2. Checklist paper đã kiểm

Ký hiệu: `[x]` = đã kiểm. **✅ Học** = áp dụng trong 2 ngày. **🟡 Cân nhắc** = lấy ý tưởng nếu còn thời gian, hoặc để sau cuộc thi. **❌ Loại** = không cần xem lại.

### 2.1 Pipeline Table QA bằng sinh code (gần DataMate nhất)

- [x] ✅ **Samsung Research Poland @ SemEval-2025 Task 8** (ACL Anthology 2025, hạng 2/100) — [repo](https://github.com/SamsungLabs/semeval2025-task8). Tóm tắt bảng + dòng mẫu, đoán answer type riêng, sinh pandas **và** SQL (DuckDB), sửa lỗi theo thông báo lỗi, bỏ phiếu (> 1/2 thì kết luận). Model 32–70B nhưng toàn bộ là prompting.
- [x] ✅ **ScottyPoseidon @ SemEval-2025 Task 8** (hạng 1 nhóm model ≤ 8B). Một LLM vừa suy luận vừa viết code thắng chuỗi CoT nhiều agent; retry kèm mã lỗi; ít dòng mẫu.
- [x] ✅ **SemEval-2025 Task 8 overview** (ACL Anthology 2025). Model < 9B tụt rõ (tốt nhất 76,6%); list category khó nhất. Dùng để đặt kỳ vọng.
- [x] 🟡 **SheetBrain** (AAAI 2026 oral, Microsoft) — [repo](https://github.com/microsoft/SheetBrain). Understand → Execute (Python nhiều lượt) → Validate cho câu hỏi trên Excel, trả kèm `confidence_score`. Đúng dạng bài toán; bước Understanding dùng LLM đa phương thức, cần đọc code trước khi port.
- [x] 🟡 **NOAH** (SIGMOD 2026). Chỉ mục cây header cho bảng không quan hệ (header nhiều tầng, ô gộp). Hữu ích nếu dữ liệu private có bảng kiểu báo cáo; chưa thấy repo.
- [x] 🟡 **SMART** (ACL Findings 2026). Làm phẳng header nhiều tầng thành mô tả một tầng. Ý tưởng dùng được cho file có dòng tiêu đề; chưa thấy repo.
- [x] 🟡 **Dataground @ SemEval-2025 Task 8.** ORPO cho model ≤ 8B: dev 71% → 85%. Cần huấn luyện; để sau cuộc thi.
- [x] ❌ **ITUNLP @ SemEval-2025 Task 8.** Trùng ý ScottyPoseidon, xếp hạng thấp hơn.
- [x] ❌ **AILS-NTUA @ SemEval-2025 Task 8.** Hạng 1 nhưng ở nhóm model đóng; không thấy repo.
- [x] ❌ **SheetAgent** (WWW 2025) — [repo](https://github.com/cybisolated/sheetagent). Thiên về **thao tác** bảng tính (ghi sheet mới), cần Milvus và API OpenAI.
- [x] ❌ **DataFrame QA** (2401.15463). Chỉ đưa tên cột, không đưa giá trị; DataMate cần giá trị để liên kết entity.
- [x] ❌ **PyBench, SpreadsheetBench (NeurIPS 2024 D&B), Sheetpedia (NeurIPS 2025 D&B), SpreadsheetArena, TableBench, RealHiTBench, TableEval, MultiTabQA.** Benchmark/corpus, không phải phương pháp.
- [x] ❌ **Spreadsheet-RL, Sheet-Raptor, CABINET (ICLR 2024), TableGPT2, TableLLM, Table-LLaVA.** Cần huấn luyện, hoặc model riêng ngoài ngân sách.
- [x] ❌ **Chain-of-Table, Tree-of-Table, GraphOTTER (COLING 2025), Interpretable LLM-based TQA (TMLR).** Thiết kế cho bảng web nhỏ (WikiTQ/TabFact), nhiều lượt LLM; chậm và không hơn sinh code trên bảng lớn.

### 2.2 Text-to-SQL: sinh, sửa lỗi, chọn ứng viên

- [x] ✅ **Query and Conquer: Execution-Guided SQL Generation** (2503.24364, Snowflake). Self-consistency theo kết quả thực thi (MBR); Qwen2.5-Coder-7B tăng gần 10 điểm. Thuật toán ngắn, tự viết được.
- [x] ✅ **ReFoRCE** (ICLR 2025 VerifAI workshop, Spider 2.0 SOTA) — [repo](https://github.com/hao-ai-lab/ReFoRCE). Bỏ phiếu đa số, **hoãn ca mơ hồ**, khám phá cột bằng truy vấn thử, ép format đáp án.
- [x] 🟡 **DeepEye-SQL** (SIGMOD 2026) — [repo](https://github.com/HKUSTDial/DeepEye-SQL). Sinh N phiên bản SQL, kiểm cú pháp/logic trước khi chạy, **chọn theo độ tin cậy từ đồng thuận thực thi** có cổng chấp nhận. Không fine-tune, nhưng dùng model MoE ~30B (vượt 15B); chỉ lấy ý tưởng cổng chấp nhận.
- [x] 🟡 **DPC: Dual-Paradigm Consistency** (ACL 2026 Main) — [repo](https://github.com/HKUSTDial/DPC). Kiểm chéo SQL bằng lời giải pandas trên DB nhỏ tự sinh. +2,2 điểm; tốn thêm lượt gọi LLM.
- [x] 🟡 **MAGIC** (AAAI 2025) — [repo](https://github.com/microsoft/synqo). Tự sinh "hướng dẫn sửa lỗi" từ các lỗi trên tập train rồi đưa vào prompt. Hợp với việc chạy trên train DataMate; làm được nếu còn nửa ngày.
- [x] 🟡 **MaP-SQL** (2609.00834) — [repo](https://github.com/ldilab/MAP-SQL). Chọn ứng viên bằng "memory" rút từ train, không fine-tune. Tương tự kho few-shot đúng từ train.
- [x] 🟡 **The Death of Schema Linking?** (TRL @ NeurIPS 2024 oral). Với model đủ tốt, đưa **toàn bộ schema** tốt hơn cắt schema. Schema mỗi business DataMate nhỏ → ủng hộ không cắt schema.
- [x] 🟡 **CHASE-SQL** (ICLR 2025). Nhiều đường sinh + bộ chọn; bộ chọn cần fine-tune. Chỉ lấy ý tưởng đa dạng hóa đường sinh.
- [x] ❌ **MSc-SQL** (NAACL 2025) — [repo](https://github.com/layer6ai-labs/msc-sql). Bộ critique nhiều mẫu là model fine-tune riêng; tổng nhiều checkpoint vượt ngân sách.
- [x] ❌ **CSC-SQL, SLM-SQL, ReEx-SQL (ACL 2026), SQL-o1, Alpha-SQL, Reasoning-SQL, TRUST-SQL (RL), ReToolSQL, SQL-Trail, R³-SQL, EXPO-SQL, OpenSQL (PVLDB 2026), OmniSQL, CodeS, DTS-SQL, FINER-SQL.** Cần SFT/RL, hoặc model chuyên SQL tiếng Anh.
- [x] ❌ **XiYan-SQL (khung đầy đủ), SHARE, SQLFixAgent, MAC-SQL, DIN-SQL, MAG-SQL, SelECT-SQL, PET-SQL, SAFE-SQL, DAC (EMNLP Findings 2025), Reflect-SQL.** Nhiều agent/nhiều lượt; ý chính (sửa lỗi theo thực thi) đã có trong ReFoRCE và Samsung.
- [x] ❌ **NL2SQLBench (PVLDB 2026), SiriusBI (PVLDB 2025), DataLab.** Benchmark hoặc nền tảng BI doanh nghiệp, không phải kỹ thuật port được.

### 2.3 Liên kết giá trị / schema linking

- [x] ✅ **CHESS** — [repo](https://github.com/ShayanTalaei/CHESS). LLM tách keyword → tra giá trị trong DB (LSH + độ giống chuỗi). Dùng bản nhẹ: so khớp mờ trên giá trị không dấu.
- [x] 🟡 **ViText2SQL** (EMNLP Findings 2020, VinAI) — [repo](https://github.com/VinAIResearch/ViText2SQL). Text-to-SQL tiếng Việt dịch từ Spider; phát hiện: **NPMI giúp liên kết giá trị ô với cột**, tách từ tiếng Việt có ích. Giấy phép **chỉ nghiên cứu, cấm phân phối** → không đưa dữ liệu vào image; chỉ học ý tưởng.
- [x] ❌ **XRICL** (EMNLP Findings 2022). Truy hồi ví dụ tiếng Anh cho câu hỏi tiếng Việt với Codex; thời LLM cũ.
- [x] ❌ **MultiSpider (AAAI 2023), IndicDB, Ar-Spider.** Benchmark đa ngữ; chỉ cho biết non-English tụt khoảng 6 điểm.
- [x] ❌ **LinkAlign, AutoLink, BiSchemaLink (EACL Findings 2026), RSL-SQL, CRUSH4SQL, Extractive Schema Linking, MDB-Link.** Cho DB lớn hàng nghìn cột; DataMate mỗi business vài bảng.
- [x] ❌ **"Vietnamese Text-to-SQL with LLMs: A Comprehensive Approach"** (OpenReview 2024). Không rõ venue nhận; few-shot + CoT + cắt schema trên ViText2SQL, không có gì mới so với trên.

### 2.4 Abstain / độ tin cậy dưới điểm phạt

- [x] ✅ **TrustSQL** (benchmark, penalty-based scoring) — [repo](https://github.com/glee4810/TrustSQL). Đúng cách chấm của cuộc thi; dùng để thiết kế đánh giá: đo PA với nhiều mức phạt trên holdout train.
- [x] ✅ **ProbGate @ EHRSQL 2024** (ClinicalNLP @ NAACL 2024) — [repo](https://github.com/venzino-han/probgate_ehrsql). Lọc theo log-prob token SQL; phần lọc chạy ngay với vLLM `logprobs`.
- [x] 🟡 **Reliable Text-to-SQL with Adaptive Abstention (RTS)** (SIGMOD 2025). Bộ dò "branching point" trên hidden state + conformal prediction ở bước schema linking. Có đảm bảo thống kê, nhưng cần huấn luyện classifier trên hidden state và có người trong vòng lặp (bị cấm). Chỉ lấy ý: abstain sớm khi không chắc bảng/cột.
- [x] 🟡 **PRACTIQ** (NAACL 2025). Phân loại câu mơ hồ / không trả lời được; dùng làm danh mục loại câu `unanswerable`. Không có repo.
- [x] 🟡 **Know What I don't Know** (ACL Findings 2023), **Query Carefully** (2512.21345). Few-shot có cả ví dụ không trả lời được giúp phát hiện. Áp dụng được ngay bằng prompt với ~70 câu `unanswerable` trong train.
- [x] ❌ **LatentRefusal, Answering the Unanswerable Is to Err Knowingly, I-CALM, conformal abstention (CoRR).** Chưa bình duyệt hoặc cần huấn luyện probe.
- [x] ❌ **Selective prediction tổng quát (MASH ICML 2026, Selective Omniprediction NeurIPS 2025, APRICOT, LACIE…).** Lý thuyết hoặc cần fine-tune; đồng thuận thực thi đơn giản hơn.

### 2.5 Thời gian, luật nghiệp vụ, định dạng

- [x] ✅ **XiYan-DateResolver** — [repo](https://github.com/XGenerationLab/XiYan-DateResolver). Xác nhận thiết kế: trích biểu thức thời gian → script tất định tính ngày. Không dùng model (7B, tiếng Trung).
- [x] ✅ **JSONSchemaBench** ([repo](https://github.com/guidance-ai/jsonschemabench)) + **Constrained decoding ở model nhỏ** (2609.23742). Ép schema sửa lỗi dạng, không sửa lỗi nội dung → formatter tất định, LLM chỉ chọn `type`.
- [x] 🟡 **Draft-Conditioned Constrained Decoding** (ICML 2026). Ép grammar ngay từ đầu làm giảm chất lượng; cho model nháp tự do rồi mới ép. Khớp với cách: suy luận tự do → code → formatter.
- [x] 🟡 **SEED** (ICDEW 2025). Tự sinh "evidence" (kiến thức miền) cho text-to-SQL. Tương ứng rule cards từ rulebook + README business.
- [x] ❌ **Discourse-Aware ICL for Temporal Normalization** (NAACL 2024). Cho văn bản dài; resolver tất định của nhóm đã đủ.
- [x] ❌ **Knowledge-to-SQL, Knowledge Base Construction (ACL Findings 2025), BookSQL, FINCH, Agent Bain vs Agent McKinsey.** Cần huấn luyện hoặc chỉ là benchmark miền.

## 3. Kết luận sau khi mở rộng

Các hội nghị lớn **không thay đổi** đề xuất của tài liệu 07, mà củng cố nó:

1. **Bỏ phiếu theo kết quả thực thi + cổng chấp nhận** xuất hiện độc lập ở SIGMOD (DeepEye-SQL), ICLR workshop (ReFoRCE), SemEval (Samsung), Snowflake (Query and Conquer). Đây là ưu tiên số 1.
2. **Abstain dưới điểm phạt:** dùng đồng thuận làm tín hiệu chính, log-prob (ProbGate) làm phụ, few-shot có ví dụ `unanswerable` (Know What I don't Know). Chọn ngưỡng theo thước đo kiểu TrustSQL trên holdout train.
3. **Bảng tính lộn xộn:** SMART/NOAH (header nhiều tầng) và SheetBrain (Excel QA có bước validate) là ứng viên tốt nhất cho bước tiếp theo, nhưng không cần cho bản nộp đầu.
4. **Tiếng Việt:** chỉ có ViText2SQL (dịch từ Spider, giấy phép nghiên cứu). Không có phương pháp tiếng Việt nào cần áp dụng riêng.

## 4. Chưa kiểm (nếu cần, tìm tiếp từ đây)

- Code của NOAH, SMART, SEED, PRACTIQ: chưa thấy repo.
- KDD 2025–2026 và COLM 2025–2026: chưa tìm riêng.
- VLSP 2025–2026 có shared task nào về Table QA không: chưa thấy.

> [!INFO] **Agent Attribution**
> Nghiên cứu bởi **Claude Code (anthropic/claude-opus-5-5)** ngày 2026-11-14 qua OpenReview API, HF Papers API, PapersWithCode chat và Exa (ACL Anthology, PVLDB, SIGMOD, AAAI, WWW). Chưa chạy thử phương pháp nào.
