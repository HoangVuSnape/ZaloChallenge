"""Gold layer contract: shipped gold.yaml loads, validation is strict, availability behaves.

Synthetic inputs only, except ``TestLocalReadmes`` which reads the local SME READMEs when present.
"""

import tempfile
import textwrap
import unittest
from pathlib import Path

from datamate.ingestion.readme_parser import load_readme
from datamate.semantic.gold import ColumnSource, GoldType, load_gold, uncovered_measure_concepts
from datamate.semantic.metadata import MetadataError, load_metrics, load_vocabulary, readme_facts

ROOT = Path(__file__).resolve().parents[1]
MARKER_CONCEPTS = {"empty_column"}   # describe a column as empty; nothing to load


class TestShippedGold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vocab = load_vocabulary()
        cls.gold = load_gold(cls.vocab)

    def test_tables(self):
        self.assertEqual(set(self.gold.tables), {
            "gold_order", "gold_order_line", "gold_payment", "gold_delivery", "gold_customer", "gold_product",
            "gold_unit_conversion", "gold_price_change", "gold_purchase_line", "gold_sale_lot",
            "gold_stock_balance", "gold_expense"})
        status = self.gold.tables["gold_order"].columns["status"]
        self.assertEqual(status.enum, ("hoan_thanh", "huy", "tra_hang", "dang_giao"))
        self.assertIs(self.gold.tables["gold_order_line"].columns["line_amount"].type, GoldType.BIGINT)

    def test_status_enum_matches_vocabulary(self):
        states = [s.state for s in self.vocab.order_status] + [self.vocab.default_order_status]
        self.assertEqual(set(self.gold.tables["gold_order"].columns["status"].enum), set(states))

    def test_every_measure_reads_gold(self):
        self.assertEqual(uncovered_measure_concepts(self.gold, load_metrics(self.vocab)), {})

    def test_every_data_concept_has_a_gold_column(self):
        unused = set(self.vocab.concepts) - self.gold.concepts_used() - MARKER_CONCEPTS
        self.assertEqual(unused, set())


class TestAvailability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gold = load_gold(load_vocabulary())

    def test_sales_only_shop(self):
        a = self.gold.availability({
            "gold_order": {"order_id", "order_date", "order_status"},
            "gold_order_line": {"order_id", "quantity", "unit_price", "product_name"},
        })
        self.assertEqual(a.tables, {"gold_order", "gold_order_line"})
        # line_amount derived from price x quantity, then the order total from the derived lines
        self.assertEqual(a.columns["gold_order_line.line_amount"], ColumnSource("derive", "price_times_quantity"))
        self.assertEqual(a.columns["gold_order.order_goods_amount"], ColumnSource("derive", "sum_lines"))
        self.assertEqual(a.columns["gold_order.status_raw"], ColumnSource("from", "order_status"))
        self.assertNotIn("gold_order.customer_group", a.columns)
        payment = self.gold.tables["gold_payment"]
        self.assertEqual(a.missing_required(payment), ("order_id", "payment_time", "payment_amount"))

    def test_bound_concept_wins_over_derivation(self):
        a = self.gold.availability({"gold_order_line": {"order_id", "quantity", "line_amount", "unit_price"}})
        self.assertEqual(a.columns["gold_order_line.line_amount"], ColumnSource("from", "line_amount"))

    def test_derived_input_needs_its_table(self):
        # Lines without amounts: the line table is unavailable, so no order total can be derived.
        a = self.gold.availability({"gold_order": {"order_id", "order_date"},
                                    "gold_order_line": {"order_id", "quantity"}})
        self.assertIn("gold_order", a.tables)
        self.assertNotIn("gold_order_line", a.tables)
        self.assertNotIn("gold_order.order_goods_amount", a.columns)

    def test_from_alternatives_in_order(self):
        a = self.gold.availability({"gold_order": {"order_id", "order_datetime"}})
        self.assertEqual(a.columns["gold_order.order_date"], ColumnSource("from", "order_datetime"))
        a = self.gold.availability({"gold_product": {"product_name"}})
        self.assertEqual(a.columns["gold_product.product_key"], ColumnSource("from", "product_name"))
        self.assertIn("gold_product", a.tables)


class TestValidation(unittest.TestCase):
    """Each broken gold file must be rejected with MetadataError."""

    GOLD = textwrap.dedent("""\
        version: 1
        tables:
          gold_order:
            grain: order
            description: orders
            key: [order_id]
            columns:
              order_id: {type: VARCHAR, required: true}
              order_date: {type: DATE, required: true, from: [order_date, order_datetime]}
              status: {type: VARCHAR, from: [], derive: {name: order_status}, enum: [huy, hoan_thanh]}
              order_goods_amount: {type: BIGINT, derive: {name: sum_lines, inputs: [gold_order_line.line_amount]}}
          gold_order_line:
            grain: order_line
            description: lines
            key: [order_id, line_no]
            columns:
              order_id: {type: VARCHAR, required: true, references: gold_order.order_id}
              line_no: {type: BIGINT, required: true, derive: {name: row_number}}
              line_amount: {type: BIGINT, required: true}
        """)

    def _load(self, text: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gold.yaml"
            _ = path.write_text(text, encoding="utf-8")
            _ = load_gold(load_vocabulary(), path)

    def test_valid_minimal_file_loads(self):
        self._load(self.GOLD)

    def test_rejects(self):
        g = self.GOLD
        broken = {
            "wrong version": g.replace("version: 1", "version: 2"),
            "unknown top key": g + "extra: 1\n",
            "table name without gold_": g.replace("  gold_order_line:", "  order_line_table:"),
            "unknown grain": g.replace("grain: order_line", "grain: invoice_line"),
            "unknown column key": g.replace("key: [order_id]", "key: [ma_don]"),
            "key column not required": g.replace("line_no: {type: BIGINT, required: true,", "line_no: {type: BIGINT,"),
            "unknown gold type": g.replace("line_amount: {type: BIGINT", "line_amount: {type: MONEY"),
            "unknown column field": g.replace("line_amount: {type: BIGINT, required: true}",
                                              "line_amount: {type: BIGINT, required: true, unit: vnd}"),
            "unknown from concept": g.replace("[order_date, order_datetime]", "[order_date, ngay]"),
            "concept type incompatible": g.replace("order_date: {type: DATE", "order_date: {type: BOOLEAN"),
            "no source": g.replace("status: {type: VARCHAR, from: [], derive: {name: order_status},",
                                   "status: {type: VARCHAR, from: [],"),
            "unknown derivation": g.replace("name: order_status", "name: guess_status"),
            "derivation cannot produce type": g.replace("line_no: {type: BIGINT, required: true, derive: {name: row_number}}",
                                                        "line_no: {type: DATE, required: true, derive: {name: row_number}}"),
            "unknown derive input": g.replace("[gold_order_line.line_amount]", "[gold_order_line.tien]"),
            "unknown derive concept": g.replace("inputs: [gold_order_line.line_amount]", "inputs: [tien_hang]"),
            "enum on non-varchar": g.replace("order_goods_amount: {type: BIGINT,", "order_goods_amount: {type: BIGINT, enum: [a],"),
            "dangling reference": g.replace("references: gold_order.order_id", "references: gold_order.id"),
            "reference type differs": g.replace("order_id: {type: VARCHAR, required: true, references",
                                                "order_id: {type: BIGINT, required: true, references"),
            "required not boolean": g.replace("line_amount: {type: BIGINT, required: true}",
                                              "line_amount: {type: BIGINT, required: 'yes'}"),
        }
        for label, text in broken.items():
            with self.subTest(label=label):
                self.assertNotEqual(text, g, "replacement did not apply")
                with self.assertRaises(MetadataError):
                    self._load(text)


class TestLocalReadmes(unittest.TestCase):
    """Every concept the local READMEs describe has a gold column to land in (skipped without data)."""

    def test_readme_concepts_land_in_gold(self):
        folders = sorted({p.parent for p in ROOT.glob("data/*/*/data/*/README.md")})
        if not folders:
            self.skipTest("no local SME data")
        vocab = load_vocabulary()
        used = load_gold(vocab).concepts_used()
        orphans: dict[str, set[str]] = {}
        for folder in folders:
            doc = load_readme(folder)
            assert doc is not None
            for col in readme_facts(doc, vocab).columns:
                if col.concept and col.concept not in used and col.concept not in MARKER_CONCEPTS:
                    orphans.setdefault(col.concept, set()).add(folder.name)
        self.assertEqual(orphans, {})


if __name__ == "__main__":
    _ = unittest.main()
