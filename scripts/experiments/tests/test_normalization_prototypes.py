"""Regression tests for experimental normalization evidence-preservation seams."""
import unittest
from scripts.experiments.rule_candidates import normalize
from scripts.experiments.source_aware_guard_probe import guard
from scripts.experiments.typing_candidates import candidates


class NormalizationTests(unittest.TestCase):
    def test_nfc_mapping_preserves_raw_offsets(self):
        raw='đa\u0302\u0301y đc SP02'
        result=normalize(raw)
        self.assertEqual(result['nfc'], 'đấy đc SP02')
        for item in result['candidates'] + result['protected_candidates']:
            span=item['raw_span']
            self.assertIsNotNone(span)
            self.assertEqual(raw[span['start']:span['end']],span['text'])
        self.assertEqual(result['primary'],result['nfc'])

    def test_ambiguous_abbreviation_is_not_promoted(self):
        result=normalize('dt 50k')
        self.assertEqual(result['primary'],'dt 50k')
        self.assertEqual(result['candidates'][0]['meanings'], ['doanh thu','điện thoại'])
        self.assertTrue(any(item['text']=='50k' for item in result['protected_candidates']))

    def test_telex_and_vni_forms_remain_candidates(self):
        for word in ['ddieenj','d9ie6n5']:
            self.assertIn('điện',[candidate['text'] for candidate in candidates(word)])
            self.assertEqual(normalize(word)['primary'],word)
        self.assertTrue(normalize('d9ie6n5')['protected_candidates'])

    def test_source_gate_falls_back_if_name_or_number_changes(self):
        self.assertEqual(guard('sữa 12','sữa 12','sửa 12',['sữa']),'sữa 12')
        self.assertEqual(guard('sp 12','sp 12','sp 13',[]),'sp 12')
        self.assertEqual(guard('dthu 12','doanh thu 12','doanh thu 12',['dthu']),'dthu 12')
        self.assertEqual(guard('thang 12','thang 12','tháng 12',[]),'tháng 12')

if __name__=='__main__': unittest.main()
