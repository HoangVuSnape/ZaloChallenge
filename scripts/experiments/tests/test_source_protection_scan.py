import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts.experiments.source_protection_scan import scan
from scripts.experiments.contextual_rule_baseline import apply

class SourceProtectionTests(unittest.TestCase):
    def test_exact_source_match_blocks_rule_and_reports_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);folder=base/'biz';folder.mkdir()
            with (folder/'items.csv').open('w',encoding='utf-8',newline='') as f:csv.writer(f).writerows([['name'],['dthu'],['Cà phê']])
            question='tổng dthu tháng này'
            with patch('scripts.experiments.source_protection_scan.BASE',base):result=scan('biz',{'q':question})
            self.assertEqual(result['coverage']['status'],'complete')
            spans=result['questions']['q']['matches']
            self.assertTrue(any(question[x['start']:x['end']]=='dthu' for x in spans))
            self.assertEqual(apply(question,source_protected_spans=spans,source_coverage='complete')['primary'],question)
    def test_empty_source_is_not_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);(base/'biz').mkdir()
            with patch('scripts.experiments.source_protection_scan.BASE',base):result=scan('biz',{'q':'dthu'})
            self.assertEqual(result['coverage']['status'],'failed')
    def test_rejects_path_escape(self):
        with self.assertRaises(ValueError):scan('../..',{'q':'x'})

if __name__=='__main__':unittest.main()
