import unittest
from scripts.experiments.prepare_span_review import raw_occurrences

class SpanReviewTests(unittest.TestCase):
    def test_maps_decomposed_vietnamese_to_raw_offsets(self):
        raw='Bán ca\u0300 phe\u0302 su\u031b\u0303a hôm nay'
        matches=raw_occurrences(raw,'cà phê sữa')
        self.assertEqual(len(matches),1)
        span=matches[0]
        self.assertEqual(raw[span['start']:span['end']], 'ca\u0300 phe\u0302 su\u031b\u0303a')
        self.assertEqual(span['text'],raw[span['start']:span['end']])

if __name__=='__main__':unittest.main()
