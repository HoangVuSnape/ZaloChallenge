# 11: Nối model thật và vòng chạy runtime

**What to build:** `predict.sh` chạy không cần đối số:

1. đọc danh sách câu hỏi;
2. dựng gold cho từng SME;
3. với mỗi câu, gọi model thật với decoding có ràng buộc, rồi ghi ngay vào submission và log.

Có deadline toàn cục cho cả lần chạy.

**Blocked by:** 10

**Status:** ready-for-agent

- [ ] Adapter engine dùng structured output; backend chọn theo kết quả prototype.
- [ ] `models/manifest.toml` có ít nhất một model ứng viên với đủ trường, và bộ kiểm tra lúc khởi động (ADR 0002) chạy được.
- [ ] Vòng runtime ghi submission theo kiểu append + flush, mỗi câu một bản ghi log. Câu nào gặp exception thì abstain, các câu sau vẫn chạy tiếp.
- [ ] Gần hết deadline thì các câu còn lại được abstain, không bỏ trống.
- [ ] Decoding greedy, seed cố định. Tham số mặc định (model, trần `reasoning`, k, ngân sách token) đặt trong `predict.sh`.
- [ ] Chạy offline hoàn toàn, không truy cập mạng.
- [ ] Chạy được trên một SME train ở máy dev, có ghi lại số giây/câu đo được.
