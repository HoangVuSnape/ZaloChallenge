import unittest
from scripts.experiments.score_protected_spans import preserved,score

class ProtectedSpanTests(unittest.TestCase):
    def test_unicode_and_internal_edit(self):
        raw='Bán ca\u0300 phê';span=(4,len(raw))
        self.assertTrue(preserved(raw,'Bán cà phê',*span))
        self.assertFalse(preserved(raw,'Bán cá phê',*span))
        self.assertIsNone(preserved(raw,'Bán cà phê',4,6))
    def test_review_requirements_and_unknowns(self):
        labels={'records':[{'id':'x','raw_question':'SP01 12','spans':[
            {'kind':'code','start':0,'end':4,'status':'reviewed','verdict':'accepted','annotator':'a','reviewer':'b'},
            {'kind':'number','start':5,'end':7,'status':'uncertain','annotator':'a','reviewer':'b'}]}]}
        result=score(labels,{'x':{'raw':'SP01 12','changed':'SP02 12'}})
        self.assertEqual(result['raw']['code']['preserved'],1)
        self.assertEqual(result['changed']['code']['changed'],1)
        self.assertEqual(result['raw']['number']['unreviewed_or_unresolved'],1)

if __name__=='__main__': unittest.main()
