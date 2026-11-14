"""The guided-decoding schema avoids keywords vLLM's xgrammar backend lacks (else: slow outlines fallback)."""

import unittest
from typing import Any

from datamate.query import answer_schema, decoding_schema
from datamate.query.metric_query import XGRAMMAR_UNSUPPORTED


def _keywords(node: Any, *, names: bool = False) -> set[str]:
    """Every schema keyword used in ``node`` (property names excluded)."""
    found: set[str] = set()
    if isinstance(node, dict):
        for k, v in node.items():
            if not names:
                found.add(k)
            found |= _keywords(v, names=not names and k == "properties")
    elif isinstance(node, list):
        for v in node:
            found |= _keywords(v)
    return found


class TestDecodingSchema(unittest.TestCase):
    def test_the_answer_schema_sent_to_the_model_has_no_unsupported_keyword(self):
        full = answer_schema(["doanh_thu", "so_don"], {"kenh": ["Zalo OA", "Tại quầy"]}, ["cong_no"])
        self.assertTrue(_keywords(full) & XGRAMMAR_UNSUPPORTED)          # the full schema has bounds
        sent = decoding_schema(full)
        self.assertEqual(_keywords(sent) & XGRAMMAR_UNSUPPORTED, set())
        # everything else is kept: enums, consts, required fields
        query = sent["anyOf"][0]
        self.assertEqual(query["properties"]["measure"], {"enum": ["doanh_thu", "so_don"]})
        self.assertEqual(query["properties"]["reasoning"], {"type": "string"})
        self.assertIn("reasoning", query["required"])

    def test_no_linked_value_still_forces_empty_filters_after_stripping(self):
        # without candidates the only valid filters is []; the bound must survive decoding_schema
        sent = decoding_schema(answer_schema(["doanh_thu"], {}, ["cong_no"]))
        self.assertEqual(sent["anyOf"][0]["properties"]["filters"], {"type": "array", "const": []})

    def test_a_property_named_like_a_keyword_is_kept(self):
        schema = {"type": "object", "properties": {"pattern": {"type": "string", "pattern": "^a$"},
                                                   "maximum": {"type": "integer", "maximum": 3}}}
        self.assertEqual(decoding_schema(schema),
                         {"type": "object", "properties": {"pattern": {"type": "string"},
                                                           "maximum": {"type": "integer"}}})


if __name__ == "__main__":
    unittest.main()
