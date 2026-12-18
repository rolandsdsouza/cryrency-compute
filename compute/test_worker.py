import unittest
from worker import execute
class WorkerTests(unittest.TestCase):
    def test_invert(self):
        j={"type":"invert-gray-v1","width":2,"height":1,"pixels":[0,255]}
        self.assertEqual(execute(j)["pixels"],[255,0])
        self.assertEqual(execute(j),execute(j))
    def test_reject(self):
        for j in [{"type":"shell"}, {"type":"invert-gray-v1","width":1,"height":1,"pixels":[256]}]:
            with self.assertRaises(ValueError): execute(j)
if __name__=="__main__": unittest.main()
