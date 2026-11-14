# 10: Gate kiểm cả header đơn và bảng trả hàng

Type: task
Status: resolved
Blocked by: 05

**What to build:** Invariant gate (05) hiện chỉ đối chiếu nguồn dòng hàng. Mở rộng oracle và gate sang nguồn header đơn (`gold_order`) và bảng trả hàng, để lỗi ở đó (ví dụ dòng `tổng dd/mm` trong cột mã đơn của danh sách hoá đơn dev_010) cũng bị bắt.

- [x] Oracle đọc nguồn header: số đơn kỳ vọng sau khi bỏ header lặp và dòng tổng (theo nhãn và theo số học trên cột tiền đơn).
- [x] Gate: số đơn gold so với oracle (hợp mã từ header và dòng hàng), mã đơn bịa / thiếu, đơn trả hàng theo bảng trả hàng.
- [x] Oracle vẫn không import `datamate.*`; test tổng hợp cho header có dòng tổng ngày.
- [x] Cập nhật baseline; không thêm cờ ngoài những cờ giải thích được trong `## Answer`.

## Answer

**File đổi**
- `testing/raw_oracle.py`: `OrderColumns`, `OracleOrders`, `classify_orders`. Mỗi dòng của nguồn cấp đơn được xếp vào một trong các loại: header lặp; dòng tổng theo nhãn (nhãn nằm ở ô mã hoặc ô tên); dòng tổng theo số học (không mã, **không ngày**, tiền bằng tổng ≥ 2 đơn liền trước kể từ dòng tổng gần nhất); dòng không mã; đơn. Không có cột mã thì mỗi dòng có ngày là một đơn. Oracle vẫn không import `datamate.*` (test AST giữ nguyên).
- `testing/gate.py`: tách `_gate_lines` (I1–I5, như cũ) và `_gate_orders`. Phần đơn chạy được cả khi SME không có dòng hàng.
  - **I6_orders**: mã đơn thật ở `gold_order` so với hợp mã của header raw và dòng hàng raw (thiếu + bịa). Không có cột mã thì so số đơn tổng hợp với số dòng có ngày.
  - **I7_returns**: đơn có trong bảng trả hàng, có ở gold, mà trạng thái không phải `tra_hang`/`huy`.
  - Mã tổng hợp giờ nhận theo cờ `order_id_synthetic` (ticket 07), không theo tiền tố `line-`.
- `tests/test_invariant_gate.py`: `TestOrderOracle` (dòng tổng ngày có nhãn, dòng tổng không nhãn, header lặp, dòng không mã, mã trùng; nguồn không mã, kể cả dòng có ngày mà tiền trùng tổng). `TestGateOnOrderSources`: danh sách hoá đơn sạch thì 0 cờ; patch pipeline để giữ dòng tổng thì I6 = 1 và chỉ ra `Tổng 01/03`; patch bỏ bằng chứng trạng thái thì I7 = 1.
- ADR 0003 §6 thêm I6, I7; audit doc §10 dòng gate-t10.

**Kết quả** (`data/derived/invariant_gate/t10b`): "regressions vs baseline: none". Cả 44 SME đều 0 cờ, nên baseline vẫn là `{}`.
- Đối chiếu header đơn ở 17 SME. dev_010: oracle tự đếm 511 dòng `tổng dd/mm`, gold khớp 25 191 đơn. biz_110: 429 dòng không mã, không ngày, có tiền bằng tổng các đơn trên (dòng tổng ngày không nhãn); gold khớp 28 888 đơn. dev_009: 1 dòng như vậy, khớp 22 490 đơn. dev_012 (không mã): 6 078 đơn khớp 6 078 dòng có ngày.
- Bảng trả hàng: biz_123 có 273 đơn, dev_006 có 352 đơn; tất cả đều có trong gold và đều là `tra_hang`.
- Bộ test đầy đủ: 176 test, chỉ lỗi một kỳ vọng cũ của ticket 08 (đã sửa và chạy lại).

**Ghi chú**
- Lần chạy đầu ra một cờ thật của **oracle**: dev_012 `I6_orders` = 1. Phiếu sửa xe ngày 01/12/2025 có tiền 230.000 đ, trùng tổng của hai phiếu trước nên bị oracle coi là dòng tổng. Đã sửa: dòng có ngày không bao giờ là dòng tổng theo số học. Pipeline đúng từ đầu.
- Dòng không mã ở header bị gold bỏ (không có `_hk`) và oracle cũng không tính, nên I6 không phân biệt "dòng tổng không nhãn" với "đơn quên ghi mã". Nếu sau này cần, đó là việc của binding.
