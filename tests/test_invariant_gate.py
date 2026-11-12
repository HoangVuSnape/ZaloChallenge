"""Invariant gate (ADR 0003, gold-cleaning 05): raw oracle on synthetic rows, gate on synthetic SMEs,
and the regression check of every local SME against ``tests/fixtures/invariant_gate_baseline.json``.
"""

import ast
import json
import re
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from datamate.semantic.gold import load_gold
from datamate.semantic.metadata import load_vocabulary
from datamate.testing import raw_oracle
from datamate.testing.gate import INVARIANTS, GateResult, gate_sme, gate_split, regressions
from datamate.testing.raw_oracle import LineColumns, OrderColumns, classify_lines, classify_orders, to_number

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "tests" / "fixtures" / "invariant_gate_baseline.json"
VOCAB = load_vocabulary()
GOLD = load_gold(VOCAB)
TOTAL = VOCAB.conventions["total_row"]
COLS = LineColumns(items=("ten_hang",), quantity="so_luong", order_id="ma_don", order_date="ngay_ban",
                   amount="thanh_tien")
HEADER = ["ma_don", "ngay_ban", "ten_hang", "so_luong", "thanh_tien"]


class TestOracleIsIndependent(unittest.TestCase):
    def test_imports_no_pipeline_code(self):
        tree = ast.parse(Path(raw_oracle.__file__).read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertFalse({m for m in names if m.startswith("datamate")})


class TestOracle(unittest.TestCase):
    def test_numbers(self):
        cases = {"3,035tr": 3_035_000, "1tr2": 1_200_000, "55k": 55_000, "(50.000)": -50_000, "1.500": 1_500,
                 "1.250.000 đ": 1_250_000, "15.000-": -15_000, "1,5": 1.5, "D1": None, "": None, 12.0: 12.0}
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(to_number(raw), expected)

    def test_row_classes(self):
        rows = [["Báo cáo bán hàng"], HEADER,
                ["A1", "2025-01-01", "Trà", 1, 10000],
                ["", "", "Bánh", 2, 30000],               # continues A1
                ["", "", "Bánh", 2, 30000],               # §8 duplicate of the line above
                HEADER,                                   # header printed again
                ["", "", "Subtotal", None, 40000],        # unknown label, caught by arithmetic
                ["A2", "2025-01-02", "Kẹo", 1, 5000],
                ["", "", "Cộng", None, 5000],             # label total
                ["A3", "2025-01-03", None, None, None]]   # order row without goods
        out = classify_lines([("t", rows)], COLS, TOTAL, VOCAB.repeated_header_share)
        self.assertEqual((out.expected_lines, out.duplicates, out.repeated_headers, out.arithmetic_totals,
                          out.label_totals, out.itemless), (3, 1, 1, 1, 1, 1))
        self.assertEqual(out.order_ids, {"A1", "A2"})
        self.assertEqual(out.amount_sum, 45000)
        self.assertEqual(out.total_amounts, [40000])

    def test_unlocated_table(self):
        out = classify_lines([("t", [["x", "y"], [1, 2]])], COLS, TOTAL, 0.5)
        self.assertEqual(out.tables_unlocated, ["t"])


def gate_csv(csv: str) -> GateResult:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "sme"
        folder.mkdir()
        _ = (folder / "ban.csv").write_text(textwrap.dedent(csv), encoding="utf-8")
        return gate_sme(folder, VOCAB, GOLD)


class TestGateOnSyntheticSmes(unittest.TestCase):
    CLEAN = ",".join(HEADER) + "\nA1,2025-01-01,Trà,1,10000\nA1,2025-01-01,Bánh,2,30000\nA2,2025-01-02,Kẹo,1,5000\n"

    def test_clean_sme_has_no_flags(self):
        r = gate_csv(self.CLEAN)
        self.assertEqual({k: v for k, v in r.counts.items() if v}, {}, r.detail)

    def test_total_row_with_unknown_label_is_caught(self):
        r = gate_csv(self.CLEAN + ",,Subtotal,,45000\n")
        self.assertEqual((r.counts["I1_rows"], r.counts["I3_totals"], r.counts["I4_money"]), (1, 1, 1), r.detail)

    def test_regressions(self):
        r = GateResult("x", {k: 0 for k in INVARIANTS} | {"I1_rows": 3, "I2_codes": 1})
        self.assertEqual(regressions([r], {"x": {"I1_rows": 3}}), {"x": {"I2_codes": (0, 1)}})
        self.assertEqual(regressions([r], {"x": {"I1_rows": 5, "I2_codes": 1}}), {})


ORDER_COLS = OrderColumns(order_id="so_hd", order_date="ngay", amount="tong_tien")
ORDER_HEADER = ["so_hd", "ngay", "tong_tien"]


class TestOrderOracle(unittest.TestCase):
    """Ticket 10: the order header / invoice list, read independently."""

    def test_order_row_classes(self):
        rows = [ORDER_HEADER,
                ["HD1", "01/03/2026", 100000],
                ["HD2", "01/03/2026", 50000],
                ["Tổng 01/03", None, 150000],              # daily total, labelled in the code cell
                ["HD3", "02/03/2026", 20000],
                ORDER_HEADER,                               # header printed again
                ["HD4", "02/03/2026", 30000],
                ["", None, 50000],                          # unlabelled daily total: sum of HD3 + HD4
                ["", "03/03/2026", 7000],                   # no code: not an order
                ["HD4", "02/03/2026", 30000]]               # same code twice is one order
        out = classify_orders([("t", rows)], ORDER_COLS, TOTAL, VOCAB.repeated_header_share)
        self.assertEqual((out.label_totals, out.repeated_headers, out.arithmetic_totals, out.no_id),
                         (1, 1, 1, 1))
        self.assertEqual(out.order_ids, {"HD1", "HD2", "HD3", "HD4"})
        self.assertEqual(out.orders, 4)

    def test_without_code_column_every_dated_row_is_an_order(self):
        cols = OrderColumns(order_id=None, order_date="ngay", amount="tong_tien")
        rows = [["ngay", "tong_tien"], ["01/03/2026", 100], ["01/03/2026", 100], [None, "ghi chú"],
                ["01/03/2026", 200]]                       # dated: an order, though 100 + 100 = 200
        out = classify_orders([("t", rows)], cols, TOTAL, 0.5)
        self.assertEqual((out.orders, out.arithmetic_totals), (3, 0))


INVOICES = ("so_hd,ngay,tong_tien\nHD1,01/03/2026,100000\nHD2,01/03/2026,50000\nTổng 01/03,,150000\n"
            "HD3,02/03/2026,20000\n")


def gate_files(files: dict[str, str]) -> GateResult:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "sme"
        folder.mkdir()
        for name, text in files.items():
            _ = (folder / name).write_text(textwrap.dedent(text), encoding="utf-8")
        return gate_sme(folder, VOCAB, GOLD)


def _keep_every_row(source, total_row):  # stands in for a pipeline that forgot total rows
    return source.sql()


class TestGateOnOrderSources(unittest.TestCase):
    def test_clean_invoice_list_has_no_flags(self):
        r = gate_files({"hoa_don.csv": INVOICES})
        self.assertEqual({k: v for k, v in r.counts.items() if v}, {}, r.detail)
        self.assertEqual((r.detail["expected_orders"], r.detail["gold_orders"]), (3, 3), r.detail)

    def test_daily_total_kept_as_an_order_is_caught(self):
        with mock.patch("datamate.semantic.gold_builder.data_rows_sql", _keep_every_row):
            r = gate_files({"hoa_don.csv": INVOICES})
        self.assertEqual(r.counts["I6_orders"], 1, r.detail)
        self.assertEqual(r.detail["invented_orders"], ["Tổng 01/03"])

    def test_returns_list_must_mark_orders_returned(self):
        files = {"ban.csv": TestGateOnSyntheticSmes.CLEAN, "tra_hang.csv": "ma_don,ngay_tra\nA2,2025-01-05\n"}
        r = gate_files(files)
        self.assertEqual((r.counts["I6_orders"], r.counts["I7_returns"]), (0, 0), r.detail)
        self.assertEqual(r.detail["returns"][0]["in_gold"], 1, r.detail)
        with mock.patch("datamate.semantic.gold_builder._status_events", lambda *a, **k: []):
            r = gate_files(files)
        self.assertEqual(r.counts["I7_returns"], 1, r.detail)


class TestLocalSmesAgainstBaseline(unittest.TestCase):
    """The regression gate: no count may rise above the committed baseline (skipped without data)."""

    def test_no_new_violations(self):
        dirs = sorted({p.parent.parent for p in ROOT.glob("data/**/data/*/README.md")})
        if not dirs:
            self.skipTest("no local SME data")
        results = [r for d in dirs for r in gate_split(d, VOCAB, GOLD)]
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(results), 44)
        self.assertEqual(regressions(results, baseline), {},
                         "an invariant got worse; fix it, or lower/raise tests/fixtures/invariant_gate_baseline.json "
                         "with scripts/experiments/business_data/invariant_gate.py --update-baseline and say why")
        self.assertGreater(sum("crash" not in r.detail for r in results), len(results) // 2)
        self.assertFalse([k for k in baseline if not re.fullmatch(r"(biz|dev)_\d{3}", k)])


if __name__ == "__main__":
    _ = unittest.main()
