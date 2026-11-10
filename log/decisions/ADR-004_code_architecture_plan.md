# ADR-004: Kiến Trúc Code & Thiết Kế Module Hệ Thống DataMate (`src/zalochallenge`)

> **Trạng thái:** ACCEPTED  
> **Ngày phê duyệt:** 2026-11-07  
> **Tác giả:** Antigravity Architect  
> **Liên kết tham chiếu:**  
> - [ADR-001: Hybrid Canonical Semantic Layer](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-001_hybrid_canonical_semantic_layer.md)  
> - [ADR-002: Data Cleaning & Header Pruning Pipeline](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-002_data_cleaning_and_header_pruning_pipeline.md)  
> - [ADR-003: PA Scoring & Abstention Framework](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-003_pa_scoring_and_abstention_framework.md)  
> - [System Blueprint 9 Tiers](file:///e:/Competitions/ZaloChallenge/docs/01_architecture/00_system_blueprint.md)  

---

## 1. Bối Cảnh & Ràng Buộc Kỹ Thuật (Context & Constraints)

Dựa trên kết quả khảo sát toàn diện 30 doanh nghiệp (`biz_101` – `biz_130`), 21 file CSV, 1 database SQLite và hơn 130 sheet Excel trong 3 Notebook khảo sát thực nghiệm (`01_explore_and_visualize.ipynb`, `02_deep_dive_train_data.ipynb`, `03_csv_and_sql_deep_dive.ipynb`), hệ thống phải giải quyết đồng thời các thách thức sau:

1. **Ràng buộc phần cứng & thi đấu:**
   - **Offline hoàn toàn (`--network none`)**, `/data` mount ở chế độ **read-only**.
   - **Tổng tham số mô hình cộng dồn $\le$ 15B** (bao gồm Generator 8B + Verifier 4B + Embedder/Reranker ~1.2B = 13.4B).
   - **Thời gian suy luận tối đa 6 giờ** cho toàn bộ Private Test trên 2 × RTX 5090 (64GB VRAM, 512GB RAM).
   - **Hàm mục tiêu Penalized Accuracy (PA):** Đúng $= +1$, Sai $= -1$, Bỏ phiếu trắng (`abstain`) $= 0$. Một lỗi sai sẽ xóa sạch điểm của một câu đúng.

2. **Dữ liệu thực tế cực kỳ bẩn & đa dạng (7 Archetypes):**
   - Header lệch dòng (Row 0 là tiêu đề báo cáo, Row 2 là header cột thực sự — ví dụ `biz_112`, `biz_105`).
   - Hàng rác "Cộng ngày" (429 dòng trong `biz_110` khiến doanh thu bị nhân đôi nếu không lọc).
   - Ô gộp (merged cells), số định dạng tiếng Việt (`"1.500.000,00"`), ngày tháng lẫn lộn (chuỗi, Excel serial float `45717.0`, âm lịch).
   - Nhiều định dạng khác nhau: `.xlsx`, `.csv`, `.sqlite`.

3. **Yêu cầu kiến trúc phần mềm:**
   - **Tính cô lập & module hóa cao:** Mỗi tầng chịu trách nhiệm cho một biến đổi dữ liệu duy nhất, có hợp đồng dữ liệu (`Data Contracts`) chặt chẽ.
   - **Deterministic First:** Làm sạch, khử nhiễu, liên kết bảng, và chuẩn hóa bằng code thuần (Python + DuckDB) trước khi LLM nhìn thấy schema.
   - **Zero Crash Guarantee:** Bất kỳ lỗi ngoại lệ (exception) nào ở bất kỳ tầng nào cũng phải suy giảm an toàn thành dòng `{"id": "...", "type": "abstain"}` hợp lệ, không bao giờ làm gián đoạn tiến trình hay hỏng file JSONL.

---

## 2. Cấu Trúc Gói Mã Nguồn (`src/zalochallenge`)

Toàn bộ mã nguồn sản phẩm được tổ chức theo tiêu chuẩn Python Packaging hiện đại (`pyproject.toml` + `src/zalochallenge/`), phân tách thành 8 module chức năng tương ứng với 9 tầng trong System Blueprint:

```text
src/
└── zalochallenge/
    ├── __init__.py
    ├── cli.py                     # Entry point CLI: zalochallenge run --data ... --output ...
    │
    ├── core/                      # Hợp đồng dữ liệu, kiểu dữ liệu, cấu hình chung
    │   ├── __init__.py
    │   ├── config.py              # Cấu hình hệ thống (paths, timeout, budget, VRAM limit)
    │   ├── types.py               # Data classes: Question, TableCard, ExecutionResult, Prediction
    │   └── registry.py            # SME Registry & Industry Archetypes (biz_XXX -> ngành, đặc thù)
    │
    ├── ingestion/                 # Tầng 1: Census & Làm sạch vật lý (ADR-002)
    │   ├── __init__.py
    │   ├── census.py              # Quét workbook, nhận diện file format (.xlsx, .csv, .sqlite)
    │   ├── header_detector.py     # Suy luận dòng header thật (Entropy, Type density, Heuristics)
    │   ├── cleaner.py             # Lọc bỏ "Cộng ngày", unmerge forward-fill, strip trailing blank
    │   └── vn_normalizer.py       # Parser số VN, tiền tệ, ngày VN (dd/mm/yyyy), serial float
    │
    ├── semantic/                  # Tầng 2 & 3: Lớp Semantic DuckDB & Schema Card (ADR-001)
    │   ├── __init__.py
    │   ├── db_engine.py           # DuckDB In-Memory Session Manager, zero-copy table loader
    │   ├── canonical_views.py     # Định nghĩa 5 Canonical Views (v_sales, v_order_items, v_products...)
    │   ├── view_generator.py      # Tự động sinh DDL CREATE VIEW theo ánh xạ cột của từng SME
    │   └── schema_card.py         # Trích xuất Schema Card cô đọng (kèm sample distinct, VN docs)
    │
    ├── reasoning/                 # Tầng 4 & 5: Phân tích câu hỏi & Sinh Text-to-SQL
    │   ├── __init__.py
    │   ├── frame_analyzer.py      # Bóc tách Query Frame (Entity, Metric, Time window, as_of_date)
    │   ├── prompt_builder.py      # Schema pruning + Dynamic few-shot + System prompt compiler
    │   ├── llm_client.py          # Unified Offline LLM Engine (vLLM / llama.cpp / Transformers)
    │   └── sql_generator.py       # Constrained SQL Generator (Beam Search k=4, grammar whitelist)
    │
    ├── execution/                 # Tầng 6: Thực thi an toàn & 4 Bộ Guard
    │   ├── __init__.py
    │   ├── executor.py            # Safe SQL Runner (timeout 50ms, SELECT-only whitelist, sqlglot)
    │   ├── guards.py              # 4 Guards: Fan-out, Default-filter, Shape, Magnitude conflict
    │   └── pandas_fallback.py     # Fallback Pandas engine cho các câu tính toán chuỗi phức tạp
    │
    ├── postprocess/               # Tầng 7: Ép kiểu & Đóng gói đầu ra
    │   ├── __init__.py
    │   ├── type_caster.py         # Format kết quả về đúng gold type (number, percent, boolean, date...)
    │   └── serializer.py          # Kiểm tra cấu trúc JSONL schema hợp lệ trước khi ghi
    │
    └── decision/                  # Tầng 8 & 9: Hiệu chỉnh tự tin & Cổng từ chối (ADR-003)
        ├── __init__.py
        ├── confidence_scorer.py   # Rút trích feature vector (beam agreement, execution flag, nulls)
        ├── calibrator.py          # Mô hình Platt Scaling / Logistic Regression dự báo P(correct)
        └── abstain_gate.py        # Cổng quyết định theo kỳ vọng PA: Answer vs Unanswerable vs Abstain
```

---

## 3. Hợp Đồng Dữ Liệu Cốt Lõi (Core Data Contracts)

Mọi module giao tiếp với nhau thông qua các immutable data classes được định nghĩa tại `zalochallenge.core.types`:

```python
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum

class AnswerType(str, Enum):
    NUMBER = "number"
    PERCENT = "percent"
    STRING = "string"
    BOOLEAN = "boolean"
    DATE = "date"
    LIST = "list"
    TABLE = "table"
    UNANSWERABLE = "unanswerable"
    ABSTAIN = "abstain"

@dataclass(frozen=True)
class Question:
    """Đại diện cho một câu hỏi đầu vào từ tệp test JSONL."""
    id: str
    business_id: str
    question_text: str
    as_of_date: Optional[str] = None
    target_type: Optional[AnswerType] = None

@dataclass
class QueryFrame:
    """Tầng 4: Kết quả phân tích ngữ cảnh câu hỏi."""
    question_id: str
    entity: Optional[str] = None
    metric: Optional[str] = None
    date_window: Optional[Dict[str, str]] = None  # {"start": "2024-01-01", "end": "2024-01-31"}
    is_temporal: bool = False
    requires_cross_table: bool = False
    detected_answer_type: Optional[AnswerType] = None

@dataclass
class CandidateSQL:
    """Tầng 5: Một ứng viên SQL sinh ra từ Beam Search."""
    sql_text: str
    beam_score: float
    generator_model: str

@dataclass
class ExecutionResult:
    """Tầng 6: Kết quả thực thi SQL trên DuckDB."""
    sql_text: str
    success: bool
    raw_value: Any
    row_count: int
    column_names: List[str]
    execution_time_ms: float
    error_message: Optional[str] = None
    flags: List[str] = field(default_factory=list)  # fanout_warning, missing_filter, empty_scalar...

@dataclass
class Prediction:
    """Tầng 9: Đầu ra cuối cùng cho từng câu hỏi."""
    id: str
    answer_type: AnswerType
    value: Any
    confidence_score: float
    decision_reason: str
    execution_sql: Optional[str] = None
```

---

## 4. Luồng Dữ Liệu Xuyên Suốt (End-to-End Data Flow)

Hệ thống hoạt động theo mô hình đường ống tuần tự (Pipeline Pattern) kết hợp kiểm tra phân nhánh (Guards & Gate):

```mermaid
flowchart TD
    subgraph S1 ["Giai Đoạn Khởi Tạo (Per-Business Setup)"]
        F["Tệp Dữ Liệu Doanh Nghiệp<br/>(.xlsx, .csv, .sqlite)"] --> C["Census & Header Detector<br/>(zalochallenge.ingestion)"]
        C --> CL["Data Cleaner & VN Normalizer<br/>(Lọc Cộng ngày, parse ngày/số)"]
        CL --> DDB["DuckDB In-Memory Session<br/>(Physical Cleaned Tables)"]
        DDB --> CV["Canonical Views Generator<br/>(v_sales, v_order_items, v_products)"]
        CV --> SC["Compact Schema Card<br/>(zalochallenge.semantic)"]
    end

    subgraph S2 ["Giai Đoạn Suy Luận Mỗi Câu Hỏi (Per-Question Inference)"]
        Q["Câu Hỏi Đầu Vào<br/>(Question: id, text, as_of_date)"] --> QF["Question Frame Analyzer<br/>(Tách entity, metric, date range)"]
        QF --> PB["Prompt Builder<br/>(Schema Pruning + Few-shot)"]
        SC -.-> PB
        PB --> LLM["LLM Generator (Qwen2.5/3 8B)<br/>(Constrained Beam Search k=4)"]
        LLM --> BEAM["k Candidate SQLs"]
    end

    subgraph S3 ["Giai Đoạn Thực Thi & Kiểm Tra (Execution & Guards)"]
        BEAM --> EXE["Safe DuckDB Executor<br/>(Timeout 50ms)"]
        EXE --> G1["Guard 1: Fan-out Check<br/>(N > Distinct Keys)"]
        G1 --> G2["Guard 2: Default-Filter Check<br/>(Bắt buộc trạng thái đơn)"]
        G2 --> G3["Guard 3: Shape Check<br/>(Scalar vs Table)"]
        G3 --> G4["Guard 4: Magnitude Conflict<br/>(Đơn vị x1000)"]
        G4 --> TC["Type Caster<br/>(number, percent, date, bool)"]
    end

    subgraph S4 ["Giai Đoạn Tối Ưu Điểm PA (Decision & Abstain Gate)"]
        TC --> CS["Confidence Scorer<br/>(Beam agreement + Guard flags)"]
        CS --> AG{"Abstain Gate<br/>P(correct) > 0.5?"}
        AG -->|Có: Chắc chắn| OUT_ANS["Output: Chốt đáp án<br/>(+1 điểm)"]
        AG -->|Không: Nghi ngờ lỗi| OUT_ABS["Output: type = abstain<br/>(0 điểm, tránh bị -1)"]
        AG -->|Phát hiện thiếu data| OUT_UNA["Output: type = unanswerable<br/>(+1 điểm nếu đúng thiếu)"]
    end

    OUT_ANS --> JSONL["Ghi kết quả vào submission.jsonl"]
    OUT_ABS --> JSONL
    OUT_UNA --> JSONL
```

---

## 5. Chi Tiết Thiết Kế Từng Module Chức Năng

### 5.1. Module `zalochallenge.ingestion` (Tầng 1)
- **Nhiệm vụ:** Biến đổi các file thô hỗn tạp (`.xlsx`, `.csv`, `.sqlite`) thành dữ liệu sạch chuẩn hóa trong RAM.
- **Các lớp / hàm chính:**
  - `WorkbookCensus`: Quét danh sách sheet, đo kích thước, xác định loại bảng.
  - `HeaderDetector.infer_header_row(df)`: Áp dụng thuật toán Entropy và mật độ kiểu dữ liệu chuỗi để tìm chính xác dòng header (khắc phục row 0 tiêu đề ở `biz_112`, `biz_105`).
  - `DataCleaner.prune_summary_rows(df)`: Sử dụng biểu thức chính quy nhận diện và loại bỏ hoàn toàn các dòng `Cộng ngày`, `Tổng cộng`, `Cộng` (loại bỏ 429 dòng ở `biz_110`).
  - `VNNormalizer.parse_currency(val)`, `parse_date(val)`: Chuyển đổi an toàn chuỗi `"1.250.000 đ"` $\to$ `1250000.0`, Excel serial float `45717.0` $\to$ `"2025-02-28"`.

### 5.2. Module `zalochallenge.semantic` (Tầng 2 & 3)
- **Nhiệm vụ:** Tạo lập lớp ngữ nghĩa chuẩn hóa (Canonical Semantic Layer) trên DuckDB (ADR-001).
- **Các lớp / hàm chính:**
  - `DuckDBEngine`: Khởi tạo DuckDB In-Memory session với cấu hình tối ưu VRAM (`SET memory_limit = '16GB'`). Hỗ trợ `ATTACH DATABASE 'pos.sqlite' AS pos (READ_ONLY)`.
  - `CanonicalViewGenerator`: Chứa từ điển ánh xạ (Mapping Rules) tự động biên dịch cấu trúc từng doanh nghiệp sang 5 Views chuẩn:
    1. `v_sales`: Doanh số đơn hàng, ngày giờ, tổng thanh toán, cờ `is_valid_revenue`.
    2. `v_order_items`: Chi tiết món hàng, mã sản phẩm, số lượng, đơn giá, thành tiền.
    3. `v_products`: Danh mục sản phẩm, nhóm hàng, giá vốn, tồn kho.
    4. `v_purchases`: Đơn nhập hàng từ nhà cung cấp.
    5. `v_ext_*`: Bảng mở rộng chuyên ngành (thuốc, xe máy, bàn bida...).
  - `SchemaCardBuilder`: Sinh văn bản Schema Card ngắn gọn (< 800 token) chứa cấu trúc các Views kèm ví dụ 3 giá trị distinct tiêu biểu và tài liệu hướng dẫn nghiệp vụ.

### 5.3. Module `zalochallenge.reasoning` (Tầng 4 & 5)
- **Nhiệm vụ:** Hiểu câu hỏi và sinh truy vấn SQL tối ưu.
- **Các lớp / hàm chính:**
  - `FrameAnalyzer`: Sử dụng Regex và từ điển thời gian bóc tách cửa sổ truy vấn (hôm nay, tháng này, quý trước, năm 2024...) so với mốc `as_of_date`.
  - `PromptBuilder`: Lắp ghép Schema Card + System Prompt + Câu hỏi + 2 Few-shot ví dụ tương đồng nhất.
  - `LLMClient`: Wrapper gọi mô hình Local Offline qua `vLLM` hoặc `llama.cpp` (kích hoạt GPU 2× RTX 5090 qua Tensor Parallelism hoặc Pipeline Parallelism).
  - `SQLGenerator`: Triển khai Beam Search ($k = 4$) với bộ lọc ngữ pháp (Grammar Whitelist) chỉ cho phép sinh các câu lệnh `SELECT ... FROM v_*`.

### 5.4. Module `zalochallenge.execution` (Tầng 6)
- **Nhiệm vụ:** Chạy SQL an toàn và phát hiện bẫy ngữ nghĩa.
- **Các lớp / hàm chính:**
  - `SafeExecutor`: Thực thi SQL trong giới hạn timeout 50ms. Bắt mọi cú pháp lỗi, SQL injection hoặc truy vấn quá tải.
  - `SemanticGuards`:
    - `check_fanout(sql, db)`: Phân tích cú pháp AST bằng `sqlglot`, kiểm tra `JOIN` 1-N gây phóng đại `SUM()`.
    - `check_default_filter(sql, rule_card)`: Kiểm tra xem truy vấn doanh thu có lọc `trang_thai != 'Đã hủy'` hay chưa.
    - `check_shape(df, expected_type)`: Kiểm tra độ tương thích giữa số dòng trả về và kiểu dữ liệu (scalar chỉ được 1 giá trị).
    - `check_magnitude(val, expected_order)`: Cảnh báo khi giá trị lệch $\ge 1000\times$ (lỗi đơn vị triệu đồng / đồng).

### 5.5. Module `zalochallenge.postprocess` (Tầng 7)
- **Nhiệm vụ:** Chuẩn hóa kiểu dữ liệu đầu ra đúng theo yêu cầu đánh giá của Ban tổ chức.
- **Các lớp / hàm chính:**
  - `TypeCaster.to_number(val)`: Chuyển về float/int (ví dụ: `1500000.0`).
  - `TypeCaster.to_percent(val)`: Đảm bảo quy ước phần trăm (đối chiếu dev gold: `15.5` hay `0.155`).
  - `TypeCaster.to_boolean(val)`: Chuyển `"true"` / `"false"` / `1` / `0` thành `True` / `False`.
  - `TypeCaster.to_date(val)`: Chuyển về định dạng chuẩn ISO `YYYY-MM-DD`.
  - `Serializer.validate_and_dump_jsonl(record)`: Xác thực bản ghi đầy đủ key `id`, `type`, `answer` trước khi ghi ra tệp.

### 5.6. Module `zalochallenge.decision` (Tầng 8 & 9)
- **Nhiệm vụ:** Quyết định hành vi theo lý thuyết xác suất và tối ưu hàm điểm PA (ADR-003).
- **Các lớp / hàm chính:**
  - `ConfidenceScorer`: Trích xuất vector đặc trưng:
    $X = [\text{beam\_agreement}, \text{guard\_passed}, \text{execution\_time}, \text{is\_null}, \text{sql\_complexity}]$.
  - `Calibrator`: Áp dụng Platt Scaling hoặc Logistic Model đã fit trên Train Set để tính $P(\text{correct})$.
  - `AbstainGate`:
    - Nếu câu hỏi thiếu dữ liệu rõ ràng (hỏi bảng không tồn tại) $\to$ `unanswerable`.
    - Nếu $P(\text{correct}) \ge 0.50$ $\to$ Phát hành `Answer`.
    - Nếu $P(\text{correct}) < 0.50$ (có cờ cảnh báo guard hoặc beam không đồng thuận) $\to$ Phát hành `abstain` (nhận 0 điểm, triệt tiêu nguy cơ bị trừ −1 điểm).

---

## 6. Cơ Chế Kháng Lỗi Tuyệt Đối (Zero Crash & Fallback Strategy)

Điểm trừ lớn nhất trong thi đấu là mã nguồn bị crash giữa chừng hoặc file output JSONL bị thiếu dòng (dẫn đến 0 điểm toàn bài hoặc hủy kết quả). Hệ thống được trang bị 3 tầng bảo vệ:

1. **Outer Try-Except Wrapper tại `cli.py`:**
   Mọi vòng lặp xử lý từng câu hỏi được bao bọc bởi khối `try/except Exception`. Nếu xảy ra lỗi bất ngờ (Out of memory, syntax parse error, regex error):
   ```python
   except Exception as e:
       logger.error(f"Critical error on question {q.id}: {str(e)}", exc_info=True)
       yield Prediction(
           id=q.id,
           answer_type=AnswerType.ABSTAIN,
           value=None,
           confidence_score=0.0,
           decision_reason=f"System fallback due to exception: {type(e).__name__}"
       )
   ```
2. **DuckDB Query Timeout & Memory Guard:**
   Đặt `query_timeout = '10s'` và `memory_limit = '16GB'` để ngăn triệt để các câu SQL đệ quy hoặc cartesian cross join làm nghẽn tiến trình.
3. **Atomic JSONL Writing:**
   Kết quả được ghi theo cơ chế stream append hoặc ghi vào file tạm `.tmp` rồi rename nguyên tử (atomic rename), đảm bảo file không bao giờ bị corrupt khi tiến trình dừng đột ngột.

---

## 7. Lộ Trình Triển Khai Code (Phased Implementation Roadmap)

```mermaid
gantt
    title Kế Hoạch Hiện Thực Hóa Source Code
    dateFormat  YYYY-MM-DD
    section Phase 1: Nền Tảng Dữ Liệu
    Core Types & SME Registry        :p1_1, 2026-11-08, 1d
    Ingestion & Header Pruning       :p1_2, after p1_1, 1d
    DuckDB Canonical Views Generator :p1_3, after p1_2, 2d
    section Phase 2: Thực Thi & Kiểm Tra
    Safe Executor & 4 Semantic Guards:p2_1, after p1_3, 1d
    Type Caster & Serializer JSONL   :p2_2, after p2_1, 1d
    section Phase 3: Reasoning & LLM
    Question Frame & Schema Card     :p3_1, after p2_2, 1d
    Constrained SQL Generator (Beam) :p3_2, after p3_1, 2d
    section Phase 4: Abstain & Submit
    Confidence Scorer & Calibrator   :p4_1, after p3_2, 1d
    CLI Runner & Full Train Benchmark:p4_2, after p4_1, 2d
    Docker Packaging & Submission Test:p4_3, after p4_2, 1d
```

### Thứ tự ưu tiên lập trình:
1. **Ưu tiên 1 (Phase 1):** Xây dựng `core/`, `ingestion/` và `semantic/`. Có thể kiểm thử độc lập ngay trên 30 doanh nghiệp tập train bằng unit test (đo thời gian load DuckDB và kiểm tra độ chính xác của 5 Views).
2. **Ưu tiên 2 (Phase 2):** Xây dựng `execution/` và `postprocess/`. Kiểm thử tính năng chặn fan-out và lọc trạng thái đơn hàng trên các truy vấn mẫu.
3. **Ưu tiên 3 (Phase 3):** Xây dựng `reasoning/` (tích hợp mô hình ngôn ngữ offline 8B/4B).
4. **Ưu tiên 4 (Phase 4):** Xây dựng `decision/` và `cli.py`, chạy benchmark toàn diện trên 3,000 câu hỏi train để tối ưu hóa ngưỡng xác suất $P(\text{correct}) \ge \tau$ đạt điểm PA cao nhất.

---

## 8. Kết Luận

Kiến trúc mã nguồn được thiết kế trên tinh thần:
- **Tập trung cao độ vào bản chất bài toán:** Loại bỏ dữ liệu bẩn bằng deterministic code, giảm áp lực tối đa cho LLM.
- **Tối ưu hóa điểm số PA có dấu:** Đặt cổng kiểm soát lỗi và cơ chế từ chối trả lời (`abstain`) làm lá chắn bảo vệ điểm số.
- **Sẵn sàng triển khai thực chiến:** Tuân thủ 100% các điều kiện thi đấu của Zalo AI Challenge (Offline, $\le 15B$, $\le 6h$, 2× RTX 5090).
