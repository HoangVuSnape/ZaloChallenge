# 09: Đo thời gian dựng gold

Type: task
Status: resolved
Blocked by: 03

**What to build:** Số đo thời gian ingestion + binding + dựng gold (kể cả UDF) cho mọi SME local, để biết phần chuẩn bị dữ liệu chiếm bao nhiêu trong ngân sách 6 giờ.

- [x] Ghi giây/SME và SME lớn nhất (dev_003, khoảng 100k dòng) vào audit doc.
- [x] Nếu vượt mức hợp lý, đề xuất cách giảm (cache, materialize theo nhu cầu) trong một ticket mới.

## Answer

- Script: `scripts/experiments/business_data/time_gold_build.py train public_test`. Mỗi SME đo từng pha trong một kết nối DuckDB mới: ingest → `load_silver` → `bind_sme` → `build_gold` (gồm `gold_product`/`gold_customer` của ticket 08) → cube. Số liệu ở `data/derived/gold_timing/<split>.json`; bảng tóm tắt ở `docs/04_experiments/11_all_sme_pipeline_audit.md` §10, mục "Thời gian dựng gold".
- Train: 30 SME, 482 s, trung bình 16,1 s/SME; lâu nhất biz_130 35,9 s. Public: 14 SME, 218 s, trung bình 15,5 s; lâu nhất dev_008 54,9 s, còn dev_003 (168k dòng silver) 33,6 s.
- Thời gian nằm ở bind (kiểm giá trị cột) và gold (ép kiểu); cả hai gọi UDF Python `vn_number`/`vn_date` cho từng ô. Ingest ≤ 5,6 s, `load_silver` < 0,3 s.
- Một split cỡ public tốn khoảng 4 phút, tức khoảng 1% ngân sách 6 giờ; 30–50 SME thì 8–15 phút. Không vượt mức hợp lý nên **không mở ticket tối ưu**. Ghi sẵn trong audit doc ba cách giảm nếu sau này cần (UDF chỉ cho ô `TRY_CAST` không đọc được, parse theo giá trị riêng biệt, cache gold theo SME).
- Lưu ý: lần đo chạy trên máy dev, có lúc chạy song song với một probe ngắn, nên số đo có thể cao hơn thực tế một chút.
