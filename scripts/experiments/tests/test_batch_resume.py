"""Exercise batch resume with fake, non-networked data and provider."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import json
import tempfile
import unittest
from scripts.experiments import openrouter_batch_qa as batch

class Response:
    def __enter__(self):return self
    def __exit__(self,*args):return None
    def read(self):return json.dumps({'model':batch.MODEL,'choices':[{'message':{'content':'{"plans":[{"item":0,"type":"abstain","sql":null}]}'}}]}).encode()

class DB:
    def close(self):pass

class BatchResumeTests(unittest.TestCase):
    def test_resume_reuses_verified_batch_without_calling_provider(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);sample=root/'sample.json';spell=root/'spell.json';dia=root/'dia.json';out=root/'out'
            record={'id':'synthetic','business_id':'fake','question':'test','as_of_date':'2026-01-01'}
            selected={'id':'synthetic','business_id':'fake','raw_question':'test'}
            normalized={'id':'synthetic','raw':'test','rules':'test','model':'test'}
            sample.write_text(json.dumps({'split':'train','records':[selected]}));spell.write_text(json.dumps({'records':[normalized]}));dia.write_text(json.dumps({'records':[normalized]}))
            source=root/'questions.jsonl';source.write_text(json.dumps(record)+'\n')
            readme=root/'README.md';readme.write_text('synthetic')
            rulebook=root/'rulebook.md';rulebook.write_text('synthetic')
            real_path=Path
            def fake_path(arg):
                value=str(arg)
                if value=='data/train/train/questions.jsonl':return source
                if value=='data/train/train/rulebook.md':return rulebook
                if value=='data/train/train/data':return root/'data'
                return real_path(arg)
            fake_data=root/'data'/'fake';fake_data.mkdir(parents=True);(fake_data/'README.md').write_text('synthetic')
            args=['prog','--sample',str(sample),'--spell',str(spell),'--diacritic',str(dia),'--outdir',str(out)]
            coverage={'units':[],'failures':[],'truncated':False}
            with patch.object(batch,'Path',side_effect=fake_path),patch.object(batch,'materialize',return_value=(DB(),coverage)),patch.object(batch,'api_key',return_value='fake'),patch.object(batch.time,'sleep'),patch.object(batch.urllib.request,'urlopen',return_value=Response()) as call,patch('sys.argv',args):
                batch.main();self.assertEqual(call.call_count,4)
            with patch.object(batch,'Path',side_effect=fake_path),patch.object(batch,'materialize',return_value=(DB(),coverage)),patch.object(batch.urllib.request,'urlopen',side_effect=AssertionError('network on resume')),patch('sys.argv',args+['--resume']):
                batch.main()
            # A transport failure may be retried explicitly; other batches stay untouched.
            raw=out/'fake-raw.json'; artifact=json.loads(raw.read_text());artifact['api_error']='HTTP_429';artifact['raw_response']='';raw.write_text(json.dumps(artifact))
            with patch.object(batch,'Path',side_effect=fake_path),patch.object(batch,'materialize',return_value=(DB(),coverage)),patch.object(batch,'api_key',return_value='fake'),patch.object(batch.time,'sleep'),patch.object(batch.urllib.request,'urlopen',return_value=Response()) as retry,patch('sys.argv',args+['--resume','--retry-unobserved']):
                batch.main();self.assertEqual(retry.call_count,1)
            self.assertEqual(len(list((out/'attempts').glob('fake-raw-*.json'))),1)

if __name__=='__main__':unittest.main()
