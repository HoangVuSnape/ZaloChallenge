import unittest
from scripts.experiments.contextual_rule_baseline import apply

class ContextualBaselineTests(unittest.TestCase):
    def test_requires_complete_scope_and_relevant_context(self):
        q='tổng dthu tháng này là bao nhiu'
        self.assertEqual(apply(q)['primary'],q)
        self.assertEqual(apply(q,source_coverage='partial')['primary'],q)
        r=apply(q,source_coverage='complete')
        self.assertEqual(r['primary'],'tổng doanh thu tháng này là bao nhiêu')
        self.assertEqual(len(r['changes']),2)
        self.assertEqual(apply('dthu',source_coverage='complete')['primary'],'dthu')
    def test_protected_source_overlap_blocks_replacement(self):
        q='tổng dthu tháng này'
        r=apply(q,source_coverage='complete',source_protected_spans=[{'start':5,'end':9}])
        self.assertEqual(r['primary'],q)
        self.assertEqual(len(r['candidates']),1)
    def test_number_and_ambiguous_keys_are_not_promoted(self):
        for q in ('giá 50k','dt tháng này','bán đc bn'):
            self.assertEqual(apply(q,source_coverage='complete')['primary'],q)
    def test_invalid_source_span_is_rejected(self):
        with self.assertRaises(ValueError):apply('dthu',source_coverage='complete',source_protected_spans=[{'start':0,'end':20}])

if __name__=='__main__':unittest.main()
