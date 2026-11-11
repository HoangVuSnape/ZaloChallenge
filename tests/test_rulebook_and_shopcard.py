# -*- coding: utf-8 -*-
"""Tests for Slice 3: Dynamic RulebookParser and Compact ShopCardBuilder."""
from __future__ import annotations

import pandas as pd

from src.context.rulebook_parser import RulebookParser
from src.context.shop_card import ShopCardBuilder


def test_rulebook_parser_adapts_dynamically_to_unseen_industry(tmp_path):
    custom_md = tmp_path / "rulebook.md"
    custom_md.write_text(
        """# DataMate — Rulebook (custom)

Mọi đáp án theo luật dưới đây.

## 1. Đơn hàng và doanh thu
| Luật | Mặc định |
|---|---|
| Đơn tính vào doanh thu | bỏ đơn huỷ và trả |

## 4. Công nợ
| Luật | Mặc định |
|---|---|
| Nợ một đơn | phần chưa trả |

## 6. Theo ngành
### Tiệm giặt ủi
| Luật | Mặc định |
|---|---|
| Tính theo cân | quy đổi kg trước khi cộng |

## 7. Không trả lời được
Thiếu cột thì trả unanswerable.

## 9. Đáp án và chấm điểm
number là JSON number.
""",
        encoding="utf-8",
    )
    parser = RulebookParser(str(custom_md))
    selected = parser.select_rules(
        question="Tháng 5 tiệm giặt ủi giặt được bao nhiêu kg?",
        readme="Cửa hàng giặt ủi ABC",
        max_chars=3000,
    )
    assert "bỏ đơn huỷ và trả" in selected
    assert "quy đổi kg trước khi cộng" in selected
    assert "Nợ một đơn" not in selected  # Filtered out unrelated section to stay compact


def test_shop_card_surfaces_date_bounds_aggregate_warnings_and_missing_domain_hints():
    dfs = {
        "BanHang_2025": pd.DataFrame({
            "Mã đơn": ["D01", "D02"],
            "Ngày": ["2025-01-10", "2025-06-20"],
            "Tên hàng": ["Cà phê sữa", "Bạc xỉu"],
            "Thành tiền": [30000.0, 35000.0],
            "Trạng thái": ["Hoàn thành", "Huỷ"],
            "_is_date_ambiguous": [False, False],
        }),
        "BaoCao__TongHop_2025": pd.DataFrame({
            "Tháng": ["T1"],
            "Doanh thu": [30000.0],
        }),
    }
    card = ShopCardBuilder.build(
        business_id="test_shop",
        dfs=dfs,
        readme="Quán cà phê test\nĐơn vị cơ bản: ly",
        table_roles={"BaoCao__TongHop_2025": "AGGREGATE_REPORT", "BanHang_2025": "TRANSACTION_DATA"},
        max_chars=4000,
    )
    assert card["date_min"] == "2025-01-10"
    assert card["date_max"] == "2025-06-20"
    assert "AGGREGATE_REPORT" in card["prompt_text"]

    gaps = ShopCardBuilder.detect_question_gaps(
        question="Khách nào còn nợ nhiều nhất và trong kho còn tồn mấy hộp?",
        as_of_date="2026-08-01",
        card=card,
    )
    assert any("nợ" in g.lower() or "tồn" in g.lower() for g in gaps)
