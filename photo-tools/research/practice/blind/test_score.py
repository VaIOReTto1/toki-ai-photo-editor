import unittest
from score import evaluate, normalize, treatment, metrics, tally, by_cluster, sign_test, wilson

class ScoreTest(unittest.TestCase):
    def test_versions_and_positions_use_different_alphabets(self):
        self.assertEqual(treatment({'left':'B','choice':'B'}),'U')
        self.assertEqual(treatment({'left':'U','choice':'B'}),'B')
        self.assertEqual(treatment({'left':'U','choice':'A'}),'U')
        self.assertEqual(treatment({'left':'U','choice':'O'}),'O')
        self.assertEqual(treatment({'left':'B','choice':'T'}),'T')
        with self.assertRaises(AssertionError):
            treatment({'left':'A','choice':'T'})

    def test_deduplication_before_voting(self):
        self.assertEqual(normalize('U',['U']),'O')
        self.assertEqual(evaluate(['U','B'],[],True),'same')
        self.assertEqual(evaluate(['O','B'],['B'],False),'O')
        self.assertEqual(evaluate(['O','B'],['B'],False,True),'B')
        self.assertEqual(evaluate(['U','U'],['U'],False),'O')
        self.assertEqual(evaluate(['U','O'],[],False),'split')
        self.assertEqual(evaluate(['U','B','T'],[],False),'split')
        self.assertEqual(evaluate(['O','B','U'],['U'],False),'O')
        self.assertEqual(evaluate(['U','T','T'],[],False),'T')

    def test_no_decisive_votes_and_exact_reference_values(self):
        self.assertIsNone(sign_test(0,0))
        self.assertIsNone(wilson(0,0))
        self.assertIsNone(tally(['O','T'])['uShareOfDecisive'])
        self.assertEqual(sign_test(6,0),.03125)
        self.assertEqual(sign_test(4,4),1)
        self.assertEqual(sign_test(4,8),sign_test(8,4))
        self.assertEqual(by_cluster([1]*10),2/1024)
        self.assertEqual(by_cluster([0]*10),1.)
        self.assertEqual(by_cluster([1]*3+[0]*7),.25)
        self.assertEqual(wilson(5,5),[.2365931,.7634069])
        self.assertEqual(wilson(0,10)[0],0.)

    def test_strong_pooled_signal_in_one_cell_does_not_pass(self):
        def data(mode):
            rows=[]
            for n in range(300):
                label=mode if n<30 or mode=='B' else 'T'
                rows.append(dict(id=n,cell=n//30+1,group=str(n%3),pool='pool',primary=label,
                    positions='AAB',normalized=[label,label,'B'],credit=label,majority='B',
                    equals=[],same=False))
            return rows
        first=metrics(data('U'))
        self.assertEqual(first['primary']['netShare'],.1)
        self.assertLess(first['primary']['signP'],.05)
        self.assertEqual(first['primary']['decision'],'inconclusive')
        self.assertEqual(first['majority']['net'],-300)
        self.assertEqual(metrics(data('B'))['primary']['decision'],'declined')
        self.assertEqual(metrics(data('T'))['primary']['decision'],'inconclusive')

if __name__=='__main__':
    unittest.main()
