# ADR-003: Chiến Lược Tối Ưu Hóa Điểm PA & Cơ Chế Từ Chối Trả Lời (Abstain Guard)

> **Mã:** ADR-003  
> **Trạng thái:** ACCEPTED  
> **Ngày phê duyệt:** 2026-11-07  
> **Người đề xuất:** Antigravity AI  
> **Phạm vi tác động:** Post-Processing Layer, Output Serializer, Calibration Guard  

---

## 1. Bối Cảnh & Vấn Đề (Context & Problem)

Quy định chấm điểm của cuộc thi DataMate dựa trên **Penalized Accuracy (PA)**:
$$PA = \frac{\text{Correct} - \text{Wrong}}{N}$$
Trong đó:
- **Câu trả lời đúng:** $+1$ điểm (khi và chỉ khi cả `type` và `answer` đều trùng khớp với ground truth).
- **Câu từ chối trả lời (`abstain`) hoặc thiếu dòng:** $0$ điểm.
- **Câu trả lời sai:** **$-1$ điểm**.
- **Cố trả lời một câu hỏi không thể trả lời (`unanswerable`):** **$-1$ điểm**.
- **Sai `type` dù số đúng:** **$-1$ điểm** (ví dụ: ra số `12.5` nhưng ghi `type: "number"` trong khi đáp án là `type: "percent"`).

Hệ quả toán học trực tiếp: **Trả lời bừa một câu có xác suất đúng < 50% sẽ làm giảm kỳ vọng điểm số của toàn bộ hệ thống!**

---

## 2. Quyết Định Được Lựa Chọn (Decision)

**Thiết lập Cơ Chế Bảo Vệ 3 Tầng: Chặn Lỗi Phạt Điểm (Execution Guards & Abstain Decider).**

```mermaid
flowchart TD
    SQL["SQL Result (Candidate Answer)"] --> G1["Guard 1: Type & Shape Check"]
    G1 -->|Fail| A1["Phát abstain (0 điểm)"]
    G1 -->|Pass| G2["Guard 2: Unanswerable Trigger Detection"]
    G2 -->|Phát hiện hỏi tương lai / thiếu cột| U["Phát unanswerable (+1 điểm cược)"]
    G2 -->|Dữ liệu hợp lệ| G3["Guard 3: Confidence Calibration"]
    G3 -->|P(correct) < 0.50| A2["Phát abstain (0 điểm an toàn)"]
    G3 -->|P(correct) >= 0.50| ANS["Phát đáp án chính thức (+1 điểm)"]
```

### Chi Tiết 3 Tầng Guard

1. **Guard 1: Kiểm Tra Hình Dạng & Ngoại Lệ Thực Thi (Execution Guard)**
   - Nếu SQL sinh lỗi cú pháp hoặc chạy sinh ra `NULL` trên câu hỏi scalar $\to$ Kích hoạt Fallback đường thứ hai (Pandas).
   - Nếu cả hai đường đều lỗi $\to$ **Phát ngay `type: "abstain"`** (nhận 0 điểm, không bị phạt −1).
   - Chặn tuyệt đối tình trạng exception làm văng chương trình (đảm bảo file `submission.jsonl` đủ đúng $N$ dòng).

2. **Guard 2: Bộ Nhận Diện Câu Hỏi Không Thể Trả Lời (`unanswerable`)**
   Dựa trên phân tích 366 câu `unanswerable` tại Log 04:
   - **Tương lai:** Câu hỏi nhắc tới mốc thời gian sau `as_of_date` (ví dụ `as_of_date` là tháng 5/2026 nhưng hỏi tháng 7/2026) $\to$ **Phát ngay `type: "unanswerable"`**.
   - **Thiếu cột thông tin:** Hỏi số điện thoại, email, địa chỉ, lợi nhuận gộp ở shop không có sổ giá vốn $\to$ **Phát ngay `type: "unanswerable"`**.
   - **Thiếu chi tiết mặt hàng:** Hỏi mặt hàng ở `biz_110` (chỉ có bảng hóa đơn tổng) $\to$ **Phát ngay `type: "unanswerable"`**.

3. **Guard 3: Chuẩn Hóa Định Dạng Đầu Ra (Strict Type Matching)**
   - Nếu câu hỏi chứa từ khóa "tỉ lệ", "phần trăm", "%" $\to$ Ép kiểu `type: "percent"`, giá trị là số thực làm tròn 2 chữ số thập phân (`2.08`).
   - Nếu câu hỏi là "ai", "mặt hàng gì", "nhân viên nào" $\to$ Ép kiểu `type: "string"`.
   - Nếu câu hỏi là "ngày nào", "hôm nào" $\to$ Ép kiểu `type: "date"` với chuỗi `YYYY-MM-DD`.
   - Nếu câu hỏi có/không $\to$ Ép kiểu `type: "boolean"`.

---

## 3. Vì Sao Quyết Định Này Cần Thiết (Rationale)
- Tránh được "bẫy tự tin thái quá" của LLM.
- Trong các bài thi có cơ chế phạt −1 điểm, đội chiến thắng luôn là đội biết **từ chối đúng lúc các câu hỏi nghi ngờ** thay vì cố gắng trả lời 100% câu hỏi.
- Bảo đảm tính an toàn tuyệt đối khi chạy trên tập Private Test ẩn.
