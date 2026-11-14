---
id: "cube_spec_00_overview_and_roadmap"
title: "Semantic Cube Architecture — Tổng Quan & Lộ Trình Phân Tách Các Khối Phân Tích Ngữ Nghĩa"
category: "architecture"
status: "approved"
last_updated: "2026-11-08"
author: "Antigravity & Pair Architect"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
source_ref: "EntSQL 2606.03363; dbt MetricFlow; Cube.js; Zalo Rulebook §1-§10; 00_documentation_guidelines.md"
tags:
  - semantic-cube
  - architecture
  - metric-layer
  - roadmap
  - olap
  - zalo-ai-challenge
---

# Semantic Cube Architecture — Tổng Quan & Lộ Trình Phân Tách Các Khối Ngữ Nghĩa

## 1. Mục Tiêu (Objective)
Tài liệu này đóng vai trò là **Bản đồ tổng thể (Master Blueprint)** phân tách toàn bộ Tầng Semantic Cube thành **6 hướng phân tích chuyên biệt**. Mỗi hướng giải quyết một nhóm nghiệp vụ cốt lõi, gắn chặt với các điều khoản trong **Zalo Rulebook** và cấu trúc dữ liệu thực tế của 30 doanh nghiệp (Train) cùng 14 doanh nghiệp (Public Test).

---

## 2. Bối Cảnh & Sự Cần Thiết Phân Tách Modular

Trong cuộc thi DataMate (Zalo AI Challenge), dữ liệu từ các phần mềm POS/ERP của doanh nghiệp nhỏ và vừa (SME) có độ phân mảnh rất lớn:
- **128 tệp tin, 339 bảng tính** với hàng trăm biến thể tên cột khác nhau.
- Các câu hỏi thi trải dài trên **5 miền nghiệp vụ chính**:
  1. *Doanh thu & Đơn hàng* (chiếm ~55% số lượng câu hỏi).
  2. *Sản phẩm, Giá vốn & Lãi gộp* (chiếm ~20%).
  3. *Khách hàng & Công nợ* (chiếm ~12%).
  4. *Kho & Nhập hàng* (chiếm ~8%).
  5. *Câu hỏi bẫy / Không thể trả lời (Abstain)* (chiếm ~5%).

Nếu dồn tất cả nghiệp vụ vào một View khổng lồ ("God View"):
- View sẽ bị phình to, JOIN quá nhiều bảng không cần thiết, làm giảm hiệu năng DuckDB.
- Khó quản lý các SME bị khuyết bảng (ví dụ SME chỉ có bán hàng nhưng không có kho hay công nợ).
- Fast-Path và LLM dễ bị nhầm lẫn giữa các độ đo (Measures) khác miền.

> [!IMPORTANT]
> **Giải pháp kiến trúc:** Tách nhỏ Tầng Semantic Cube thành **4 Khối Đo Lường Độc Lập** + **2 Khung Hạ Tầng Ngữ Nghĩa**:
> 1. `01_sales_and_revenue_cube.md`: Khối Bán hàng & Doanh thu (`cube_sales`).
> 2. `02_product_and_profitability_cube.md`: Khối Sản phẩm, Giá vốn & Lợi nhuận (`cube_products` & `cube_profit`).
> 3. `03_customer_and_debt_cube.md`: Khối Khách hàng & Công nợ (`cube_debt` & `cube_customers`).
> 4. `04_inventory_and_procurement_cube.md`: Khối Kho & Nhập hàng (`cube_inventory` & `cube_purchases`).
> 5. `05_capability_registry_and_abstain.md`: Khung Đăng ký Năng lực SME & Bộ phát hiện Từ chối (Abstain Guard).
> 6. `06_semantic_settings_and_yaml_schema.md`: Khai báo Cấu hình YAML, Synonyms tiếng Việt & Giao tiếp Hybrid Router.

---

## 3. Kiến Trúc Luồng Dữ Liệu Tổng Thể (End-to-End Pipeline)

```mermaid
flowchart TD
    subgraph RawData["1. Dữ Liệu Đã Clean (DuckDB)"]
        RawSales["fact_don_hang / fact_ban_hang"]
        RawPurchase["fact_nhap_hang"]
        RawInv["fact_ton_kho"]
        RawDebt["fact_so_no / phieu_thu"]
        DimProd["dim_san_pham / bang_gia"]
        DimCust["dim_khach_hang"]
        DimUnit["dim_quy_doi"]
    end

    subgraph SemanticCubes["2. Tầng Semantic Cubes (Dynamic Views)"]
        C1["cube_sales<br/>(Doanh thu chuẩn, SL cơ bản, Số đơn, Ca)"]
        C2["cube_products<br/>(Danh mục, Đơn vị chuẩn, Giá vốn, Lãi)"]
        C3["cube_debt<br/>(Công nợ, Tuổi nợ, Sàn TMĐT/COD loại trừ)"]
        C4["cube_inventory<br/>(Tồn lũy kế as_of_date, Cận hạn, Hết hạn)"]
    end

    RawSales & DimProd & DimUnit --> C1
    DimProd & DimUnit & RawSales --> C2
    RawSales & RawDebt & DimCust --> C3
    RawInv & RawPurchase & DimProd --> C4

    subgraph MetadataLayer["3. Tầng Năng Lực & Cấu Hình Ngữ Nghĩa"]
        YAML["config/semantic_cubes.yaml<br/>(Measures, Dimensions, Synonyms, Formulas)"]
        CapRegistry["Capability Registry<br/>(Đo lường năng lực thực tế của từng SME)"]
    end

    C1 & C2 & C3 & C4 -.-> CapRegistry
    YAML --> CapRegistry

    subgraph QueryEngine["4. Bộ Phân Luồng Lai (Hybrid Routing)"]
        Question["Câu hỏi tự nhiên + as_of_date"]
        FastPath["Fast-Path Router (0-LLM, < 1ms)<br/>Regex / Slot-Filling"]
        LLMPath["Slow-Path (LLM Text-to-Cube)<br/>Schema siêu ngắn ~150 tokens"]
        Abstain["Abstain Engine (+1 điểm PA)<br/>Từ chối khi SME thiếu dữ liệu"]
    end

    CapRegistry --> FastPath
    CapRegistry --> LLMPath
    CapRegistry --> Abstain

    FastPath -->|Khớp mẫu chuẩn| DuckDBQuery["Truy vấn DuckDB Views"]
    LLMPath -->|Ad-hoc / Teencode| DuckDBQuery
    DuckDBQuery --> FinalResult["Câu trả lời JSON / Trực quan"]
```

---

## 4. Ma Trận Đối Chiếu Giữa Các Khối Cube & Zalo Rulebook

| Khối Semantic Cube | View Tương Ứng | Điều Khoản Rulebook Áp Dụng | Các Độ Đo Trọng Tâm (Measures) | Chiều Phân Tích (Dimensions) |
| :--- | :--- | :--- | :--- | :--- |
| **Bán Hàng & Doanh Thu** | `cube_sales` | **§1** (Lọc đơn huỷ/trả), **§2** (Ca bán hàng), **§10** (Giảm giá dòng) | `doanh_thu_chuan`, `so_don`, `so_luong_co_ban`, `gia_tri_trung_binh_don` | `ngay_dat`, `thang`, `ca_ban_hang`, `ten_san_pham`, `ten_khach_hang`, `phuong_thuc_thanh_toan` |
| **Sản Phẩm & Lãi Gộp** | `cube_products`<br/>`cube_sales` | **§3** (Đơn vị tính cơ bản), **§10** (Quy đổi), Tính Lãi Gộp | `lai_gop`, `ty_suat_loi_nhuan`, `gia_von_co_ban`, `tong_sl_co_ban` | `ma_san_pham`, `ten_san_pham`, `nhom_hang`, `don_vi_co_ban`, `hoat_chat` (thuốc) |
| **Khách Hàng & Công Nợ** | `cube_debt`<br/>`cube_customers` | **§4** (Công nợ: Không tính COD & Sàn TMĐT) | `tien_con_no`, `da_thanh_toan`, `tong_tien_no`, `tuoi_no_ngay` | `ma_khach_hang`, `ten_khach_hang`, `nhom_khach_hang`, `phan_khuc_tuoi_no` |
| **Kho & Nhập Hàng** | `cube_inventory`<br/>`cube_purchases` | **§5** (Tồn kho lũy kế đến `as_of_date`, cảnh báo hạn dùng) | `ton_cuoi_ky`, `gia_tri_ton_kho`, `sl_nhap`, `tien_nhap_hang` | `ngay`, `ma_san_pham`, `nha_cung_cap`, `han_su_dung`, `trang_thai_han` |
| **Khung Năng Lực & Abstain** | `cube_catalog` | Quy định từ chối: Thiếu dữ liệu, hỏi tương lai, ngoài phạm vi | Flag boolean: `has_sales`, `has_profit`, `has_inventory`, `has_debt` | Danh sách SME ID, danh sách bảng, danh sách view khả dụng |
| **Cấu Hình & Cầu Nối** | `semantic_model` | Khớp từ vựng tiếng Việt, teencode, viết tắt | Metric dictionary, Dimension lookup, Prompt formatter | Synonyms, Grammars, SQL expressions, Granularities |

---

## 5. Lộ Trình Tài Liệu Kỹ Thuật Chi Tiết

Các file tài liệu chi tiết tiếp theo trong thư mục `docs/01_architecture/cube_specs/`:
1. `01_sales_and_revenue_cube.md`: Toàn diện về khối Bán hàng và Doanh thu chuẩn hoá.
2. `02_product_and_profitability_cube.md`: Toàn diện về Sản phẩm, Hệ số quy đổi đơn vị và Lãi gộp.
3. `03_customer_and_debt_cube.md`: Toàn diện về Khách hàng, Sổ nợ và Tuổi nợ.
4. `04_inventory_and_procurement_cube.md`: Toàn diện về Kho bãi, Nhập hàng và Hạn sử dụng.
5. `05_capability_registry_and_abstain.md`: Cơ chế kiểm toán năng lực từng SME và thuật toán từ chối câu hỏi.
6. `06_semantic_settings_and_yaml_schema.md`: Đặc tả file cấu hình YAML, ánh xạ từ đồng nghĩa tiếng Việt và cấp schema cho Fast-Path/LLM.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được biên soạn bởi **Antigravity (Gemini 3.8 Flash)** theo quy chuẩn `00_documentation_guidelines.md` vào ngày 2026-11-08.
