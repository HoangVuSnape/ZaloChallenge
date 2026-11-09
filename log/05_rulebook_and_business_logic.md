# Log 05: Soát Chiếu Rulebook & Ma Trận Nghiệp Vụ Kinh Doanh

> **Thời điểm khảo sát:** 2026-11-08 20:18:49  
> **Tài liệu đối chiếu:** `data/train/train/rulebook.md` vs `data/public_test/public_test/rulebook.md`

---

## 1. Phát Hiện Thay Đổi Quan Trọng: Train Rulebook vs Public Test Rulebook

`public_test/rulebook.md` đã được mở rộng mạnh mẽ so với bản `train/rulebook.md`:
- Số dòng tăng từ **142 dòng** lên **176 dòng** (+34 dòng quy tắc mới).
- Bổ sung **3 ngành hàng hoàn toàn mới** và các định nghĩa xếp hạng chuyên sâu:

### A. Ngành Mới 1: Sửa xe (Motorbike Repair)
- **Lượt xe / Phiếu:** Mỗi dòng sổ sửa xe là một lượt xe (một phiếu), tính cả phiếu bảo hành.
- **Tiền trung bình một phiếu:** Chỉ chia cho số phiếu **có thu tiền** (không tính phiếu bảo hành).
- **Quy ước từ ngữ:** 
  - `Nhớt` ghi trơn = nhớt máy (không phải nhớt láp).
  - `Ruột` ghi trơn = thay ruột mới (không phải vá).
  - `Sửa điện` không gồm thay bóng đèn hay ắc quy.
- **Khách quen:** Xe có từ 2 phiếu có thu tiền trong kỳ. Xác định theo **Biển số xe**.

### B. Ngành Mới 2: Mẹ và Bé (Baby Care)
- **Voucher / Điểm thưởng / Phí ship:** Luôn trả **số dương**. Cộng theo ngày hóa đơn, chỉ tính đơn không hủy không trả.
- **Số sữa, size bỉm:** Lấy theo cột Số / Size của danh mục; để trống thì không xếp vào size nào dù tên hàng có số.
- **Khách thành viên mới trong tháng:** Số khách có `Ngày đăng ký` trong tháng đó, kể cả chưa mua lần nào.

### C. Ngành Mới 3: Cửa Hàng Điện Thoại (Phone Store)
- **Thu máy cũ:** Tiền thu máy cũ **không** trừ vào doanh thu. Khách phải trả là tiền sau bớt và sau trừ máy cũ.
- **Trả góp:** Là đơn **ghi nợ**. Phần góp chưa trả là nợ; tiền góp mỗi kỳ là tiền khách trả nợ (thu nợ), không tính vào doanh thu.
- **Dòng máy & Hãng:** Dòng máy là phần tên đứng trước dung lượng `...GB`. Hãng = chữ đầu tên hàng (ví dụ: `iPhone` là hãng Apple).

---

## 2. Các Khái Niệm Xếp Hạng Mới Được Bổ Sung Ở Test Rulebook

| Khái niệm | Định nghĩa chính xác theo Rulebook |
|---|---|
| **Khách trung thành nhất** | Khách có **nhiều ngày có mua nhất** trong kỳ |
| **Khách sộp nhất** | Khách có **giá trị trung bình một đơn cao nhất**, chỉ xét khách có **từ 3 đơn trở lên** trong kỳ |
| **Khách hay đổi ý nhất** | Khách có **nhiều đơn huỷ nhất** trong kỳ |
| **Mặt hàng được ưa chuộng nhất** | Mặt hàng có mặt trong **nhiều đơn nhất** trong kỳ |
| **Nhân viên / Thợ chăm chỉ nhất** | Người có **nhiều ngày làm việc nhất** trong kỳ (ngày có ít nhất 1 đơn bán/làm) |
| **Ngày đắt khách nhất** | Ngày có **nhiều đơn nhất** trong kỳ |
| **Giờ cao điểm** | Khung **1 giờ tròn** có nhiều đơn nhất. Đáp án là **giờ bắt đầu khung**, type `number` |
| **Nhà cung cấp chính** | Nhà cung cấp có **nhiều phiếu nhập nhất** trong kỳ (khác NCC nhập nhiều tiền nhất) |
| **Topping ghi chung ô** | Món và topping là **hai mặt hàng bán riêng biệt**: số lượng và tiền topping tính vào topping |
