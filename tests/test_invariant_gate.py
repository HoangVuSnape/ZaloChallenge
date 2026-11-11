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

from datamate.semantic.gold import load_gold
from datamate.semantic.metadata import load_vocabulary
from datamate.testing import raw_oracle
from datamate.testing.gate import INVARIANTS, GateResult, gate_sme, gate_split, regressions
from datamate.testing.raw_oracle import LineColumns, classify_lines, to_number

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
