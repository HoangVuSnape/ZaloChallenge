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
| Phần trăm thay đổi, tăng trưởng | so với kỳ trước; giảm thì ra số âm |
| Chênh lệch, hơn / kém, tăng / giảm bao nhiêu (số, không phải %) | kỳ hỏi − kỳ so: ít hơn ra số âm |
| Doanh thu theo nhóm khách | theo cột nhóm khách. Đơn khách vãng lai không thuộc nhóm nào. Tỉ trọng chia cho doanh thu cả shop |

## 2. Thời gian
| Cách nói | Nghĩa |
|---|---|
| Ngày X, hôm nay, hôm qua | chỉ trong ngày đó |
| Đến hết ngày X, tính đến hôm nay | tính mọi phát sinh từ đầu dữ liệu đến hết ngày đó |
| N ngày gần nhất | N ngày liền nhau kể cả hôm nay |
| Tuần | bắt đầu thứ Hai. Tuần này: từ thứ Hai đến hết hôm nay. Tuần trước: cả tuần liền trước |
| Tháng này | từ ngày 1 đến hết hôm nay. So với tháng trước thì lấy cùng số ngày: từ ngày 1 đến hết ngày trùng số với hôm nay; tháng trước không có ngày đó thì đến hết tháng trước |
| Từ đầu năm, từ đầu năm tới nay | từ 01/01 năm nay đến hết hôm nay |
| Tháng M, quý Q không ghi năm | của năm nay nếu không sau hôm nay; sau hôm nay thì của năm trước |
| Ca sáng, ca chiều | theo giờ tạo đơn: ca sáng 06:00–13:59, ca chiều 14:00–21:59. So ca chiều với ca sáng: mốc là ca sáng |
| Tết năm Y, dịp Tết, mùa Tết | từ ngày dương của 23 tháng Chạp (năm âm Y − 1) đến hết mùng 10 tháng Giêng (năm âm Y) |

## 3. Xếp hạng
| Luật | Mặc định |
|---|---|
| Mặt hàng | món, hàng, sản phẩm cùng nghĩa với mặt hàng. Dòng Phí phục vụ không phải mặt hàng: không xếp hạng, không đếm. Vẫn tính vào doanh thu |
| Nhóm hàng | theo cột nhóm hàng, đúng tên nhóm câu hỏi nêu |
| Xác định khách | Shop có mã khách: mỗi mã khách là một khách; đơn không ghi mã (khách lẻ) không phải khách, không đếm và không xếp hạng. Shop không có mã khách: theo tên ghi trên đơn, hai tên chỉ khác cách viết là cùng một khách; đơn khách lẻ không tính |
| Bán chạy | theo số lượng quy về đơn vị cơ bản; bỏ đơn huỷ, trả |
| Giá trị trung bình một đơn | làm tròn về đồng, nửa đồng làm tròn lên |
| Nhân viên bán giỏi nhất | theo doanh thu của nhân viên trong kỳ, không theo số đơn |

## 4. Công nợ
| Luật | Mặc định |
|---|---|
| Đơn được tính vào nợ | đơn không huỷ; đơn trả hàng vẫn tính nếu còn nợ |
| Nợ một đơn tại ngày X | phần chưa trả của tổng đơn, tính các khoản trả đến hết ngày X. Còn nợ = cộng các đơn còn nợ > 0 |
| Nợ theo khách | xác định khách như §3. Đơn khách lẻ vẫn tính vào tổng nợ, nhưng không có dòng trong bảng nợ theo khách |
| Đơn COD, đơn bán qua sàn TMĐT | không phải khách nợ, kể cả khi chưa thu được tiền; bỏ khỏi công nợ và tuổi nợ |
| Tuổi nợ | số ngày tính từ ngày đặt. Đơn đặt hôm nay có tuổi nợ 0 ngày |
| Nợ thêm, trả nợ, thu nợ trong kỳ | nợ thêm: phần tổng đơn chưa trả ngay trong ngày mua, của đơn đặt trong kỳ. Trả nợ: các khoản trả sau ngày mua có ngày trả trong kỳ. Tiền trả cùng ngày mua là trả lúc mua |

## 5. Kho, nhập hàng, giá vốn
| Luật | Mặc định |
|---|---|
| Lãi gộp | doanh thu trừ số lượng nhân giá vốn ghi trên dòng bán |
| Tồn theo đơn vị lớn | list 2 số [số đơn vị lớn nguyên, số đơn vị cơ bản lẻ]; không có phần lẻ thì số thứ hai là 0 |
| Giá trị hàng tồn kho | tồn hết hôm nay của từng mặt hàng nhân giá vốn một đơn vị cơ bản ghi trong danh mục hàng; chỉ tính hàng còn tồn |
| Hiệu ứng tăng giá | so số lượng N ngày kể từ D (tính cả D) với N ngày ngay trước D |

## 6. Theo ngành
| Luật | Mặc định |
|---|---|
| Size M, size L | món có tên kết thúc bằng `(M)` hoặc `(L)`, không phân biệt hoa thường |
| Thuốc kê đơn | sản phẩm ghi kê đơn trong danh mục thuốc; còn lại là hàng không kê đơn. Tỉ lệ theo doanh thu |
| Doanh thu theo hoạt chất | các thuốc có hoạt chất ghi đúng như vậy trong danh mục. Thuốc phối hợp là một loại riêng |

## 9. Đáp án
| type | Format |
|---|---|
| number | JSON number, không đơn vị. Tiền là số nguyên VND |
| percent | JSON number là số phần trăm, không kèm ký hiệu % |
| date | `"YYYY-MM-DD"`; câu hỏi theo tháng: `"YYYY-MM"` |
| boolean | `true` / `false` |
| string | tên như trong dữ liệu, đủ dấu |
| list | mảng JSON, có thứ tự |
| table | `{"columns": [...], "rows": [[...], ...]}`, ô số là JSON number |

Bằng nhau ở tiêu chí câu hỏi thì xếp theo mã tăng dần, không có mã thì theo tên.
