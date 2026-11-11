# 04: Quy ước file một nguồn và ffill theo khái niệm

Type: task
Status: ready-for-agent
Blocked by: —

**What to build:** Mọi quy ước "dòng này là gì" chỉ khai báo trong `vocabulary.yaml` → `conventions`; gold áp chúng theo thứ tự gold spec §2 (loại dòng không phải dữ liệu trước khi ffill).

- [ ] Thêm `conventions.repeated_header`: dòng có ≥ 50% ô có giá trị bằng (sau fold) tên cột của chính nó (dev_002).
- [ ] Gold loại header lặp và dòng tổng trước khi ffill.
- [ ] ffill trong gold cho các khái niệm thuộc grain order (suy từ `gold.yaml`), trong phạm vi một sheet.
- [ ] Đường gold không còn phụ thuộc regex dòng tổng trong `ingestion/cleaner.py` và `testing/invariants.py` (tắt hẳn ở silver thuộc 06).
- [ ] Test tổng hợp: header lặp giữa dữ liệu; dòng tổng nằm giữa nhóm có mã đơn ffill; nhãn tổng mới chỉ cần thêm vào YAML.
- [ ] Train 340/340; public không thêm cờ.
