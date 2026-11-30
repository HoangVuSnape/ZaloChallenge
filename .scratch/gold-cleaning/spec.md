# Gold cleaning: tổng quát hoá làm sạch dữ liệu cho mọi SME

Effort thực hiện [ADR 0003](../../docs/adr/0003_silver_lossless_gold_interprets.md): silver không mất thông tin, gold diễn giải theo khái niệm, invariant gate độc lập chạy trên 44 SME.

Nguồn sự thật cho hành vi là ADR 0003 và [gold spec](../../docs/01_architecture/cube_specs/08_gold_layer_spec.md) (§2: thứ tự 6 bước của gold). File này không chép lại các quyết định đó.

## Quy ước

- Ticket: `issues/NN-<slug>.md`, có các dòng `Type:`, `Status:`, `Blocked by:` ở đầu.
- Trước khi code: đặt `Status: claimed`. Khi xong: thêm `## Answer` (commit, kết quả gate/audit, việc còn lại), đặt `Status: resolved`, commit file ticket cùng commit với code.
- Mốc hồi quy: train 340/340 câu mẫu qua gold và qua `cube_sales` (`scripts/experiments/business_data/audit_all_smes.py`); public không crash, không thêm cờ mới.
- Không rẽ nhánh theo `biz_*` / `dev_*`; ngưỡng chỉ fit trên train; quy tắc rút ra từ public test phải có test dữ liệu tổng hợp.

## Thứ tự

01, 02 xong. 03, 04, 05, 07, 08 làm song song được. 06 chờ 03, 04, 05. 09 chờ 03.
