"""Context builder and per-question schema (answer-path ticket 10), on synthetic gold.

Gold: March 2025 sales of "Cà phê" and "Trà" (see ``test_query_metric_path``); a product list is added
only where a test needs the products cube.
"""

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from datamate.query import (
    ContextParams,
    FewShotExample,
    FewShotPool,
    answer_question,
    build_context,
)
from tests.query_helpers import RULEBOOK, FakeModel, sme_gold
from tests.test_query_metric_path import LINES, ORDERS

PRODUCTS = """
CREATE TABLE gold_product AS SELECT * FROM (VALUES
  ('SP1', 'Cà phê', 'Đồ uống', 'ly', 60, 100),
  ('SP2', 'Trà',    'Đồ uống', 'ly', 50, 100)
) t(product_key, product_name, product_group, base_unit, cost_per_base_unit, current_price)
"""
AS_OF = dt.date(2025, 4, 30)
QUESTION = "Doanh thu của Cà phê tháng 3/2025 là bao nhiêu?"


def sales_gold():
    return sme_gold([ORDERS, LINES], {"gold_order", "gold_order_line"})


def product_gold():
    return sme_gold([ORDERS, LINES, PRODUCTS], {"gold_order", "gold_order_line", "gold_product"})


def context(question: str = QUESTION, gold=None, **kw: Any):
    g = gold or sales_gold()
    candidates = g.entity_index().candidates(question)
    return build_context(question, AS_OF, g, RULEBOOK, candidates, **kw)


def label(measure: str, **extra: Any) -> dict[str, Any]:
    return {"reasoning": "r", "measure": measure, "filters": [], "value_filters": [], "time": None,
            "group_by": None, "output": "value", "k": None, "compare": None, "having": None, "trend": None,
            **extra}


def example(qid: str, question: str, query: dict[str, Any], business: str = "shop_a", holdout: bool = False):
    return FewShotExample(qid, business, question, query, holdout)


def filter_enum(schema: Any) -> dict[str, list[str]]:
    """dimension -> allowed filter values, read from the metric-query branch of the schema."""
    query = schema["anyOf"][0] if "anyOf" in schema else schema
    items = query["properties"]["filters"].get("items", {}).get("anyOf", [])
    return {i["properties"]["dimension"]["const"]: i["properties"]["value"]["enum"] for i in items}


def measure_enum(schema: Any) -> list[str]:
    query = schema["anyOf"][0] if "anyOf" in schema else schema
    return query["properties"]["measure"]["enum"]


class TestAvailableCatalog(unittest.TestCase):
    def test_sales_only_shop_sees_no_product_catalog_measure(self):
        ctx = context()
        self.assertIn("doanh_thu", ctx.prompt)
        self.assertNotIn("so_san_pham", ctx.prompt)
        self.assertNotIn("nhom_hang", ctx.prompt)
        self.assertNotIn("so_san_pham", measure_enum(ctx.schema))

    def test_shop_with_product_list_sees_it(self):
        ctx = context(gold=product_gold())
        self.assertIn("so_san_pham", ctx.prompt)
        self.assertIn("nhom_hang", ctx.prompt)
        self.assertIn("so_san_pham", measure_enum(ctx.schema))

    def test_catalog_carries_vietnamese_description_and_aliases(self):
        ctx = context()
        self.assertIn("mô tả", ctx.prompt)
        self.assertIn("dthu", ctx.prompt)

    def test_no_sample_rows_only_linked_values(self):
        ctx = context()
        self.assertIn("Cà phê", ctx.prompt)
        self.assertNotIn("Trà", ctx.prompt)          # a gold value the question does not name
        self.assertNotIn("HD1", ctx.prompt)          # no order rows


class TestSchema(unittest.TestCase):
    def test_reasoning_comes_first_and_is_capped(self):
        ctx = context(params=ContextParams(reasoning_max_chars=123))
        query = ctx.schema["anyOf"][0] if "anyOf" in ctx.schema else ctx.schema
        self.assertEqual(next(iter(query["properties"])), "reasoning")
        self.assertEqual(query["required"][0], "reasoning")
        self.assertEqual(query["properties"]["reasoning"]["maxLength"], 123)

    def test_filter_enum_holds_only_candidates(self):
        ctx = context()
        self.assertEqual(filter_enum(ctx.schema), {"mat_hang": ["Cà phê"]})

    def test_value_outside_candidates_is_rejected(self):
        bad = label("doanh_thu", filters=[{"dimension": "mat_hang", "value": "Trà"}],
                    time={"kind": "month", "month": 3, "year": 2025})
        result = answer_question("q1", QUESTION, AS_OF, sales_gold(), RULEBOOK, None, FakeModel(bad))
        self.assertEqual(result.answer.type, "abstain")
        self.assertIn("entity_not_linked", result.answer.reason or "")

    def test_candidate_cap_applies_to_prompt_and_schema(self):
        ctx = context(params=ContextParams(max_candidates=0))
        self.assertEqual(filter_enum(ctx.schema), {})
        self.assertNotIn("Cà phê (", ctx.prompt)


class TestRulebookAndProfile(unittest.TestCase):
    def test_rows_of_the_asked_measure_only(self):
        ctx = context()
        self.assertIn("Doanh thu một đơn", ctx.prompt)
        self.assertIn("Đơn tính vào doanh thu", ctx.prompt)   # predicate of the measure
        self.assertNotIn("Tỉ lệ đơn huỷ trong kỳ", ctx.prompt)

    def test_profile_has_data_range_and_tables(self):
        ctx = context()
        self.assertIn("2025-03-01 .. 2025-04-01", ctx.prompt)
        self.assertIn("gold_order_line", ctx.prompt)


class TestFewShot(unittest.TestCase):
    POOL = [
        example("e1", "Doanh thu tháng 2 là bao nhiêu?", label("doanh_thu")),
        example("e2", "Doanh thu của Bánh tháng 5?", label("doanh_thu"), business="asked_shop"),
        example("e3", "Doanh thu tuần trước?", label("doanh_thu"), holdout=True),
        example("e4", "Có bao nhiêu sản phẩm trong danh mục doanh thu?", label("so_san_pham")),
        example("e5", "Số đơn hôm qua?", label("so_don")),
    ]

    def test_excludes_asked_shop_holdout_and_unservable_examples(self):
        ctx = context(pool=FewShotPool(self.POOL), business_id="asked_shop")
        ids = [i for i, _ in ctx.few_shot]
        self.assertIn("e1", ids)
        self.assertNotIn("e2", ids)   # the asked shop's own question
        self.assertNotIn("e3", ids)   # holdout business
        self.assertNotIn("e4", ids)   # measure this shop cannot serve
        self.assertNotIn("Doanh thu tuần trước", ctx.prompt)

    def test_most_similar_first_and_k_respected(self):
        full = context(pool=FewShotPool(self.POOL))
        scores = [s for _, s in full.few_shot]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(full.few_shot[0][0], "e1")       # shares "doanh thu", "tháng", "là bao nhiêu"
        one = context(pool=FewShotPool(self.POOL), params=ContextParams(few_shot_k=1))
        self.assertEqual(one.few_shot, full.few_shot[:1])

    def test_pool_loads_from_jsonl(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pool.jsonl"
            rows = [{"id": e.id, "business_id": e.business_id, "question": e.question, "query": e.query,
                     "holdout": e.holdout} for e in self.POOL]
            path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
            pool = FewShotPool.load(path)
        self.assertEqual([e.id for e in pool.examples], ["e1", "e2", "e4", "e5"])

    def test_unknown_method_is_refused(self):
        with self.assertRaises(ValueError):
            _ = ContextParams(few_shot_method="embedding")


class TestTokenBudget(unittest.TestCase):
    POOL = FewShotPool([example(f"e{i}", f"Doanh thu tháng {i} của Cà phê?", label("doanh_thu")) for i in range(1, 6)])

    def test_reports_length_within_budget(self):
        ctx = context(pool=self.POOL)
        self.assertFalse(ctx.over_budget)
        self.assertEqual(ctx.dropped, ())
        self.assertLessEqual(ctx.tokens, ctx.budget)
        self.assertEqual(ctx.tokens, ContextParams().count_tokens(ctx.prompt))

    def test_cuts_few_shot_then_rulebook_then_profile(self):
        full = context(pool=self.POOL)
        bare = context(pool=self.POOL, params=ContextParams(token_budget=1))
        self.assertTrue(bare.over_budget)
        kinds = [d.split(":")[0] for d in bare.dropped]
        self.assertEqual(kinds, ["few_shot"] * len(full.few_shot)
                         + ["rulebook_row"] * len(full.rulebook_rows) + ["profile"])
        self.assertIn("Câu hỏi: " + QUESTION, bare.prompt)      # never cut
        self.assertIn("doanh_thu", bare.prompt)

    def test_cuts_least_similar_example_first(self):
        full = context(pool=self.POOL)
        params = ContextParams(token_budget=full.tokens - 1)
        cut = context(pool=self.POOL, params=params)
        self.assertEqual(cut.dropped, (f"few_shot:{full.few_shot[-1][0]}",))
        self.assertFalse(cut.over_budget)


class TestAnswerLog(unittest.TestCase):
    def test_log_records_context(self):
        query = label("doanh_thu", time={"kind": "month", "month": 3, "year": 2025})
        model = FakeModel(query)
        result = answer_question("q1", QUESTION, AS_OF, sales_gold(), RULEBOOK, None, model)
        self.assertEqual(result.answer.type, "number")
        self.assertIn("tokens", result.log["context"])
        self.assertIn("Catalog của shop", model.prompts[0])


if __name__ == "__main__":
    _ = unittest.main()
