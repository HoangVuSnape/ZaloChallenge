# 10: Gate kiểm cả header đơn và bảng trả hàng

Type: task
Status: ready-for-agent
Blocked by: 05

**What to build:** Invariant gate (05) hiện chỉ đối chiếu nguồn dòng hàng. Mở rộng oracle và gate sang nguồn header đơn (`gold_order`) và bảng trả hàng, để lỗi ở đó (ví dụ dòng `tổng dd/mm` trong cột mã đơn của danh sách hoá đơn dev_010) cũng bị bắt.

- [ ] Oracle đọc nguồn header: số đơn kỳ vọng sau khi bỏ header lặp và dòng tổng (theo nhãn và theo số học trên cột tiền đơn).
- [ ] Gate: số đơn gold so với oracle (hợp mã từ header và dòng hàng), mã đơn bịa / thiếu, đơn trả hàng theo bảng trả hàng.
- [ ] Oracle vẫn không import `datamate.*`; test tổng hợp cho header có dòng tổng ngày.
- [ ] Cập nhật baseline; không thêm cờ ngoài những cờ giải thích được trong `## Answer`.
