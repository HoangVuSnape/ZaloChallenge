import unittest
from scripts.experiments.run_normalization_qa import observed

class PipelineCoverageTests(unittest.TestCase):
    def test_distinguishes_malformed_model_output_from_transport_failure(self):
        self.assertTrue(observed({'api_error':None,'raw_response':'{}'}))
        self.assertTrue(observed({'api_error':'JSONDecodeError','raw_response':'not json'}))
        self.assertFalse(observed({'api_error':'JSONDecodeError','raw_response':''}))
        self.assertFalse(observed({'api_error':'HTTP_429','raw_response':''}))

if __name__=='__main__': unittest.main()
