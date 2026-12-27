from fractions import Fraction
from itertools import product
import unittest

from crosscheck import recover, pull, outcome, primary_math, flips, records

class ReplayTest(unittest.TestCase):
    def test_visible_labels_recover_locked_choices(self):
        got=recover()
        self.assertEqual([x for x,_ in got.values()],list(records('choices')))

    def test_printed_glyph_beats_named_order(self):
        page={('u01','v3',5):('G004',[
            {'title':'05  A','pixels':'d','tile':'yellow'},
            {'title':'05  B','pixels':'e','tile':'red'}])}
        i,strip=pull(page,{'team':'u01','page':3,'line':5,'order':'ZZ'})
        self.assertEqual((i,strip['B']),('G004',('e','red')))
        self.assertFalse(page)
        used=set()
        pair={(i,frozenset(('red','yellow'))): [('red','yellow','red'),('yellow','red','red')]}
        self.assertEqual(outcome(i,strip['A'],strip['B'],pair,used),'W')
        self.assertEqual(outcome(i,strip['B'],strip['A'],pair,used),'L')
        self.assertEqual(len(used),1)
        for voted in ('T','R','yellow'):
            next(iter(pair.values()))[-1]=('yellow','red',voted)
            self.assertEqual(outcome(i,strip['A'],strip['B'],pair,used),'split')
        for voted in ('T','R'):
            for k in pair:
                pair[k]=[('red','yellow',voted),('yellow','red',voted)]
            self.assertEqual(outcome(i,strip['A'],strip['B'],pair,used),voted)
        self.assertEqual(outcome(i,('1','X'),('2','X'),{},set()),'display')
        self.assertEqual(outcome(i,('1','X'),('1','X'),{},set()),'same')
        with self.assertRaises(AssertionError):
            outcome(i,('1','X'),('1','Y'),{},set())

    def test_flip_count_is_exact_even_with_zeros(self):
        for v in [(0,),(-3,),(-1,2,0,-4,1),(2,-2,0,0),(3,3,3,3,0,0)]:
            expected=sum(abs(sum(w))>=abs(sum(v)) for w in product(*[(i,-i) for i in v]))
            self.assertEqual(flips(v),Fraction(expected,2**len(v)))

    def test_distinguishes_item_and_block_tail(self):
        a=primary_math(['W']*8+['same']*592)
        self.assertEqual(a['pSign'],Fraction(1,128))
        self.assertEqual(a['pCluster'],1)
        self.assertAlmostEqual(a['wilson'][1],1)
        b=primary_math((['W']+['T']*23)*25)
        self.assertEqual(b['pSign'],b['pCluster'])
        self.assertEqual(b['pCluster'],Fraction(1,2**24))
        self.assertIsNone(primary_math(['split']*600)['wilson'])

if __name__=='__main__':
    unittest.main()
