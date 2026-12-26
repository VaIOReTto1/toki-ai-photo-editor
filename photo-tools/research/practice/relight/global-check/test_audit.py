import unittest
import audit as a
from collections import Counter

class Base(unittest.TestCase):
    def test_each_input_on_both_arms_is_swapped_and_spread(self):
        slots=a.layout()
        self.assertEqual(len(slots),720)
        source={q['id']:q for q in a.rows(a.SOURCE/'inputs.tsv')}
        for r in (1,2):
            for s in range(1,7):
                batch=[v for v in slots if (v['round'],v['session'])==(r,s)]
                self.assertEqual(len({q['id'] for q in batch}),60)
                self.assertEqual(Counter(source[q['id']]['group'] for q in batch),
                                 {'portrait':10,'scene':30,'mobile':20})
                for k in 'BV':
                    self.assertEqual(Counter(source[q['id']]['cell'] for q in batch if q['mode']==k),
                                     {str(i):3 for i in range(1,11)})
        self.assertEqual(len({(q['id'],q['mode'],q['left'])for q in slots}),720)

    def test_two_distinct_meanings_of_a_b(self):
        self.assertEqual([a.translate('B',n)for n in 'ABOT'],list('BAOT'))
        self.assertEqual([a.translate('A',n)for n in 'ABOT'],list('ABOT'))
        for pick,answers,t in [('A','BB','alternate'),('B','BB','confirm'),('B','AB','opposed'),
                    ('A','TT','tie'),('O','OA','split'),('A','OO','original'),('O','OO','original'),('O','BB','edit')]:
            self.assertEqual(a.tag(pick,answers),t)
            self.assertEqual(a.tag(pick,answers,True),'same')

if __name__=='__main__':
    unittest.main()
