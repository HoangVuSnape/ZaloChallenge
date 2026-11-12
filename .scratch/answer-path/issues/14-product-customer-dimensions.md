# 14: Dimension mới trên sản phẩm và khách hàng

**What to build:** Lọc và nhóm được theo các dimension: hoạt chất, size đồ uống, kê đơn hay không, nhóm khách, kênh bán, nhân viên, nhóm hàng. Nhóm câu này có khoảng 250 câu train.

**Blocked by:** 04; gold-cleaning 08 (`gold_product`, `gold_customer`, nằm ngoài effort này)

**Status:** ready-for-agent

- [ ] Mỗi dimension trên được khai báo trong catalog, có mô tả tiếng Việt và alias, và đọc từ cột gold.
- [ ] Entity index chứa thêm giá trị của các dimension này.
- [ ] Mỗi dimension có test trên gold tổng hợp.
- [ ] Số câu train có nhãn khớp (ticket 09) tăng lên, không câu nào tụt.
