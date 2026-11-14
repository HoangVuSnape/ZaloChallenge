---
id: "08_paper_checklist"
title: "Checklist paper đã xem"
category: "research"
status: "active"
last_updated: "2026-11-14"
author: "Claude Code"
model: "anthropic/claude-opus-5-5"
role: "Researcher"
source_ref: "Danh sách paper từ 07_paper_research.md, xếp theo kết luận"
tags: [research, papers, checklist]
---

# Checklist paper đã xem

Phân tích và đề xuất: [07_paper_research.md](07_paper_research.md). File này chỉ để **tra nhanh**: paper nào đã xem, dùng hay không, vì sao. Trước khi tìm paper mới, tra ở đây (hoặc chạy `paper-scout` với `--ledger docs/research/08_paper_checklist.md`).

- `[x]` đã xem · `[ ]` chưa xem, còn phải kiểm.
- Effort: **S** vài giờ · **M** ~1 ngày · **L** cần huấn luyện/hạ tầng.
- Kết quả: benchmark · thước đo · phương pháp vs baseline. "số: chưa ghi" = paper có bảng kết quả nhưng chưa chép lại.
- **Lưu ý khi đọc cột "Lấy":** các số là trên benchmark bảng sạch (DataBench, BIRD, Spider…). Pipeline thật của team dùng metric query + gold (ADR 0004), nên "Lấy" chỉ còn là ý để đối chiếu hoặc làm đặc trưng calibrator, không phải đường trả lời. Xem mục 8 của [07](07_paper_research.md).

## ✅ Dùng (8 + 1 bằng chứng)

- [x] **Samsung Research @ SemEval-2025 T8** · ACL Anthology 2025 · [repo](https://github.com/SamsungLabs/semeval2025-task8) — Lấy: tóm tắt bảng, đoán `type` riêng, pandas + SQL, sửa lỗi, bỏ phiếu > 1/2. Kết quả: DataBench · accuracy 86,21% (hạng 2/100), baseline 26%. Effort S–M.
- [x] **ScottyPoseidon @ SemEval-2025 T8** · ACL Anthology 2025 — Lấy: một LLM vừa suy luận vừa viết code, retry kèm lỗi. Kết quả: DataBench · 73,18%, hạng 1 nhóm ≤ 8B (baseline 26%). Effort S.
- [x] **Query and Conquer** · 2503.24364 (Snowflake) — Lấy: bỏ phiếu theo kết quả thực thi (MBR). Kết quả: Qwen2.5-Coder-7B tăng gần 10 điểm, ngang o1 (benchmark: chưa ghi). Effort S.
- [x] **ReFoRCE** · ICLR 2025 VerifAI workshop · [repo](https://github.com/hao-ai-lab/ReFoRCE) — Lấy: bỏ phiếu đa số, hoãn ca mơ hồ, khám phá cột bằng truy vấn thử. Kết quả: Spider 2.0-Snow 35,83 / Lite 36,56; SOTA trước đó ~20. Effort S–M.
- [x] **CHESS** · 2405.16755 · [repo](https://github.com/ShayanTalaei/CHESS) — Lấy: tách keyword → tra giá trị trong DB → đưa vào prompt. Kết quả: BIRD SOTA lúc công bố (số: chưa ghi). Effort S (bản nhẹ).
- [x] **TrustSQL** · 2403.15879 · [repo](https://github.com/glee4810/TrustSQL) — Lấy: cách chấm có phạt để chọn ngưỡng abstain. Kết quả: benchmark, cung cấp số baseline có phạt (số: chưa ghi). Effort S.
- [x] **ProbGate @ EHRSQL 2024** · ClinicalNLP @ NAACL 2024 · [repo](https://github.com/venzino-han/probgate_ehrsql) — Lấy: lọc theo log-prob token SQL. Kết quả: EHRSQL 2024 (số: chưa ghi). Effort S.
- [x] **XiYan-DateResolver** · [repo](https://github.com/XGenerationLab/XiYan-DateResolver) — Lấy: trích biểu thức thời gian → script tất định tính ngày (xác nhận thiết kế, không dùng model). Kết quả: > 95% trên > 100 biểu thức (tự báo cáo, tiếng Trung). Effort S.
- [x] 📎 **JSONSchemaBench** · 2501.10868 · [repo](https://github.com/guidance-ai/jsonschemabench) + **Constrained decoding ở model nhỏ** · 2609.23742 — Bằng chứng: ép schema đưa độ hợp lệ từ 78,6–92,9% lên 100% nhưng không sửa lỗi nội dung → formatter tất định.

## 🟡 Cân nhắc (16)

| Paper | Nơi đăng | Ý tưởng | Vì sao chưa |
|---|---|---|---|
| DeepEye-SQL · [repo](https://github.com/HKUSTDial/DeepEye-SQL) | SIGMOD 2026 | Cổng chấp nhận theo đồng thuận thực thi | Dùng model ~30B MoE; chỉ lấy ý. BIRD-dev 73,5 |
| DPC · [repo](https://github.com/HKUSTDial/DPC) | ACL 2026 | Kiểm chéo SQL bằng pandas | Thêm lượt LLM; +2,2 điểm BIRD/Spider |
| SheetBrain · [repo](https://github.com/microsoft/SheetBrain) | AAAI 2026 | Hiểu → chạy code → kiểm tra, có độ tin cậy | Bước hiểu dùng LLM đa phương thức; cần đọc code |
| MAGIC · [repo](https://github.com/microsoft/synqo) | AAAI 2025 | Tự sinh hướng dẫn sửa lỗi từ lỗi trên train | Cần ~nửa ngày |
| MaP-SQL · [repo](https://github.com/ldilab/MAP-SQL) | 2609.00834 | Chọn ứng viên bằng memory từ train | Tương đương kho few-shot; làm sau |
| The Death of Schema Linking? | TRL @ NeurIPS 2024 | Schema nhỏ thì đưa hết | Chỉ là bằng chứng, không cần code |
| CHASE-SQL | ICLR 2025 | Đa dạng đường sinh SQL | Bộ chọn cần fine-tune |
| NOAH | SIGMOD 2026 | Chỉ mục header nhiều tầng | Chưa thấy repo |
| SMART | ACL Findings 2026 | Làm phẳng header nhiều tầng | Chưa thấy repo |
| Dataground @ SemEval-2025 T8 | ACL Anthology 2025 | ORPO model ≤ 8B: dev 71% → 85% | Cần huấn luyện |
| ViText2SQL · [repo](https://github.com/VinAIResearch/ViText2SQL) | EMNLP Findings 2020 | NPMI liên kết giá trị ↔ cột; tách từ | Dữ liệu chỉ cho nghiên cứu, cấm phân phối |
| RTS (Adaptive Abstention) | SIGMOD 2025 | Abstain sớm ở bước schema linking | Cần classifier trên hidden state + người trong vòng lặp |
| PRACTIQ | NAACL 2025 | Phân loại câu mơ hồ / không trả lời được | Không có repo |
| Know What I don't Know; Query Carefully | ACL Findings 2023; 2512.21345 | Few-shot có ví dụ không trả lời được | Làm bằng prompt khi có thời gian |
| Draft-Conditioned Constrained Decoding | ICML 2026 | Nháp tự do rồi mới ép dạng | Hợp với thiết kế, không cần code |
| SEED | ICDEW 2025 | Tự sinh evidence nghiệp vụ | Rule cards đã làm việc này |

## 🟡 Cube semantic layer (mục 7 của 07)

| Mục | Ý tưởng | Vì sao chỉ mượn ý |
|---|---|---|
| Cube Core / Cloud AI · [docs](https://docs.cube.dev) | Measure có filter → rule card thành SQL mẫu có tên; kiểm fan-out thay `primary_key`; `ai_context` ≈ mô tả cột; certified queries/evals ≈ few-shot + chấm holdout | Model Cube sinh tự động từ gold được, và Qwen local thay được phần AI; nhưng Cube Core chỉ làm lại việc compiler của team đã làm, thêm Node.js vào image và phải làm lại luật rulebook, công nợ theo ngày, `unanswerable`. Xem mục 7 của 07. Effort S nếu chỉ mượn ý |
| Rumiantsau & Fokeev · [2604.25149](https://arxiv.org/abs/2604.25149) | Tài liệu ngữ cảnh viết tay 4 KB: 45,5–50,5% → 67,7–68,7% (Contoso, 100 câu, 3 model lớn) | Bằng chứng cho ngữ cảnh nghiệp vụ, không cho phần biên dịch; gần nhà cung cấp; chưa đọc phần thân |
| dbt semantic layer benchmark · [blog](https://docs.getdbt.com/blog/semantic-layer-vs-text-to-sql-2026) | 90,0 → 98,2% / 84,1 → 100% | Nhà cung cấp, 11 câu; câu nhiều join semantic layer 0% |
| AtScale · [BigDataWire](https://bigdatawire.com/2024/08/15/atscale-claims-text-to-sql-breakthrough-with-semantic-layer) | TPC-DS 20% → 92,5% | Nhà cung cấp, chấm tay |

## ❌ Loại

Mã lý do: **TRAIN** cần SFT/RL · **SIZE** model vượt 15B hoặc nhiều checkpoint · **BENCH** chỉ là benchmark/dataset · **TASK** khác bài toán · **DUP** ý chính đã có ở paper ✅ · **SCALE** cho DB hàng nghìn cột · **OLD** thời tiền LLM · **NOCODE** không repo và không có gì mới.

| Mã | Paper |
|---|---|
| TRAIN | CSC-SQL, SLM-SQL, ReEx-SQL (ACL 2026), SQL-o1, Alpha-SQL, Reasoning-SQL, TRUST-SQL, ReToolSQL, SQL-Trail, R³-SQL, EXPO-SQL, OpenSQL (PVLDB 2026), OmniSQL, CodeS, DTS-SQL, FINER-SQL, Spreadsheet-RL, Sheet-Raptor, CABINET (ICLR 2024), Knowledge-to-SQL, LatentRefusal, I-CALM, MASH, LACIE, APRICOT |
| SIZE | MSc-SQL (NAACL 2025), TableGPT2, TableLLM, Table-LLaVA |
| BENCH | SemEval-2025 T8 overview (chỉ dùng số tham chiếu), PyBench, SpreadsheetBench, Sheetpedia, SpreadsheetArena, TableBench, RealHiTBench, TableEval, MultiTabQA, NL2SQLBench, MultiSpider, IndicDB, Ar-Spider, BookSQL, FINCH, Agent Bain vs Agent McKinsey, ARCS |
| TASK | SheetAgent (thao tác bảng tính), DataFrame QA (chỉ dùng tên cột), SiriusBI, DataLab, Discourse-aware temporal normalization |
| DUP | ITUNLP @ SemEval T8, XiYan-SQL (khung đầy đủ), SHARE, SQLFixAgent, MAC-SQL, DIN-SQL, MAG-SQL, SelECT-SQL, PET-SQL, SAFE-SQL, DAC, Reflect-SQL |
| SCALE | LinkAlign, AutoLink, BiSchemaLink, RSL-SQL, CRUSH4SQL, Extractive Schema Linking, MDB-Link |
| OLD | XRICL (Codex), Chain-of-Table, Tree-of-Table, GraphOTTER, Interpretable LLM-based TQA (bảng web nhỏ, nhiều lượt LLM) |
| NOCODE | AILS-NTUA @ SemEval T8 (model đóng), "Vietnamese Text-to-SQL with LLMs" (OpenReview 2024) |

## Chưa xem

- [ ] SheetBrain: đọc code bước Understanding.
- [ ] Repo của NOAH, SMART, SEED, PRACTIQ.
- [ ] Ghi số benchmark cho Query and Conquer, CHESS, TrustSQL, ProbGate.
- [ ] KDD, COLM 2025–2026; shared task VLSP về Table QA.
- [ ] DAIL-SQL (VLDB 2024): chọn few-shot theo câu đã che giá trị. Mục 9.3 của 07 xếp hạng 2, nhưng mới ghi từ trí nhớ; cần kiểm repo và số bằng paper-scout.
- [ ] Các paper ID trong `01_model_decision.md` (HarnessSQL 2610.12274, ViHallu 2601.04711, ABISS 2607.23340).
