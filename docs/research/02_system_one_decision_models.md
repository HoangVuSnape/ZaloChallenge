---
id: "02_system_one_decision_models"
title: "Decision model kiểu System One: đối thủ open-weight của Jev"
category: "research"
status: "draft"
last_updated: "2026-11-10"
author: "Claude Code"
model: "Claude Fable 5.2"
role: "Researcher"
source_ref: "Yêu cầu của người dùng: tìm decision model System One open-weight, nhỏ, có chất lượng cho decision gate của DataMate"
tags: [research, decision-model, system-one, inference, models]
---

# Decision model kiểu System One: đối thủ open-weight của Jev

## 1. Mục tiêu và kết luận

Tìm model ra quyết định kiểu System One (Choice / Noul / Score, trả xác suất, không sinh văn bản) có weights mở, đủ nhỏ để đi cùng LLM chính trong trần 15B tham số, và có bằng chứng chất lượng.

Kết luận:

- Lớp **khoảng 4B** là lớp nhỏ nhất có chất lượng đo được gần Jev. Lớp dưới 1B (Kai, Laya, d3-edge) thấp hơn nhiều.
- Ba ứng viên vào vòng thử: **d3-mini**, **Quyet-1.0-Medium**, **OneJev1.5-4B**. Cả ba Apache-2.0, công khai trước 26/10/2026, và vừa ngân sách khi đi cùng Qwen3-8B.
- Chưa tìm thấy điểm tiếng Việt riêng cho hai model trên DataMate. Quyet-1.0-Medium ghi "tuned for Vietnamese" và có benchmark khác, nhưng chưa có phép so sánh tiếng Việt hoặc grounding trực tiếp với d3-mini.
- Không tìm thấy decision model nào tên "Lyra". Tên gần nhất là **Laya**.

Chưa chạy model nào. Mọi điểm số là của bên thứ ba hoặc của tác giả.

## 2. Nguồn và cách thu thập

- **Jev Decision Index**: bảng xếp hạng cộng đồng, không chính thức, 165 hệ thống. Dùng snapshot Space [`52da94d9`](https://huggingface.co/spaces/assix-research/jev-decision-index/tree/52da94d98167623ca8be3e06404eca468f63df07), file `data/index.json` sinh ngày 2026-10-14. Điểm "Full" = 20% benchmark công khai + 50% bài kín cùng kỹ năng + 30% bài kín miền mới. Mỗi benchmark được chuẩn hóa để 0 là đoán ngẫu nhiên. Máy đo: 1 × RTX PRO 6000.
- **Hub API** cho licence, ngày tạo, lịch sử commit. Số tham số đếm từ header safetensors tại đúng revision ghim, gồm cả file readout.
- **Đánh giá độc lập**: [Deußer et al., arXiv 2609.37647](https://arxiv.org/abs/2609.37647), [Vals AI](https://www.vals.ai/blogs/independent-evaluation-of-jev), [Li, arXiv 2610.02267](https://arxiv.org/abs/2610.02267v1).
- Catalog OMP không áp dụng: inference offline dùng weights cục bộ.

## 3. Bức tranh chung trên Decision Index

Jev 1.13.0 đạt Full 60,11. Trong 29 hệ thống đã huấn luyện cỡ 3,5–5,5B, Full thấp nhất 28,18, trung vị 40,17, cao nhất 52,61.

| Hệ thống | Tham số | Full | Public | ECE | Trễ trung vị (ms) |
|---|---:|---:|---:|---:|---:|
| Jev 1.13.0 (đóng, API) | không công bố | 60,11 | 57,96 | 0,074 | 524 (qua mạng) |
| d3-mini | 4,54B | 52,61 | 54,90 | 0,056 | 50,4 |
| OneJev1.5-4B | 5,17B | 49,17 | 54,89 | 0,034 | 112,6 |
| Gemma-4-12B gốc, đọc logit (decisio 0.4.0) | 11,96B | 47,47 | 49,72 | 0,103 | 37,8 |
| d3-nano | 2,21B | 38,86 | 42,22 | 0,112 | 38,0 |
| Qwen3.5-4B gốc, đọc logit (Ryotide v0.3.1) | 4,00B | 36,99 | 37,28 | 0,092 | 80,6 |
| d3-lite | 0,85B | 32,33 | 36,93 | 0,094 | 37,0 |
| d3-edge | 0,59B | 20,24 | 28,82 | 0,141 | 19,2 |
| Decision-2.0-Kai-0.6B | 0,60B | 13,61 | 16,68 | 0,038 | 18,5 |
| Laya | 0,42B | 4,43 | 6,19 | 0,140 | 5,8 |

Đọc bảng:

- Decision model 4B được huấn luyện tốt vượt cả LLM gốc 12B đọc bằng logit. Không có mục nào cho Qwen3-8B gốc, nên không có số trực tiếp cho LLM chính của ta.
- Huấn luyện không tự động thắng: mục huấn luyện thấp nhất ở lớp 4B (28,18) vẫn dưới Qwen3.5-4B gốc tốt nhất (36,99).
- Ở cùng kích thước, độ trễ của model huấn luyện và của LLM gốc đọc logit cùng bậc. Cả hai đều một lượt forward.

## 4. Benchmark gần với việc của gate

Điểm thô từ cùng snapshot. RAGTruth là F1 trên lớp "có nội dung không được nguồn hỗ trợ"; các cột khác là accuracy.

| Hệ thống | When2Call | RAGTruth | HoVer | CRUXEval | GSM8K | BBH |
|---|---:|---:|---:|---:|---:|---:|
| Ngẫu nhiên | 0,250 | 0,518 | 0,500 | 0,370 | 0,175 | 0,310 |
| Jev 1.13.0 | 0,810 | 0,765 | 0,729 | 0,730 | 0,718 | 0,929 |
| d3-mini | 0,845 | 0,716 | 0,815 | 0,646 | 0,696 | 0,715 |
| OneJev1.5-4B | 0,902 | 0,831 | 0,869 | 0,505 | 0,489 | 0,691 |
| d3-nano | 0,823 | 0,295 | 0,799 | 0,417 | 0,518 | 0,544 |
| d3-lite | 0,796 | 0,297 | 0,818 | 0,337 | 0,416 | 0,466 |
| Decision-2.0-Kai-0.6B | 0,386 | 0,010 | 0,534 | 0,332 | 0,252 | 0,379 |
| Laya | 0,119 | 0,488 | 0,557 | 0,402 | 0,169 | 0,341 |
| Gemma-4-12B gốc (decisio) | 0,761 | 0,696 | 0,693 | 0,654 | 0,387 | 0,691 |
| Qwen3.5-4B gốc (Ryotide) | 0,653 | 0,521 | 0,624 | 0,435 | 0,251 | 0,577 |

Ý nghĩa cho DataMate:

- **When2Call** (trả lời, gọi tool, hỏi thêm, hay từ chối) gần nhất với quyết định "trả lời / lặp / abstain". Lớp 4B đạt 0,85–0,90.
- **RAGTruth, HoVer** (kết luận có được nguồn hỗ trợ không) gần với kiểm tra evidence. d3-nano và d3-lite rơi xuống dưới mức ngẫu nhiên ở RAGTruth.
- **CRUXEval** (đoán output của code không chạy) và **GSM8K** (chọn đáp số không tính) gần với "con số này đúng không". Lớp 4B đạt 0,49–0,70. Đây là phần yếu, và TypeSafe cũng khuyên giữ số học trong code (theo Deußer et al.).
- Các benchmark đều là tiếng Anh. Không có SQL, bảng dữ liệu hay tiếng Việt.

## 5. Ứng viên trong ngân sách

| Model | Tham số tại revision ghim | Licence | Tạo repo | Revision ghim (trước 26/10) | Nền | Ngữ cảnh | Ghi chú |
|---|---:|---|---|---|---|---|---|
| [vllm-sr/d3-mini](https://huggingface.co/vllm-sr/d3-mini) | 4.539.918.336 | Apache-2.0 | 2026-10-10 | `bd0090dd758d32ba59ef5c749910a8e87fc4391f` (2026-10-17) | Qwen3.5-4B | card đo tới 32k token | Full 52,61. Cần `transformers==5.17.0`, `trust_remote_code`. Gồm 0,33B vision encoder không dùng đến. Chi tiết header safetensors tại revision ghim: `model-00001`+`00002` = 4.539.265.536 (số Hub API `safetensors.total`) + `readout.safetensors` = 652.800 ⇒ tổng **4.539.918.336**. |
| [chinhnc/Quyet-1.0-Medium](https://huggingface.co/chinhnc/Quyet-1.0-Medium) | 4.659.865.088 | Apache-2.0 | 2026-10-03 | `bd509d64070e8ff39328e0b883ac86b9313d15f0` (2026-10-10) | Qwen3.5-4B, LoRA đã merge | state 6.000 token trong prompt 8.000 | "Also tuned for Vietnamese". [Tác giả báo điểm JevBench](https://github.com/fstandhartinger/jevbench/issues/188), nhưng đã dùng tập public để chọn model; không so trực tiếp với Decision Index của d3. Tối đa 10 lựa chọn mỗi câu. |
| [OmniJev/OneJev1.5-4B](https://huggingface.co/OmniJev/OneJev1.5-4B) | 5.174.964.736 | Apache-2.0 | 2026-10-13 | `07a70e1168810e31c175f9f86ca7d9da2632a062` (2026-10-16) | Qwen3.5-4B, full fine-tune | không ghi | Full 49,17. Huấn luyện có dùng train split của các bộ decision công khai, nên điểm public có thể cao hơn thực lực. |
| [chinhnc/Quyet-1.0-Small](https://huggingface.co/chinhnc/Quyet-1.0-Small) | 327.609.601 | Apache-2.0 | 2026-10-03 | `f007dfeb4874f0f3b3a3cc0a63f4d4192164c1c2` (2026-10-10) | SEA-LION-ModernBERT-300M | 8.192 token | Encoder Đông Nam Á, "tuned for Vietnamese". Không có điểm công bố. |
| [vllm-sr/d3-nano](https://huggingface.co/vllm-sr/d3-nano) | 2.213.763.904 | Apache-2.0 | 2026-10-10 | `462efc366229ea268cf4eed3738b3fc4415e4817` (2026-10-17) | Qwen3.5-2B | không kiểm | Full 38,86. RAGTruth 0,295. |

Loại:

- **CoCo-Decision-4B**: CC-BY-NC-4.0.
- **ezjev-4b-s2**: licence ghi "other", chưa rõ điều khoản.
- **d3-flash** (8,39B, Full 55,79): cộng với Qwen3-8B vượt trần.
- **Quyet-1.0-Large** (Full 58,71): 31,3B.
- **Decision-1.0/2.0-Kai, Laya, d3-edge, d3-lite**: chất lượng thấp ở mục 3 và 4. Kai 1.0 còn kèm điều khoản Gemma trên tokenizer.

Các model d3 có commit sau 26/10 trên `main`. Phải nạp đúng revision ghim.

## 6. Ngân sách tham số

LLM chính Qwen3-8B 8.190.735.360 + normalizer tùy chọn 225.950.976 = 8.416.686.336.

| Thêm decision model | Tổng | Còn lại dưới 15.000.000.000 |
|---|---:|---:|
| d3-mini | 12.956.604.672 | 2.043.395.328 |
| Quyet-1.0-Medium | 13.076.551.424 | 1.923.448.576 |
| OneJev1.5-4B | 13.591.651.072 | 1.408.348.928 |
| Quyet-1.0-Small | 8.744.295.937 | 6.255.704.063 |
| d3-flash | 16.809.381.360 | vượt 1.809.381.360 |

Vision encoder bên trong các model nền Qwen3.5 vẫn tính vào tổng.

## 7. Đánh giá độc lập về lớp model này

- **Deußer et al.**: trên 37 bộ dữ liệu, Jev thắng Qwen3.8-27B đọc logit ở 27 bộ; 9 bộ Qwen dẫn đều nằm trong khoảng tin cậy. Xác suất Choice hiệu chỉnh tốt. Xác suất Noul xếp hạng tốt nhưng ngưỡng 0,5 đặt sai chỗ; chỉnh ngưỡng trên train nâng micro-F1 của UNFAIR-ToS từ 0,50 lên 0,75. Cả ba model giảm mạnh ở ngôn ngữ ít tài nguyên.
- **Vals AI**: Jev ngang model frontier ở kiểm chứng nhận định trên hồ sơ SEC, nhưng đứng cuối 12 hệ thống ở lát cắt LegalBench. ECE 0,011 ở bài đầu và 0,108 ở bài sau. Calibration không chuyển giữa tác vụ.
- **Li**: so Laya với Jev trên 11 điểm quyết định của agent. Jev chính xác hơn ở 9 điểm. Laya đổi 30% đáp án khi đảo thứ tự lựa chọn. Bài báo tự kiểm và ghi nhận: ngưỡng chọn trong mẫu đặt mục tiêu sai 5% nhưng sai tới 17% ngoài mẫu, và độ chính xác của gate bị báo nhầm thành chất lượng end-to-end (58% so với 98%).

## 8. Rủi ro và điều chưa biết

1. **Tiếng Việt.** Không có số đo nào cho câu hỏi không dấu, teencode, hay rulebook tiếng Việt.
2. **Kiểm tra con số.** Gate đọc văn bản. Sai do join nhân dòng hay lọc nhầm trạng thái đơn phải bắt bằng code hoặc bằng đối chiếu hai đường tính.
3. **Calibration.** Nhiệt độ và ngưỡng đi kèm model không dùng lại được. Phải fit trên train, chia theo business.
4. **Triển khai.** d3 cần `transformers==5.17.0` và code tùy biến. Image BTC khuyến nghị là vLLM 0.10.1.1 với PyTorch 2.7.1; chưa kiểm kiến trúc Qwen3.5 chạy được ở đó. Code tùy biến phải đóng gói sẵn, không tải lúc chạy.
5. **Tính lặp lại.** Card d3-mini ghi batching đổi 0,136% quyết định ở các ca sát nút. Dùng một request mỗi lượt forward.
6. **Bảng xếp hạng.** Decision Index do cộng đồng duy trì; phần kín không kiểm tra lại được.

## 9. Thí nghiệm tối thiểu trước khi chốt

Điều kiện: pipeline đã chạy end-to-end trên train và có nhãn đúng/sai từng câu.

1. Giữ riêng một nhóm business. Không dùng public test.
2. Bốn nhánh trên cùng tập câu: chỉ code gate; code + d3-mini; code + Quyet-1.0-Medium; code + OneJev1.5-4B.
3. Cùng decision packet, cùng bộ câu hỏi Noul/Choice bằng tiếng Việt, cùng ngân sách vòng lặp.
4. Đo PA, AUC của tín hiệu "đáp án đúng", tỉ lệ abstain, thời gian mỗi câu, VRAM đỉnh. Tách riêng câu không dấu.
5. Fit ngưỡng trên phần train, báo cáo trên phần giữ riêng. Chạy hai lần để kiểm tính lặp lại.

Chọn nhánh có PA cao nhất trên phần giữ riêng. Nếu không nhánh nào hơn code gate rõ ràng thì không thêm model.

**Lựa chọn baseline:** d3-mini, revision `bd0090dd758d32ba59ef5c749910a8e87fc4391f`, vì có kết quả công khai gần tác vụ kiểm tra bằng chứng và điều phối. Đây không phải bằng chứng model vượt Quyet trên tiếng Việt; cần đánh giá như trên trước khi tin tín hiệu hoặc ngưỡng. Dùng Qwen3-8B và d3-mini hết **12.730.653.696** tham số; thêm normalizer tùy chọn thì hết **12.956.604.672**. Tính thêm mọi model inference khác, kể cả preprocess. Nạp offline cả weights, readout, tokenizer, custom code và dependencies.

Đính chính: Quyet Medium có kết quả JevBench do tác giả báo và [kết quả JevBench độc lập](https://benchmarkheaven.com/jev-models/quyet-1-0-medium), nhưng khác benchmark, cấu hình hoặc revision nên không so trực tiếp với điểm Decision Index của d3. Các nghiên cứu tổng quát về Jev không đánh giá trực tiếp hai model này.

> [!INFO] **Agent Attribution**
> Nghiên cứu bởi **Claude Code (Claude Fable 5.2)** vào ngày 2026-11-10 từ Jev Decision Index, Hub API, model card và ba bài đánh giá độc lập. Chưa chạy model nào; điểm số chưa được tái lập.
