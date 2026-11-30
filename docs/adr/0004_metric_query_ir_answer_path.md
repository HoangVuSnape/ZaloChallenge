---
id: "adr_0004_metric_query_ir_answer_path"
title: "ADR 0004: Trả lời qua metric query có ràng buộc, compiler tất định trên gold"
category: "architecture"
status: "accepted"
last_updated: "2026-11-12"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Architect"
tags: [adr, answering, metric-query, entity-linking, abstain, context]
---

# ADR 0004: Trả lời qua metric query có ràng buộc, compiler tất định trên gold

## Bối cảnh

Gold ([ADR 0003](0003_silver_lossless_gold_interprets.md), [gold spec](../01_architecture/cube_specs/08_gold_layer_spec.md)) cho mọi SME cùng một bộ bảng. Cần quyết cách đi từ câu hỏi tiếng Việt tới đáp án trên gold: LLM nhận context gì, ai tính, khi nào abstain. Điểm PA phạt sai −1. Ngân sách: ≤ 15B tham số, offline, ~500 câu trong 6 giờ (~40 s/câu, gồm cả load model).

Hai nguồn số liệu (ngày 2026-11-12, file ở thư mục ghi chú phiên, chưa đưa vào repo):

- **Độ phủ trên 3.000 câu train.** Một bộ phân loại regex chạy trên toàn bộ, kèm 330 câu đọc tay:
  - 70.4% câu diễn đạt được bằng `metrics.yaml` hiện tại, với điều kiện có top-k, so sánh hai kỳ và so sánh hai thành viên;
  - 25.8% cùng dạng nhưng thiếu measure, dimension hoặc toán tử;
  - 1.4% cần tính tự do;
  - 2.3% là `unanswerable`, và 62/70 câu này có dạng bình thường, chỉ thiếu data;
  - 17% câu cần link sản phẩm, khách hoặc nhân viên; index lớn nhất khoảng 700 chuỗi/SME;
  - 73% mốc thời gian tuyệt đối, 24% tương đối theo `as_of_date`.
- **Research tài liệu gốc:**
  - semantic layer/metric query vượt text-to-SQL với câu trong catalog nhưng về 0 với câu ngoài catalog (dbt 2026; SMQ arXiv 2606.31041; TeCoD arXiv 2604.28028);
  - JSON-schema decoding không làm giảm accuracy (JSONSchemaBench);
  - value retrieval tăng 5–11 điểm EX (CHESS, DIVER);
  - self-consistency một mình chỉ đạt AUROC ~0.67 khi dùng để abstain;
  - ở EHRSQL 2024 không đội nào có Reliability Score dương.

## Quyết định

1. **Một đường trả lời duy nhất: metric query.** LLM chỉ sinh một metric query dạng JSON, có ràng buộc schema. Compiler tất định dịch nó sang SQL trên cube/gold và áp luật §1–§7 từ `metrics.yaml`.
   - Không có fallback SQL tự do.
   - Câu catalog không diễn đạt được thì abstain.
   - Nhóm câu tính tự do (hàng ế, tỉ lệ hai đếm có ngưỡng, nhập trừ bán) được xử lý bằng cách thêm toán tử có tên vào catalog, không để LLM viết SQL.
2. **Mở rộng catalog theo tần suất trên train**, không theo SME. Toán tử: `share_of_total`, `having_count`, `is_monotonic`… Measure: tồn kho, công nợ, giá nhập… Dimension: hoạt chất, kênh, nhóm khách…
3. **Thay thế fast-path regex.** Quyết định này thay §3.1 và §3.2 của [doc 04](../01_architecture/04_semantic_cube_and_metric_layer.md). Mọi câu đều qua LLM → metric query. Bộ phân loại regex chỉ là công cụ dev, và có thể làm một tín hiệu cho calibrator.
4. **Entity linking tất định trên gold.**
   - Index dựng từ giá trị distinct của các cột chiều gold. So khớp chính xác, NFC, bỏ dấu (đ→d), n-gram/fuzzy, bảo vệ mã có số 0 đầu.
   - Top-k ứng viên kèm điểm thành `enum` của trường filter, nên LLM không thể đưa ra giá trị ngoài data.
   - Hàm so khớp dùng chung với ticket Phase 1 số 12. Ticket đó vẫn là công cụ bằng chứng trên raw, không nằm trên đường trả lời.
   - Từ điển alias viết tay trong `semantic/entity_resolver.py` không được dùng; alias chỉ đến từ data hoặc README.
5. **Thời gian do code giải.** LLM chỉ xuất time label. Resolver dùng `as_of_date`, `/data/calendar.csv` và rulebook §2 để ra `[from, to]`. Label lạ thì abstain.
6. **Context của LLM, dưới khoảng 4k token:**
   - available catalog dạng YAML gọn tiếng Việt kèm alias lấy từ `vocabulary.yaml`, lọc tất định bằng `GoldSpec.availability`, không retrieval;
   - profile SME: khoảng ngày có data, bảng dùng được;
   - entity candidate;
   - 3–5 few-shot train gần nhất, đây là chỗ duy nhất dùng retrieval;
   - đoạn rulebook liên quan.

   Không đưa sample rows hay bảng thô.
7. **Kiểu đáp án và format do code quyết.** `answer_type` suy ra từ measure, toán tử và trường `output` của metric query. Formatter đọc luật làm tròn và cách viết từ `/data/rulebook.md` lúc chạy.
8. **Chế độ sinh:**
   - greedy, không dùng thinking mode dài (model card Qwen3 cảnh báo greedy + thinking dễ lặp);
   - output schema có trường `reasoning` ngắn (~128 token) đứng trước metric query, được ghi nguyên văn vào `thinking` của log;
   - self-consistency lấy đa dạng từ hoán vị few-shot hoặc biến thể chuẩn hoá câu hỏi, không từ sampling.
9. **Abstain và `unanswerable`:**
   - *Hard abstain* khi: entity không link được hoặc mơ hồ; time label lạ; metric query không hợp lệ; measure bị `rule_changed`; kết quả rỗng hoặc NULL không giải thích được.
   - *Soft abstain*: calibrator dùng độ đồng thuận k lần, điểm link, log-prob và tín hiệu regex. Calibrator fit trên train, chia theo business; chỉ trả lời khi P(đúng) > 0.5.
   - `unanswerable` chỉ khi có *data absence* (xem `CONTEXT.md`) và metric query đồng thuận cao: khái niệm không được bind, không có cột bị từ chối nào là ứng viên cho nó, và README không nhắc tới. Lỗi của pipeline luôn dẫn tới abstain.
10. **Nhãn metric query cho train.**
    - Một script dev đề xuất metric query cho câu train; được dùng model API vì script chỉ nằm trong `scripts/`, theo ADR 0002.
    - Chỉ giữ query mà khi chạy cho đúng `answers.jsonl`. Câu không có query khớp được cờ lại, dùng làm việc cần làm cho catalog hoặc gold.
    - Holdout theo business dùng lại holdout của Phase 1; few-shot pool loại các business holdout. Không bao giờ dùng public/private test.
11. **Vị trí code:**
    - gói mới `query/` (schema, validator, compiler, time resolver, formatter), được import `contracts, core, storage, semantic`;
    - entity index ở `linking/`, phụ thuộc chuyển từ `business_data` sang `semantic`;
    - `runtime/` nối LLM qua Protocol (ADR 0002).

    Ticket triển khai đầu tiên cập nhật `ALLOWED` trong `tests/test_import_boundaries.py` và [doc cấu trúc](../02_data_normalization/02_team_project_structure.md).

## Lý do

Sai bị −1 nên mỗi việc giao cho LLM phải là việc LLM làm tốt hơn code. LLM giỏi đọc câu hỏi tiếng Việt lỏng lẻo và chọn trong một danh sách có sẵn. LLM dễ sai ở luật nghiệp vụ, phép tính ngày, tên đúng nguyên văn và format, nên các việc đó đều chuyển sang code.

Độ phủ đo được (~96% câu có dạng metric query) cho thấy đường SQL tự do chỉ thêm được ~1.4% câu. Cái giá là một đường code chậm hơn, khó kiểm hơn và dễ sai luật hơn.

Ràng buộc bằng `enum` (measure khả dụng, entity candidate) loại hẳn hai lỗi phổ biến nhất của model nhỏ: bịa cột và bịa giá trị. Context nhỏ và cố định giữ latency thấp và ổn định, nên còn ngân sách cho self-consistency.

## Phương án đã loại

- **Text-to-SQL tự do trên gold**, có hoặc không kèm schema linking: chỉ thêm ~1.4% độ phủ, trong khi model 8–14B hay sai luật huỷ/trả hàng và tuần. Schema gold cố định và nhỏ nên schema pruning kiểu CHESS cũng không cần.
- **Lai, có fallback SQL ngoài catalog**: thêm một đường code và một bộ calibrator riêng cho ~1.4% câu.
- **Fast-path regex 0-LLM** (doc 04 §3.1): hai đường code. Ngân sách ~40 s/câu đủ cho LLM ở mọi câu.
- **Retrieval để lọc measure**: recall miss khó debug, trong khi catalog đủ nhỏ để đưa nguyên phần khả dụng.
- **Đưa sample rows / bảng thô vào prompt**: tốn token và không cần thiết khi compiler tính.
- **LLM tự chọn `answer_type` hoặc tự format**: sai format là −1, mà code làm được tất định.
- **`unanswerable` khi link thất bại hoặc kết quả rỗng**: lẫn lỗi của mình với data thiếu.

## Hệ quả

- `metrics.yaml` trở thành phần trọng tâm cần mở rộng. Mỗi measure mới cần test và nhãn train khớp.
- Phải xây công cụ dev gán nhãn metric query cho train trước khi đo được bất cứ thứ gì end-to-end.
- Doc 04 §3 cần ghi chú là đã bị ADR này thay thế (việc của ticket đầu tiên, không sửa trong ADR này).
- Các số chưa chốt phải đo bằng `/prototype`: model sinh (8–14B), trần token `reasoning`, k, giây/câu thực tế trên 2×RTX 5090, recall entity linking với câu không dấu và teencode, accuracy của metric query so với nhãn.

> [!INFO] **Agent Attribution**
> ADR này được soạn bởi **Claude Code (Claude Opus 5.5)** ngày 2026-11-12, sau phiên grilling về lớp truy vấn gold → context cho LLM, dựa trên báo cáo research tài liệu gốc và đo độ phủ 3.000 câu train.
