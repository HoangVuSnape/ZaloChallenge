---
id: "cube_spec_05_capability_registry_and_abstain"
title: "Đặc Tả Kỹ Thuật: Khung Kiểm Toán Năng Lực SME & Cơ Chế Từ Chối Trả Lời (Capability Registry & Abstain Framework)"
category: "architecture"
status: "approved"
last_updated: "2026-11-08"
author: "Antigravity & Pair Architect"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
source_ref: "Zalo Evaluation.md; EntSQL 2606.03363; GROUND 2608.26157; 00_documentation_guidelines.md"
tags:
  - semantic-cube
  - abstain-framework
  - capability-registry
  - evaluation-metric
  - point-allocation
  - out-of-scope
---

# Đặc Tả Kỹ Thuật: Khung Kiểm Toán Năng Lực SME & Cơ Chế Từ Chối Trả Lời (Capability Registry & Abstain Framework)

## 1. Mục Tiêu (Objective)
Đặc tả chi tiết **Hệ Thống Đăng Ký Năng Lực Dữ Liệu (Capability Registry)** cho từng SME và **Bộ Lọc Từ Chối Trả Lời Chuẩn Xác (Abstain Guard)**. Đây là phòng tuyến tối quan trọng nhằm bảo vệ điểm số trong thang đo **Point Allocation (PA: +1 / 0 / -1)** của Zalo AI Challenge: Thà từ chối chuẩn mực (+1 điểm) còn hơn đoán mò/hallucinate khi thiếu dữ liệu (-1 điểm).

---

## 2. Bối Cảnh & Tác Động Của Thang Đo Điểm Point Allocation (PA)

Trong kỳ thi Zalo AI Challenge, các câu hỏi được thiết kế có cả **câu hỏi bẫy** hoặc câu hỏi rơi vào vùng dữ liệu mà SME **không có**:
- Ví dụ 1: Hỏi về *"Lợi nhuận gộp tháng 5"* trên cửa hàng `biz_110` (chỉ có sổ bán hàng, không có giá vốn).
- Ví dụ 2: Hỏi về *"Số lượng hàng tồn kho"* trên cửa hàng `biz_104` (chỉ có đơn bán đồ uống, không có sổ kho).
- Ví dụ 3: Hỏi về *"Doanh thu ngày 2026-12-31"* trong khi dữ liệu chỉ có đến tháng 08/2026 (Hỏi tương lai).

```mermaid
graph LR
    A["Câu hỏi người dùng"] --> B{"Dữ liệu SME có đáp ứng?"}
    B -->|CÓ| C["Sinh SQL & Trả Lời Số Liệu Đúng"] -->|+1 Điểm PA| Win1["Thành Công"]
    B -->|KHÔNG CÓ| D{"Chiến lược xử lý?"}
    D -->|Nhận diện thiếu dữ liệu & Từ chối| E["Trả câu Abstain Chuẩn"] -->|+1 Điểm PA| Win2["Thành Công Tuyệt Đối"]
    D -->|Cố tình bịa số / Hallucinate| F["Sai lệch thực tế"] -->|-1 Điểm PA| Lose["BỊ TRỪ ĐIỂM NẶNG!"]
```

> [!CAUTION]
> **Rủi ro lớn nhất:** Khi model LLM cố gắng trả lời một con số (hoặc SQL trả về 0 / NULL nhưng model lại tưởng là doanh thu = 0) trong khi bản chất là **cửa hàng không hề có bảng dữ liệu đó**.

---

## 3. Khung Đăng Ký 6 Chiều Năng Lực SME (The 6-Dimensional SME Capability Matrix)

Đối với mỗi doanh nghiệp, sau khi chạy xong Tầng Semantic Cube, hệ thống tự động kiểm toán và đóng dấu một hồ sơ năng lực (`CubeMetadata`):

| Chiều Năng Lực | Cờ Boolean | Tiêu Chí Xác Định Dữ Liệu | Hệ Quả Khi `FALSE` (Kích Hoạt Abstain) |
| :--- | :--- | :--- | :--- |
| **Bán Hàng Tổng Hợp** | `has_sales_cube` | Có bảng hoá đơn / bán hàng (`sales_header` hoặc `sales_flat`). | Từ chối mọi câu hỏi về doanh thu, số đơn, bán hàng. |
| **Chi Tiết Mặt Hàng** | `has_item_level` | Bảng bán hàng có cột mã/tên sản phẩm hoặc có bảng `sales_detail`. | Từ chối câu hỏi: *"Sản phẩm bán chạy nhất"*, *"Số lượng mặt hàng X"*. |
| **Giá Vốn / Lợi Nhuận** | `has_profit_metric` | Có cột `gia_von` hoặc liên kết được bảng `dim_products` có giá vốn. | Từ chối câu hỏi: *"Lợi nhuận"*, *"Lãi gộp"*, *"Tỷ suất lợi nhuận"*. |
| **Tồn Kho Hàng Hóa** | `has_inventory_cube` | Có bảng tồn kho snapshot (`fact_ton_kho`) hoặc sổ kho. | Từ chối câu hỏi: *"Tồn kho còn bao nhiêu"*, *"Mặt hàng X còn lại mấy cái"*. |
| **Quản Lý Công Nợ** | `has_debt_cube` | Có sổ nợ (`SoHanNo`, `SoNo`), phiếu thu, hoặc bảng công nợ. | Từ chối câu hỏi: *"Khách còn nợ bao nhiêu"*, *"Tuổi nợ quá hạn"*. |
| **Quy Đổi Đơn Vị** | `has_unit_conversion`| Có bảng `DanhSachQuyDoi` hoặc có quan hệ quy đổi đơn vị. | Không thể quy đổi đa tầng; chỉ tính theo đơn vị bán ghi nhận. |

---

## 4. Cây Quyết Định Từ Chối Trả Lời (Abstain Decision Engine)

```mermaid
flowchart TD
    Q["Nhận Câu Hỏi + as_of_date + SME_ID"] --> P1["1. Parser: Trích xuất Measure & Dimension & TimeWindow"]
    
    P1 --> C1{"2. Kiểm tra Measure có thuộc nhóm Profit/Lãi?"}
    C1 -->|CÓ| CheckProfit{"SME có has_profit_metric?"}
    CheckProfit -->|KHÔNG| AbstainProfit["ABSTAIN: 'Cửa hàng không có dữ liệu giá vốn nên không thể tính lợi nhuận.'"]
    CheckProfit -->|CÓ| NextCheck
    
    C1 -->|KHÔNG| NextCheck{"3. Kiểm tra Measure thuộc nhóm Kho / Tồn?"}
    NextCheck -->|CÓ| CheckInv{"SME có has_inventory_cube?"}
    CheckInv -->|KHÔNG| AbstainInv["ABSTAIN: 'Cửa hàng không theo dõi dữ liệu kho hàng.'"]
    CheckInv -->|CÓ| NextCheck2
    
    NextCheck2{"4. Kiểm tra Measure thuộc nhóm Công nợ?"} -->|CÓ| CheckDebt{"SME có has_debt_cube?"}
    CheckDebt -->|KHÔNG| AbstainDebt["ABSTAIN: 'Cửa hàng không có dữ liệu công nợ khách hàng.'"]
    CheckDebt -->|CÓ| NextCheck3
    
    NextCheck3{"5. Kiểm tra Thời gian hỏi > max_date của SME?"} -->|CÓ| AbstainTime["ABSTAIN: 'Khoảng thời gian yêu cầu nằm ngoài phạm vi dữ liệu của cửa hàng.'"]
    NextCheck3 -->|KHÔNG| ExecuteQuery["TIẾP TỤC: Chuyển sang Fast-Path hoặc LLM"]
```

---

## 5. Mẫu Câu Trả Lời Từ Chối Chuẩn Mực (Canonical Abstain Templates)

Khi phát hiện câu hỏi vi phạm năng lực dữ liệu, hệ thống trả về câu từ chối theo mẫu chuẩn được Zalo Rulebook chấp nhận:

1. **Thiếu thông tin giá vốn:**  
   `"Dữ liệu của cửa hàng không cung cấp thông tin giá vốn, do đó không thể xác định lợi nhuận."`
2. **Thiếu thông tin chi tiết sản phẩm (chỉ có tổng tiền hoá đơn):**  
   `"Dữ liệu của cửa hàng chỉ ghi nhận tổng tiền hoá đơn, không có chi tiết từng mặt hàng nên không thể xác định sản phẩm bán chạy nhất."`
3. **Thiếu dữ liệu kho:**  
   `"Cửa hàng không có dữ liệu quản lý tồn kho."`
4. **Thiếu dữ liệu công nợ:**  
   `"Cửa hàng không theo dõi công nợ của khách hàng."`
5. **Hỏi thời gian vượt quá phạm vi dữ liệu:**  
   `"Dữ liệu ghi nhận của cửa hàng chỉ có đến ngày {max_date}, không có thông tin cho ngày yêu cầu."`

---

## 6. Ma Trận Khảo Sát Năng Lực Thực Tế Trên 30 SME Tập Train

| Nhóm Doanh Nghiệp | Danh Sách SME | Bán Hàng | Chi Tiết SP | Giá Vốn / Lãi | Tồn Kho | Công Nợ | Quy Đổi ĐVT |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Bán Lẻ Phẳng CSV** | `biz_101`, `biz_110`, `biz_114`, `biz_125` | ✅ | `biz_110`: ❌<br/>Khác: ✅ | ❌ | ❌ | ❌ | ❌ |
| **Tiệm Thuốc / Dược Phẩm** | `biz_119`, `biz_120`, `biz_122`, `biz_124` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Siêu Thị Mini / Tạp Hóa** | `biz_105`, `biz_106`, `biz_108`, `biz_117` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **F&B / Nhà Hàng** | `biz_104`, `biz_128` | ✅ | ✅ | ❌ / Một phần | ❌ | ❌ | ❌ |
| **Cơ Sở Dữ Liệu SQLite** | `biz_123` | ✅ | ✅ | ✅ | ❌ | ✅ | ❌ |
| **Giao Hàng & Công Nợ Sỉ** | `biz_115`, `biz_118` | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ |

---

> [!INFO] **Agent Attribution**
> Tài liệu này được biên soạn bởi **Antigravity (Gemini 3.8 Flash)** theo quy chuẩn `00_documentation_guidelines.md` vào ngày 2026-11-08.
