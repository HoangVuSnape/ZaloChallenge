"""Semantic metadata: shipped YAML loads, validation is strict, matching and rule checks behave.

Synthetic inputs only, except ``TestRulebooksOnDisk`` which reads the local rulebooks when present.
"""

import re
import tempfile
import textwrap
import unittest
import unicodedata
from pathlib import Path

import duckdb

from datamate.semantic.gold_builder import status_sql
from datamate.semantic.metadata import (
    RESOURCE_DIR,
    Aggregation,
    MetadataError,
    RuleStatus,
    check_rules,
    fold,
    load_metrics,
    load_vocabulary,
    rulebook_rows,
    sql_columns,
)

ROOT = Path(__file__).resolve().parents[1]


class TestShippedMetadata(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vocab = load_vocabulary()
        cls.catalog = load_metrics(cls.vocab)

    def test_loads(self):
        self.assertGreaterEqual(len(self.vocab.concepts), 60)
        self.assertIn("order_line", self.vocab.grains)
        self.assertIn("doanh_thu", self.catalog.measures)
        self.assertIs(self.catalog.measures["ty_le_huy"].agg, Aggregation.RATIO)

    def test_no_business_ids_in_resources(self):
        for path in RESOURCE_DIR.glob("*.yaml"):
            self.assertIsNone(re.search(r"\b(biz|dev)_\d{3}\b", path.read_text(encoding="utf-8")), path.name)

    def test_python_and_duckdb_status_mapping_agree(self):
        values = ["Đã hủy", "HUỶ", unicodedata.normalize("NFD", "Đã huỷ"), "Không giao được", "trả lại",
                  "Đã hoàn hàng", "Đang giao hàng", "Chờ giao", "xong", "đã lấy", None]
        con = duckdb.connect()
        _ = con.execute("CREATE TABLE s (i INTEGER, v VARCHAR)")
        _ = con.executemany("INSERT INTO s VALUES (?, ?)", [[i, v] for i, v in enumerate(values)])
        sql_states = [r[0] for r in con.execute(f"SELECT {status_sql(self.vocab, 'v')} FROM s ORDER BY i").fetchall()]
        con.close()
        self.assertEqual([self.vocab.canonical_status(v) for v in values], sql_states)

    def test_readme_longest_match_wins(self):
        cases = {
            "mã đơn": "order_id",
            "thành tiền sau giảm": "line_amount",
            "số lượng": "quantity",
            "số lượng đã đổi ra đơn vị cơ bản": "base_quantity",
            "đơn vị tính": "unit",
            "đơn vị cơ bản": "base_unit",
            "tồn kho (đơn vị cơ bản)": "stock_on_hand",
            "tổng tiền hàng của đơn (cộng thành tiền các dòng), trước giảm giá của đơn": "order_goods_amount",
            "tổng tiền đơn": "order_total_payable",
            "số khách phải trả cho cả đơn (đã tính giảm giá của đơn và phí giao)": "order_total_payable",
            "trạng thái đơn": "order_status",
            "trạng thái phiếu nhập": "purchase_status",
            "tên khách (Khách lẻ nếu không lưu)": "customer_name",
            "số lượng khách trả lại (đơn vị cơ bản); lớn hơn 0: đơn đó có trả hàng": "returned_quantity",
        }
        for description, concept in cases.items():
            with self.subTest(description=description):
                hit = self.vocab.match_readme(description)
                self.assertIsNotNone(hit)
                assert hit is not None
                self.assertEqual(hit.concept, concept)

    def test_readme_phrases_match_whole_words_only(self):
        hit = self.vocab.match_readme("mã đơn vị")      # must not be read as order_id
        self.assertTrue(hit is None or hit.concept != "order_id")

    def test_header_fallback(self):
        self.assertEqual(self.vocab.match_header("Mã đơn hàng"), "order_id")
        self.assertEqual(self.vocab.match_header("Thành tiền"), "line_amount")
        self.assertIsNone(self.vocab.match_header("Cột lạ"))

    def test_measure_requirement_sets(self):
        revenue = self.catalog.measures["doanh_thu"]
        self.assertEqual(revenue.requirement_sets()[1], ("order_id", "order_date", "order_goods_amount"))


class TestValidation(unittest.TestCase):
    """Each broken file must be rejected with MetadataError, not loaded."""

    VOCAB = textwrap.dedent("""\
        version: 1
        grains:
          order_line: {description: lines, requires_any: [[order_id, line_amount]]}
        concepts:
          order_id: {type: key, readme: ['ma don'], header: [ma_don_hang]}
          line_amount: {type: money, readme: ['thanh tien']}
          order_date: {type: date, header: [ngay]}
        order_status:
          - {state: huy, pattern: 'huy'}
        default_order_status: hoan_thanh
        conventions:
          data_end_date: 'den het (\\d+) (\\d+) (\\d+)'
          status_evidence: {column: 'trang thai don'}
        """)
    METRICS = textwrap.dedent("""\
        version: 1
        cubes:
          cube_sales: {grain: order_line, columns: [ma_don_hang, ngay_dat, thanh_tien, trang_thai_don]}
        predicates:
          ok: {sql: "trang_thai_don <> 'huy'"}
        dimensions:
          thoi_gian: {cube: cube_sales, column: ngay_dat, requires: [order_date], grains: [month]}
        measures:
          doanh_thu: {cube: cube_sales, agg: sum, expr: thanh_tien, filters: [ok],
                      requires: [order_id, line_amount], answer: {type: number, round: 0}}
        """)

    def _write(self, folder: Path, name: str, text: str) -> Path:
        path = folder / name
        _ = path.write_text(text, encoding="utf-8")
        return path

    def _load(self, vocab: str = VOCAB, metrics: str = METRICS) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            v = load_vocabulary(self._write(folder, "v.yaml", vocab))
            _ = load_metrics(v, self._write(folder, "m.yaml", metrics))

    def test_valid_minimal_files_load(self):
        self._load()

    def test_rejects(self):
        broken = {
            "unknown vocabulary key": (self.VOCAB + "extra: 1\n", self.METRICS),
            "unknown concept type": (self.VOCAB.replace("type: money", "type: cash"), self.METRICS),
            "bad regex": (self.VOCAB.replace("'thanh tien'", "'thanh (tien'"), self.METRICS),
            "unfolded header": (self.VOCAB.replace("[ma_don_hang]", "[Mã đơn]"), self.METRICS),
            "bare no is boolean": (self.VOCAB.replace("[ma_don_hang]", "[no]"), self.METRICS),
            "grain needs unknown concept": (self.VOCAB.replace("[[order_id, line_amount]]", "[[order_id, x]]"), self.METRICS),
            "wrong version": (self.VOCAB.replace("version: 1", "version: 2", 1), self.METRICS),
            "measure needs unknown concept": (self.VOCAB, self.METRICS.replace("requires: [order_id, line_amount]", "requires: [nope]")),
            "column not in cube": (self.VOCAB, self.METRICS.replace("expr: thanh_tien", "expr: tien_lai")),
            "unknown predicate": (self.VOCAB, self.METRICS.replace("filters: [ok]", "filters: [missing]")),
            "predicate column not in cube": (self.VOCAB, self.METRICS.replace("trang_thai_don <> 'huy'", "khong_co <> 'huy'")),
            "ratio without parts": (self.VOCAB, self.METRICS.replace("agg: sum", "agg: ratio")),
            "unknown answer type": (self.VOCAB, self.METRICS.replace("type: number", "type: money")),
            "unknown time grain": (self.VOCAB, self.METRICS.replace("grains: [month]", "grains: [fortnight]")),
            "unfolded expect phrase": (self.VOCAB, self.METRICS.replace(
                "filters: [ok]", "filters: [ok], rule: {section: '1', anchor: 'X', expect: ['Không huỷ']}")),
        }
        for label, (vocab, metrics) in broken.items():
            with self.subTest(label=label), self.assertRaises(MetadataError):
                self._load(vocab, metrics)


class TestHelpers(unittest.TestCase):
    def test_fold(self):
        self.assertEqual(fold("Thành tiền (sau giảm)"), "thanh tien sau giam")
        self.assertEqual(fold("HUỶ"), fold("hủy"))
        self.assertEqual(fold(unicodedata.normalize("NFD", "Đã hủy")), "da huy")
        self.assertEqual(fold(None), "")

    def test_sql_columns(self):
        self.assertEqual(sql_columns("trang_thai_don NOT IN ('huy', 'tra_hang')"), {"trang_thai_don"})
        self.assertEqual(sql_columns("ngay_dat <= :as_of_date"), {"ngay_dat"})
        self.assertEqual(sql_columns("thanh_tien - so_luong * gia_von"), {"thanh_tien", "so_luong", "gia_von"})


class TestRuleCheck(unittest.TestCase):
    RULEBOOK = textwrap.dedent("""\
        ## 1. Đơn hàng
        | Luật | Mặc định |
        |---|---|
        | Đơn tính vào doanh thu | đơn **không huỷ** và **không trả hàng**. Bỏ **cả đơn**. Đơn đang giao vẫn tính |
        | Đơn bị huỷ | đơn có trạng thái huỷ |
        """)

    def test_rows_are_folded_and_keyed_by_first_cell(self):
        rows = rulebook_rows(self.RULEBOOK)
        self.assertIn("don tinh vao doanh thu", rows)
        self.assertNotIn("luat", {k for k in rows if k.startswith("---")})

    def test_verified_changed_missing(self):
        catalog = load_metrics(load_vocabulary())
        result = check_rules(catalog, self.RULEBOOK)
        self.assertIs(result["predicate.counts_as_revenue"].status, RuleStatus.VERIFIED)
        # The "is cancelled" row lacks "khong phai don huy" here: the rule text changed.
        self.assertIs(result["predicate.is_cancelled"].status, RuleStatus.CHANGED)
        self.assertEqual(result["predicate.is_cancelled"].missing_phrases, ("khong phai don huy",))
        self.assertIs(result["measure.lai_gop"].status, RuleStatus.MISSING)


class TestRulebooksOnDisk(unittest.TestCase):
    """Rule anchors against each local split's rulebook (skipped without local data).

    A split may omit a rule (``rule_missing``: the measure abstains on that split), but every anchor must
    resolve in at least one rulebook, so a typo still fails, and no anchor may be ``rule_changed``.
    """

    def test_all_rules_verified(self):
        catalog = load_metrics(load_vocabulary())
        paths = sorted(ROOT.glob("data/*/*/rulebook.md")) + sorted(ROOT.glob("data/raw/*/rulebook.md"))
        if not paths:
            self.skipTest("no local rulebook")
        results = {str(p.relative_to(ROOT)): check_rules(catalog, p.read_text(encoding="utf-8")) for p in paths}
        for name, result in results.items():
            changed = {k: c.missing_phrases for k, c in result.items() if c.status is RuleStatus.CHANGED}
            with self.subTest(rulebook=name):
                self.assertEqual(changed, {})
        never = [k for k in catalog.rule_refs()
                 if not any(r[k].status is RuleStatus.VERIFIED for r in results.values())]
        self.assertEqual(never, [], "anchors that resolve in no rulebook (typo?)")


if __name__ == "__main__":
    _ = unittest.main()
