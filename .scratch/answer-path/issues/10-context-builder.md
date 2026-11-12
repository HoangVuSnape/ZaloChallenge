# 10: Context builder và schema theo câu

**What to build:** Với mỗi câu hỏi, code tất định dựng prompt nằm trong ngân sách token và sinh JSON schema riêng cho câu đó. Prompt gồm:

- available catalog: YAML tiếng Việt, kèm alias;
- profile SME: khoảng ngày có data, các bảng dùng được;
- entity candidate;
- đoạn rulebook liên quan;
- few-shot: các câu train gần nhất, kèm metric query của chúng.

**Blocked by:** 04, 09

**Status:** ready-for-agent

- [ ] Phần catalog đưa vào prompt được lọc tất định theo availability của SME. Measure hoặc dimension không khả dụng thì không có trong prompt và không có trong `enum` của schema.
- [ ] Schema đặt trường `reasoning` trước metric query; trần token của `reasoning` là tham số. Các `enum` sinh từ available catalog và entity candidate.
- [ ] Few-shot lấy từ pool nhãn của ticket 09, loại câu của business đang hỏi và của business holdout. Phương pháp chọn few-shot là tham số; mặc định là lexical, để không cần thêm model.
- [ ] Prompt không chứa sample rows hay bảng thô. Có kiểm tra ngân sách token, có báo độ dài thực tế, và khi vượt ngân sách thì cắt bớt theo thứ tự ưu tiên đã định.
- [ ] Test:
  - SME chỉ có data bán hàng thì không thấy measure tồn kho hay công nợ trong prompt;
  - schema từ chối giá trị nằm ngoài danh sách candidate.
