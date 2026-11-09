import unittest
from scripts.experiments.train_answer_score import outcome


class ScoreTests(unittest.TestCase):
    def test_normalization_and_aliases(self):
        ref={'type':'string','answer':'Cà phê-sữa','alias':['SP001']}
        for value in ['CÀ PHÊ sữa','sp001']:
            self.assertEqual(outcome({'type':'string','answer':value},ref),'correct')
        self.assertEqual(outcome({'type':'string','answer':'ca phe sua'},ref),'wrong')

    def test_list_is_ordered_and_aliases_align(self):
        ref={'type':'list','answer':['A','B'],'alias':[['1'],['2']]}
        self.assertEqual(outcome({'type':'list','answer':['1','2']},ref),'correct')
        self.assertEqual(outcome({'type':'list','answer':['2','1']},ref),'wrong')

    def test_table_rows_unordered_and_row_aliases(self):
        ref={'type':'table','answer':{'columns':['name','debt'],'rows':[['A',1],['B',2]]},'alias':[['x'],['y']]}
        pred={'type':'table','answer':{'columns':['name','debt'],'rows':[['y',2],['x',1]]}}
        self.assertEqual(outcome(pred,ref),'correct')
        pred['answer']['rows'][0][1]=3
        self.assertEqual(outcome(pred,ref),'wrong')

    def test_table_requires_entity_in_first_column(self):
        ref={'type':'table','answer':{'columns':['name','debt'],'rows':[['A',1]]},'alias':[]}
        pred={'type':'table','answer':{'columns':['debt','name'],'rows':[[1,'A']]}}
        self.assertEqual(outcome(pred,ref),'wrong')

    def test_type_and_abstention(self):
        self.assertEqual(outcome(None,{'type':'number','answer':1}),'abstain')
        self.assertEqual(outcome({'type':'number','answer':True},{'type':'number','answer':1}),'wrong')
        self.assertEqual(outcome({'type':'unanswerable'},{'type':'unanswerable'}),'correct')
        self.assertEqual(outcome({'type':'abstain'},{'type':'unanswerable'}),'abstain')

if __name__=='__main__': unittest.main()
