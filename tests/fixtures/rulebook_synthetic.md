# Rulebook tổng hợp cho test

Viết lại ngắn gọn, chỉ giữ các dòng mà `metrics.yaml`, resolver thời gian và formatter tra cứu.

## 1. Đơn hàng và doanh thu
| Luật | Mặc định |
|---|---|
| Đơn tính vào doanh thu | đơn không huỷ và không trả hàng; trả một phần cũng bỏ cả đơn. Đơn đang giao vẫn tính |
| Đơn bị huỷ | đơn có trạng thái huỷ. Đơn trả hàng không phải đơn huỷ |
| Số đơn | chỉ đếm đơn không huỷ không trả |
| Doanh thu một đơn | tổng thành tiền các dòng hàng; không trừ giảm giá trên cả đơn, không cộng thuế VAT |
| Tỉ lệ đơn huỷ trong kỳ | đơn huỷ chia mọi đơn đặt trong kỳ, mọi trạng thái |

## 2. Thời gian
| Cách nói | Nghĩa |
|---|---|
| Ngày X, hôm nay, hôm qua | chỉ trong ngày đó |
| Đến hết ngày X, tính đến hôm nay | tính mọi phát sinh từ đầu dữ liệu đến hết ngày đó |
| N ngày gần nhất | N ngày liền nhau kể cả hôm nay |
| Tuần | bắt đầu thứ Hai. Tuần này: từ thứ Hai đến hết hôm nay. Tuần trước: cả tuần liền trước |
| Tháng này | từ ngày 1 đến hết hôm nay |
| Từ đầu năm, từ đầu năm tới nay | từ 01/01 năm nay đến hết hôm nay |
| Tháng M, quý Q không ghi năm | của năm nay nếu không sau hôm nay; sau hôm nay thì của năm trước |
| Tết năm Y, dịp Tết, mùa Tết | từ ngày dương của 23 tháng Chạp (năm âm Y − 1) đến hết mùng 10 tháng Giêng (năm âm Y) |

## 3. Xếp hạng
| Luật | Mặc định |
|---|---|
| Bán chạy | theo số lượng quy về đơn vị cơ bản; bỏ đơn huỷ, trả |
| Giá trị trung bình một đơn | làm tròn về đồng, nửa đồng làm tròn lên |

## 5. Kho, nhập hàng, giá vốn
| Luật | Mặc định |
|---|---|
| Lãi gộp | doanh thu trừ số lượng nhân giá vốn ghi trên dòng bán |

## 9. Đáp án
| type | Format |
|---|---|
| number | JSON number, không đơn vị. Tiền là số nguyên VND |
| percent | JSON number là số phần trăm, không kèm ký hiệu % |
