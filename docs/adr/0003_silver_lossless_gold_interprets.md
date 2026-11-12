---
id: "adr_0003_silver_lossless_gold_interprets"
title: "ADR 0003: Silver không mất thông tin, gold diễn giải theo khái niệm, gate độc lập"
category: "architecture"
status: "accepted"
last_updated: "2026-11-11"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Architect"
tags: [adr, silver, gold, cleaning, invariants, generalization]
---

# ADR 0003: Silver không mất thông tin, gold diễn giải theo khái niệm, gate độc lập

## Bối cảnh

Dữ liệu được làm sạch theo hai lớp: silver (`ingestion/`), rồi gold (`semantic/`, xem [gold spec](../01_architecture/cube_specs/08_gold_layer_spec.md)). Silver lại đoán ý nghĩa cột theo **tên cột** để ép kiểu, ffill và bỏ dòng tổng. Cách đoán này sai với các SME có tên cột lạ:
- `"D1"` bị đọc thành 1;
- `"3,035tr"` bị đọc thành 3 tỷ;
- dòng `Cộng` của biz_105 lọt qua, làm doanh thu tăng gấp đôi.

Ngoài ra, từ khoá "dòng tổng" được khai báo ở ba nơi (`cleaner.py`, `invariants.py`, `vocabulary.yaml`) và ba bản này khác nhau. Bộ bất biến còn gọi lại chính hàm cần kiểm (`DataCleaner.prune_summary_rows`). Private test sẽ là những SME chưa từng gặp, nên quy tắc nào dựa vào tên cột hoặc tên biz đều không đáng tin.

## Quyết định

1. **Silver chỉ khôi phục cấu trúc.**
   - Silver làm ba việc: tìm dòng header, bỏ dòng và cột trống hoàn toàn, gộp file hoặc sheet tách nhau khi chúng có cùng schema.
   - Mọi dòng không trống được giữ lại, mọi ô giữ nguyên văn ở dạng VARCHAR.
   - Mỗi dòng có thêm provenance `_file`, `_sheet`, `_row_no`, `_sheet_year`. Năm của sheet chỉ được ghi lại, chưa được áp vào ngày.
   - Silver không ép kiểu, không ffill, không bỏ dòng tổng.
2. **Gold diễn giải, theo thứ tự cố định:**
   1. loại dòng không phải dữ liệu (header lặp, dòng tổng);
   2. ffill các khái niệm cấp order, trong phạm vi một sheet;
   3. áp năm của sheet cho ngày không ghi năm;
   4. ép kiểu theo khái niệm;
   5. khử trùng (rulebook §8);
   6. suy trạng thái đơn.

   Các luật §1–§7 vẫn thuộc về metrics.
3. **Một nguồn sự thật cho quy ước file** là `vocabulary.yaml` → `conventions`:
   - gồm `total_row`, `repeated_header`, `non_item_line`, `returns_table`, `status_evidence`;
   - code không có danh sách từ khoá riêng;
   - các cột cần ffill được suy ra từ grain order trong `gold.yaml`, không lấy từ tên cột.
4. **Ép kiểu theo khái niệm.**
   - Kiểu lấy từ `ConceptType`. Khái niệm định danh (mã đơn, mã hàng, SĐT, IMEI…) không bao giờ bị ép kiểu.
   - Tiền, số lượng và ngày đi qua một parser VN duy nhất, đăng ký làm UDF của DuckDB.
   - Dấu phẩy mơ hồ được quyết định theo hồ sơ của cả cột.
   - Số ô parse thất bại được ghi vào binding làm bằng chứng.
   - Cột không gán được khái niệm thì giữ VARCHAR.
   - Gold được materialize thành bảng.
5. **Đơn không có mã**: phép suy ra `row_as_order` coi mỗi dòng có ngày và tiền là một đơn, với mã tổng hợp tạo từ provenance. Câu hỏi cần mã đơn thật thì abstain.
6. **Invariant gate độc lập.** Oracle tự đọc raw và không gọi code của `ingestion`, `semantic` hay `storage`. Có năm bất biến (I6, I7 thêm sau ở ticket 10):

   | # | Bất biến | Nội dung |
   |---|---|---|
   | I1 | Đếm đủ dòng | Mọi dòng bị loại đều có lý do |
   | I2 | Giữ nguyên cột mã | Cột mã ở gold giữ đúng chuỗi raw |
   | I3 | Không sót dòng tổng | Phát hiện bằng số học: dòng không có số lượng, tiền bằng tổng nhóm liền trước (≥ 2 dòng) trong cùng sheet |
   | I4 | Bảo toàn tiền | Tổng tiền raw bằng tổng ở gold, và mỗi nhóm khớp với dòng tổng của nó |
   | I5 | Độ lớn hợp lý | Không giá trị tiền nào lớn hơn 1000 lần trung vị của cột |
   | I6 | Đủ đơn (thêm ở ticket 10) | Mã đơn ở gold bằng hợp mã của header đơn và dòng hàng raw, sau khi bỏ header lặp và dòng tổng ngày (theo nhãn, hoặc dòng không mã, không ngày có tiền bằng tổng các đơn liền trước). Không có cột mã thì số đơn tổng hợp bằng số dòng có ngày |
   | I7 | Trả hàng (thêm ở ticket 10) | Đơn nằm trong bảng trả hàng có trạng thái `tra_hang` (hoặc `huy`, mạnh hơn) |

   - Gate chạy trên 44 SME (train và public) dưới dạng unittest, tự skip khi không có `data/`.
   - Kết quả so với một baseline cờ theo từng SME được commit vào repo. Cờ mới làm test fail.
   - Ngưỡng chỉ được hiệu chỉnh trên train.
7. **Public test**:
   - Được dùng file, README, giá trị ô và nội dung câu hỏi để tìm kiểu file mới và chạy gate.
   - Không dùng đáp án, không fit ngưỡng trên public, không rẽ nhánh theo `dev_*`.
   - Mỗi quy tắc rút ra từ public phải được phát biểu tổng quát và có test dữ liệu tổng hợp.
8. **Thứ tự chuyển đổi**:
   1. chuyển `cube_sales` thành view trên gold;
   2. bỏ `TableClassifier`;
   3. gold tự ép kiểu theo khái niệm;
   4. lúc này mới bỏ ép kiểu, ffill và lọc dòng tổng khỏi silver.

   Mốc chuẩn là gold v5 đạt 340/340 câu mẫu train.

## Lý do

Với một SME chưa từng gặp, tên cột không đáng tin. Thông tin đáng tin là khái niệm được gán qua README, vocabulary và hồ sơ giá trị, và gold là lớp duy nhất biết khái niệm. Silver không mất thông tin nên mọi diễn giải đều làm lại được và truy được về nguồn. Điều này cũng khớp với yêu cầu của spec Phase 1: không ép kiểu, khử trùng hay gộp dữ liệu một cách ngầm, và luôn giữ provenance.

Oracle độc lập là điều kiện để gate có ý nghĩa: một bộ kiểm dùng chung regex với pipeline sẽ bỏ sót đúng những nhãn mà pipeline cũng bỏ sót. Vì thế I3 dùng số học thay cho từ khoá.

## Phương án đã loại

- **Silver vẫn ép kiểu và bỏ dòng tổng như cũ, chỉ vá thêm từ khoá.** Mỗi SME mới lại cần một lần vá, và chính cách này đã sinh ra cả ba lỗi kể ở trên.
- **Silver gắn cờ `_row_kind`, gold quyết định.** Để gắn cờ, silver vẫn phải đoán cột nào là cột tên hàng, và ta lại quay về việc đoán theo tên cột.
- **Đưa code về các gói `values/` và `business_data/` như tài liệu cấu trúc cũ.** Cách này phải viết lại pipeline đang đạt 340/340 mà không sửa được lỗi nào. Tài liệu cấu trúc được cập nhật theo code.

## Hệ quả

- Quyền sở hữu module:

  | Gói | Chủ |
  |---|---|
  | `ingestion/`, `storage/`, `semantic/`, `resources/semantic/` | nhóm Business data |
  | `testing/` (oracle, gate) | nhóm Tích hợp |
  | `resources/` từ điển câu hỏi | nhóm Question preprocessing |

- Cần đo thời gian dựng gold, kể cả UDF, trên SME lớn nhất để chắc nằm trong ngân sách 6 giờ.

> [!INFO] **Agent Attribution**
> ADR này được soạn bởi **Claude Code (Claude Opus 5.5)** ngày 2026-11-11, sau phiên grilling về tổng quát hoá cleaning cho mọi SME.
