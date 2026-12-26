import unittest
from study import metrics, decode, design_check, evaluate, tally

class Fresh(unittest.TestCase):
    def test_precommit(self):
        self.assertEqual(len(design_check()[1]),180)
    def test_slot_letters(self):
        self.assertEqual(decode(dict(left='V',choice='B')),'B')
        self.assertEqual(decode(dict(left='B',choice='B')),'V')
        for v in ('V','B'):
            self.assertEqual(decode(dict(left=v,choice='A')),v)
            self.assertEqual(decode(dict(left=v,choice='O')),'O')
        self.assertEqual(evaluate(['V','O'],['V'],False),'O')
        self.assertEqual(evaluate(['V','V'],[],True),'same')
        self.assertEqual(evaluate(['B','V','V'],[],False),'V')
        self.assertEqual(tally(['V','B','O','same','split','T'])['netShare'],0)
    def test_decision_needs_two_tests(self):
        def make(k,n):
            return metrics([dict(id=i,cell=1+i//18,group='scene',
                 normalized=[k,k,'O'],positions='ABO',same=False,
                 primary=k if i<n else 'T',majority='O')for i in range(180)])
        for k in ('B','V'):
            self.assertEqual(make(k,0)['primary']['decision'],'inconclusive')
            self.assertEqual(make(k,18)['primary']['decision'],'inconclusive')
            self.assertEqual(make(k,180)['primary']['decision'],'improved' if k=='V' else 'declined')
            self.assertEqual(make(k,180)['majority']['O'],180)
        self.assertEqual(make('V',90)['primary']['flipP'],.0625)
        self.assertEqual(make('B',180)['primary']['netShare'],-1)
        self.assertEqual(make('V',180)['primary']['flipP'],2/1024)

if __name__=='__main__':
    unittest.main()
