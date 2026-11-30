"""Test suite for the 6 Advanced Data Integrity and Edge Case Domains (DataMate / Zalo AI Challenge).

Covers:
1. Date Format Disambiguation (DD/MM vs MM/DD column-level inference).
2. Hierarchy of Truth and Financial Reconciliation (thanh_tien vs so_luong * don_gia).
3. (retired: table roles now come from concept binding, see tests/test_gold_binding.py).
4. Negative Numbers, Accounting Parentheses, Trailing Minus, and Return/Refund Transactions.
5. Entity Resolution and Product Synonym/Fuzzy Matching.
6. Abstain Framework Decision Engine under Penalized Accuracy PA = (Correct - Wrong) / N.
"""

import unittest
from typing import List
import polars as pl

from datamate.core.abstain import AbstainDecisionEngine, ActionType
from datamate.core.types import CleanedTable, CleaningStats
from datamate.ingestion.vn_normalizer import VNNormalizer
from datamate.semantic.entity_resolver import EntityResolver


class TestAdvancedIntegritySuite(unittest.TestCase):
    """Test suite covering the 6 advanced data integrity areas."""

    # =========================================================================
    # 1. Date Format Disambiguation
    # =========================================================================
    def test_01_date_disambiguation_column_level(self):
        """Test column-level date format inference and parsing."""
        # Case A: Vietnamese standard DD/MM/YYYY (first position > 12)
        vn_samples = ["25/03/2024", "05/04/2024", "10/05/2024", "31/12/2024"]
        fmt, is_amb = VNNormalizer.infer_column_date_format(vn_samples)
        self.assertEqual(fmt, "%d/%m/%Y")
        self.assertFalse(is_amb)
        self.assertEqual(VNNormalizer.parse_vn_date("25/03/2024", date_format=fmt), "2024-03-25")
        self.assertEqual(VNNormalizer.parse_vn_date("05/04/2024", date_format=fmt), "2024-04-05")

        # Case B: US format MM/DD/YYYY (second position > 12)
        us_samples = ["03/25/2024", "04/05/2024", "12/31/2024"]
        fmt_us, is_amb_us = VNNormalizer.infer_column_date_format(us_samples)
        self.assertEqual(fmt_us, "%m/%d/%Y")
        self.assertFalse(is_amb_us)
        self.assertEqual(VNNormalizer.parse_vn_date("03/25/2024", date_format=fmt_us), "2024-03-25")
        self.assertEqual(VNNormalizer.parse_vn_date("04/05/2024", date_format=fmt_us), "2024-04-05")

        # Case C: Fully ambiguous column (all components <= 12)
        amb_samples = ["01/02/2024", "05/06/2024", "10/11/2024"]
        fmt_amb, is_amb_flag = VNNormalizer.infer_column_date_format(amb_samples)
        self.assertEqual(fmt_amb, "%d/%m/%Y")  # Fallback to VN standard
        self.assertTrue(is_amb_flag)  # But tagged as ambiguous for downstream risk control

    # =========================================================================
    # 2. Hierarchy of Truth & Financial Reconciliation
    # =========================================================================
    def test_02_hierarchy_of_truth_and_financial_reconciliation(self):
        """Test reconciliation between invoiced total_amount and calculated qty * price."""
        # Simulated transaction rows
        df = pl.DataFrame({
            "so_luong": [2.0, 1.0, 5.0, 3.0],
            "don_gia": [50000.0, 100000.0, 20000.0, 30000.0],
            # Row 0: Exact match (100,000)
            # Row 1: Discount applied (invoiced 90,000 vs 100,000 listed)
            # Row 2: Missing total_amount (None) -> fallback required
            # Row 3: Small rounding difference 89,999 vs 90,000 (diff <= 1000)
            "thanh_tien": [100000.0, 90000.0, None, 89999.0],
        })

        ROUNDING_TOLERANCE = 1000.0

        # Compute reconciled revenue column respecting the Hierarchy of Truth
        reconciled_revenue = []
        is_discounted = []

        for row in df.iter_rows(named=True):
            qty = row["so_luong"]
            price = row["don_gia"]
            calc_val = qty * price
            inv_val = row["thanh_tien"]

            if inv_val is not None and inv_val > 0:
                diff = abs(inv_val - calc_val)
                reconciled_revenue.append(inv_val)
                is_discounted.append(diff > ROUNDING_TOLERANCE)
            else:
                # Fallback to qty * price
                reconciled_revenue.append(calc_val)
                is_discounted.append(False)

        # Assertions
        self.assertEqual(reconciled_revenue[0], 100000.0)
        self.assertFalse(is_discounted[0])

        self.assertEqual(reconciled_revenue[1], 90000.0)  # Preserved invoiced discount
        self.assertTrue(is_discounted[1])

        self.assertEqual(reconciled_revenue[2], 100000.0)  # Successfully fell back to 5 * 20,000
        self.assertFalse(is_discounted[2])

        self.assertEqual(reconciled_revenue[3], 89999.0)
        self.assertFalse(is_discounted[3])  # 1 VND diff classified as rounding, not discount

    # =========================================================================
    # 4. Negative Numbers, Accounting Parentheses, Trailing Negatives & Returns
    # =========================================================================
    def test_04_negative_accounting_formats_and_returns(self):
        """Test parsing of accounting parentheses, trailing minus, and return transactions."""
        # A. Parentheses: (15,000) -> -15000.0
        self.assertEqual(VNNormalizer.parse_vn_number("(15.000)"), -15000.0)
        self.assertEqual(VNNormalizer.parse_vn_number("(50,000)"), -50000.0)
        self.assertEqual(VNNormalizer.parse_vn_number("(2 hộp)"), -2.0)
        self.assertEqual(VNNormalizer.parse_vn_number("(10 quả)"), -10.0)

        # B. Trailing minus sign: 15.000- -> -15000.0
        self.assertEqual(VNNormalizer.parse_vn_number("15.000-"), -15000.0)
        self.assertEqual(VNNormalizer.parse_vn_number("500.000,00-"), -500000.0)
        self.assertEqual(VNNormalizer.parse_vn_number("50k-"), -50000.0)
        self.assertEqual(VNNormalizer.parse_vn_number("2 lốc-"), -2.0)

        # C. Return transaction netting:
        # Gross sales: 500,000 + 200,000 = 700,000
        # Returned item: -100,000
        # Net sales should be: 600,000
        refund = VNNormalizer.parse_vn_number("(100.000)")
        assert refund is not None
        txs = [500000.0, 200000.0, refund]
        self.assertEqual(sum(txs), 600000.0)

    # =========================================================================
    # 5. Entity Resolution & Product Synonym Matching
    # =========================================================================
    def test_05_entity_resolution_and_synonym_matching(self):
        """Test matching slang, brand nicknames, and abbreviations to canonical products."""
        candidates = [
            "Bia Heineken Silver lon 330ml",
            "Nước ngọt Sting dâu chai 330ml",
            "Mì Hảo Hảo tôm chua cay 75g",
            "Dầu ăn Simply đậu nành 2L",
            "Nước mắm Nam Ngư 750ml",
        ]

        # 1. Slang / abbreviation: 'Ken bac' -> 'Bia Heineken Silver lon 330ml'
        match_ken = EntityResolver.resolve_product("Ken bac", candidates, threshold=0.3)
        self.assertIsNotNone(match_ken)
        assert match_ken is not None
        self.assertEqual(match_ken[0], "Bia Heineken Silver lon 330ml")

        # 2. Abbreviation: 'HH tcc' -> 'Mì Hảo Hảo tôm chua cay 75g'
        match_hh = EntityResolver.resolve_product("HH tcc", candidates, threshold=0.3)
        self.assertIsNotNone(match_hh)
        assert match_hh is not None
        self.assertEqual(match_hh[0], "Mì Hảo Hảo tôm chua cay 75g")

        # 3. Simple brand: 'Simply' -> 'Dầu ăn Simply đậu nành 2L'
        match_simply = EntityResolver.resolve_product("Simply", candidates, threshold=0.3)
        self.assertIsNotNone(match_simply)
        assert match_simply is not None
        self.assertEqual(match_simply[0], "Dầu ăn Simply đậu nành 2L")

        # 4. Unaccented search: 'nuoc mam nam ngu' -> 'Nước mắm Nam Ngư 750ml'
        match_namngu = EntityResolver.resolve_product("nuoc mam nam ngu", candidates, threshold=0.4)
        self.assertIsNotNone(match_namngu)
        assert match_namngu is not None
        self.assertEqual(match_namngu[0], "Nước mắm Nam Ngư 750ml")

    # =========================================================================
    # 6. Abstain Framework Decision Engine
    # =========================================================================
    def test_06_abstain_framework_and_penalized_accuracy_rules(self):
        """Test decision engine under signed Penalized Accuracy PA = (Correct - Wrong) / N."""
        # Case A: High confidence answer (c = 0.85, u = 0.0)
        # E[answer] = 2(0.85) - 1 = +0.70 > 0 -> Action ANSWER
        res_high = AbstainDecisionEngine.evaluate_decision(c=0.85, u=0.0)
        self.assertEqual(res_high.action, ActionType.ANSWER)
        self.assertAlmostEqual(res_high.expected_payoff, 0.70, places=2)

        # Case B: Low confidence answer (c = 0.40, u = 0.0)
        # E[answer] = 2(0.40) - 1 = -0.20 < 0 -> Action ABSTAIN (payoff 0 > -0.20)
        res_low = AbstainDecisionEngine.evaluate_decision(c=0.40, u=0.0)
        self.assertEqual(res_low.action, ActionType.ABSTAIN)
        self.assertEqual(res_low.expected_payoff, 0.0)

        # Case C: Genuinely unanswerable question (u = 0.80, c = 0.10)
        # E[unanswerable] = 2(0.80) - 1 = +0.60 > 0 -> Action UNANSWERABLE
        res_unans = AbstainDecisionEngine.evaluate_decision(c=0.10, u=0.80)
        self.assertEqual(res_unans.action, ActionType.UNANSWERABLE)
        self.assertAlmostEqual(res_unans.expected_payoff, 0.60, places=2)

        # Case D: Hard Abstain Flag override
        res_flag = AbstainDecisionEngine.evaluate_decision(
            c=0.90, u=0.0, hard_flag="DATE_AMBIGUOUS_CONFLICT"
        )
        self.assertEqual(res_flag.action, ActionType.ABSTAIN)
        self.assertEqual(res_flag.expected_payoff, 0.0)
        self.assertIn("DATE_AMBIGUOUS_CONFLICT", res_flag.trigger_reason)

        # Case E: Formatting submission line output
        line_abstain = AbstainDecisionEngine.format_submission_line(101, res_low)
        self.assertEqual(line_abstain, {"id": 101, "type": "abstain"})

        line_unans = AbstainDecisionEngine.format_submission_line(102, res_unans)
        self.assertEqual(line_unans, {"id": 102, "type": "unanswerable"})

        line_ans = AbstainDecisionEngine.format_submission_line(
            103, res_high, answer_value=150000.0, answer_type="number"
        )
        self.assertEqual(line_ans, {"id": 103, "type": "number", "value": 150000.0})


if __name__ == "__main__":
    unittest.main()
