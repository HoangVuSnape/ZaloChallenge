"""Raw order-status text folds to the rulebook's four states (gold ``status_sql``; synthetic values only).

Whole-order status, revenue exclusion and §8 duplicate lines are covered on gold in
``tests/test_gold_binding.py`` and on ``cube_sales`` in ``tests/test_gold_cubes.py``.
"""

import unicodedata
import unittest
from typing import Any

import duckdb

from datamate.semantic.gold_builder import status_sql
from datamate.semantic.metadata import load_vocabulary

VOCAB = load_vocabulary()


def _canonical(values: list[Any]) -> list[str]:
    con = duckdb.connect()
    _ = con.execute("CREATE TABLE s (i INTEGER, v VARCHAR)")
    _ = con.executemany("INSERT INTO s VALUES (?, ?)", [[i, v] for i, v in enumerate(values)])
    rows = con.execute(f"SELECT {status_sql(VOCAB, 'v')} FROM s ORDER BY i").fetchall()
    con.close()
    return [r[0] for r in rows]


class TestCanonicalStatus(unittest.TestCase):
    def test_observed_spellings(self):
        cases = {
            "huy": ["Đã hủy", "hủy", "Huỷ đơn", "Đã huỷ", "hủy đơn", "Đã hủy đơn", "khách hủy",
                    "cancel", "cancelled", "Không giao được", "HUỶ",
                    unicodedata.normalize("NFD", "Đã hủy")],
            "tra_hang": ["trả hàng", "Đã trả hàng", "Trả hàng", "trả lại", "Hoàn trả", "hàng trả về",
                         "Đổi trả", "Đã hoàn hàng", "returned"],
            "dang_giao": ["Đang giao hàng", "Đang giao", "Đang vận chuyển", "Đang xử lý",
                          "Đang giao dịch", "đang gửi", "Chờ giao", "shipping"],
            "hoan_thanh": ["Hoàn thành", "Đã hoàn thành", "xong", "đã xong", "ok", "đã lấy",
                           "Đã giao", "Thành công", "completed", None],
        }
        for state, values in cases.items():
            with self.subTest(state=state):
                self.assertEqual(_canonical(values), [state] * len(values))


if __name__ == "__main__":
    _ = unittest.main()
