import unittest
from scripts.experiments.score_normalization_labels import score

class NormalizationLabelScoreTests(unittest.TestCase):
    def test_reviewed_alternatives_and_unresolved_are_separate(self):
        labels={'records':[{'id':'a','business_id':'b','status':'reviewed','alternatives_complete':True,
            'annotator':'one','reviewer':'two','accepted_normalizations':['cà phê','cà-phê']},
            {'id':'b','business_id':'b','status':'uncertain','alternatives_complete':False,
             'annotator':'one','reviewer':'two','accepted_normalizations':[]}]}
        result=score(labels,{'a':{'raw':'ca\u0300 phê','model':'cà-phê'},'b':{'raw':'x','model':'y'}})
        for name in ('raw','model'):
            self.assertEqual(result[name]['overall']['questions'],2)
            self.assertEqual(result[name]['overall']['scored'],1)
            self.assertEqual(result[name]['overall']['exact_match'],1)
            self.assertEqual(result[name]['overall']['unreviewed_or_unresolved'],1)
    def test_self_review_and_mismatched_conditions(self):
        row={'id':'a','business_id':'b','status':'reviewed','alternatives_complete':True,'annotator':'same','reviewer':'same','accepted_normalizations':['x']}
        self.assertEqual(score({'records':[row]},{'a':{'raw':'x'}})['raw']['overall']['unreviewed_or_unresolved'],1)
        with self.assertRaises(ValueError):score({'records':[row]},{'other':{'raw':'x'}})

if __name__=='__main__':unittest.main()
