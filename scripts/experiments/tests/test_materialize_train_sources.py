import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts.experiments.materialize_train_sources import materialize,add_header_candidate_view,excel_date
from scripts.experiments.restricted_sqlite import query

class MaterializationTests(unittest.TestCase):
    def test_raw_header_and_truncation_are_visible(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);business=base/'demo';business.mkdir()
            with (business/'data.csv').open('w',newline='',encoding='utf-8') as f:
                csv.writer(f).writerows([['header','value'],['x','2'],['y','3']])
            with patch('scripts.experiments.materialize_train_sources.BASE',base):
                db,coverage=materialize('demo',max_rows=2)
            try:
                self.assertTrue(coverage['truncated'])
                self.assertEqual(coverage['failures'],[])
                self.assertEqual(query(db,'select c001,c002 from t_0001 order by row_number')['rows'],[['header','value'],['x','2']])
                meta=add_header_candidate_view(db,coverage['units'][0])
                self.assertEqual(meta['candidate_headers'],['header','value'])
                self.assertEqual(query(db,'select "header","value" from v_0001 order by row_number')['rows'],[['header','value'],['x','2']])
            finally: db.close()
    def test_explicit_excel_date_systems(self):
        self.assertEqual(excel_date(61,1900),'1900-03-01')
        self.assertIsNone(excel_date(60,1900))
        self.assertEqual(excel_date(0,1904),'1904-01-01')
        self.assertIsNone(excel_date('61',1900))
        self.assertIsNone(excel_date(float('nan'),1900))
    def test_rejects_path_escape(self):
        with self.assertRaises(ValueError): materialize('../..')

if __name__=='__main__': unittest.main()
