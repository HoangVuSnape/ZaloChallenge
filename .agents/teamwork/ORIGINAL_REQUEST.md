# Original User Request

## Approved Task Prompt — 2026-11-09T08:22:32Z

Điều tra nguyên nhân gây mất dữ liệu tiền xử lý (như lỗi '3 quả' thành NaN), rà soát quy trình lọc 386,276 dòng dữ liệu thô, sửa lỗi pipeline tiền xử lý để bảo toàn dữ liệu hợp lệ và xây dựng bộ kiểm định chất lượng (data validation / auditing) chặt chẽ.

Working directory: e:\Competitions\ZaloChallenge
Integrity mode: development

## Reference Material
- Notebook: `E:\Competitions\ZaloChallenge\notebook\05_visualize_before_after_cleaning.ipynb`
- Image report: `C:/Users/HoangVuSnape/.gemini/antigravity/brain/7c6d9118-eaa9-4f9c-9f34-9e88d4539a83/.user_uploaded/media_1794212147012_e4824cc0.png`

## Requirements

### R1. Điều tra và xác định nguyên nhân mất dữ liệu
Tìm ra nguyên nhân gốc rễ dẫn đến việc mất dữ liệu và các trường hợp parse số lượng bị NaN (điển hình như trường hợp '3 quả' bị thành NaN trong notebook `05_visualize_before_after_cleaning.ipynb`) cùng các mẫu dữ liệu số lượng/đơn vị tương tự.

### R2. Rà soát quy trình lọc 386,276 dòng thô
Kiểm tra chi tiết logic lọc dòng tổng / dòng rác đã loại bỏ 386,276 dòng (chiếm 9.66% dữ liệu thô), xác định xem có dòng dữ liệu hợp lệ nào bị lọc nhầm không và lập danh sách/thống kê các trường hợp lọc nhầm (false positives) nếu có.

### R3. Sửa lỗi trực tiếp trong pipeline tiền xử lý
Cập nhật code pipeline tiền xử lý để khắc phục triệt để lỗi parse số lượng (giữ lại và trích xuất đúng các giá trị như '3 quả', '1 chai', '2 lốc', v.v. thay vì NaN) và điều chỉnh quy tắc lọc dòng để bảo toàn dữ liệu hợp lệ.

### R4. Xây dựng bộ kiểm định chất lượng dữ liệu (Data Validation / Auditing Suite)
Xây dựng bộ công cụ / kịch bản kiểm định chất lượng dữ liệu tự động có thể chạy lại độc lập cho toàn bộ pipeline, kiểm tra tính toàn vẹn dữ liệu, tỷ lệ NaN bất thường trên các cột, tính hợp lệ của việc lọc dòng, và tính nhất quán giữa dữ liệu trước và sau tiền xử lý.

## Acceptance Criteria

### Điều tra và Rà soát (Investigation & Audit)
- [ ] Có tài liệu/báo cáo phân tích chỉ rõ nguyên nhân gốc rễ khiến "3 quả" và các định dạng số lượng tương tự bị chuyển thành NaN trong pipeline.
- [ ] Có báo cáo phân tích việc lọc 386,276 dòng, định lượng số lượng và tỷ lệ các dòng hợp lệ bị lọc nhầm (false positives), kèm ví dụ cụ thể minh họa các nhóm bị lọc nhầm.

### Sửa lỗi Pipeline (Pipeline Fix)
- [ ] Pipeline tiền xử lý sau khi cập nhật trích xuất thành công số lượng cho trường hợp "3 quả" và các đơn vị tương tự ('chai', 'hộp', 'lốc', 'thùng', v.v.) mà không sinh ra NaN ngoài ý muốn.
- [ ] Pipeline không còn loại bỏ nhầm các dòng dữ liệu hợp lệ đã được xác định trong báo cáo rà soát.

### Bộ kiểm định chất lượng dữ liệu (Data Validation Suite)
- [ ] Bộ kịch bản kiểm định chạy tự động không có lỗi và xuất ra báo cáo tóm tắt chất lượng dữ liệu (data quality report).
- [ ] Bộ kiểm định tự động kiểm tra và xác nhận tỷ lệ mất dữ liệu bất thường (NaN trên các trường bắt buộc có giá trị) đạt mức 0% đối với các mẫu có thể trích xuất.
- [ ] Bộ kiểm định có cơ chế kiểm tra và phát hiện sự sụt giảm bất thường về số lượng dòng hoặc sai lệch giữa dữ liệu trước và sau tiền xử lý.

## User Directive — 2026-11-09T10:04:36Z

Người dùng thấy quá trình tạo nhiều subagents (hiện đã tới ~14 subagents) và chạy lâu. Người dùng yêu cầu:
- Giới hạn tối đa không tạo quá 15 subagents.
- Tinh giản quy trình, đẩy nhanh tiến độ hoàn tất: nhanh chóng hoàn thiện Milestone 4 (chạy kiểm định tổng hợp, cập nhật notebook 05_visualize_before_after_cleaning.ipynb đối chiếu case 3 và xuất báo cáo kết quả cuối cùng). Không tạo thêm các subagent rà soát dư thừa.
