# 09: Đo thời gian dựng gold

Type: task
Status: ready-for-agent
Blocked by: 03

**What to build:** Số đo thời gian ingestion + binding + dựng gold (kể cả UDF) cho mọi SME local, để biết phần chuẩn bị dữ liệu chiếm bao nhiêu trong ngân sách 6 giờ.

- [ ] Ghi giây/SME và SME lớn nhất (dev_003, khoảng 100k dòng) vào audit doc.
- [ ] Nếu vượt mức hợp lý, đề xuất cách giảm (cache, materialize theo nhu cầu) trong một ticket mới.
