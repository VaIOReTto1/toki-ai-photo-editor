"""Region labels identify the meaning of a sample, independently of edit preferences."""
import unittest
from itertools import product
from windows import TAGS, classify, group

class WindowTest(unittest.TestCase):
    def test_categories(self):
        expect={
            'YY':'clean','XX':'miss','MM':'mixedRisk','MX':'mixedRisk',
            'YX':'split','YM':'split','QQ':'unsure','QX':'unsure','QY':'unsure','QM':'unsure'}
        for a,b in product(TAGS,repeat=2):
            self.assertEqual(classify(a,b),expect.get(a+b,expect.get(b+a)))
            self.assertEqual(classify(a,b),classify(b,a))
    def test_denominators(self):
        records=[]
        for a,b in [('YYY','YYY'),('XMX','XXX'),('YQM','YXM'),('YXX','YQY')]:
            records.append(dict(reviews=[a,b],codes=[classify(i,j) for i,j in zip(a,b)]))
        r=group(records)
        self.assertEqual((r['photos'],r['anyRisk'],r['anyMiss'],r['fullAgreement']),(4,2,1,1))
        self.assertEqual(r['regions'],dict(n=12,clean=5,miss=2,mixedRisk=2,unsure=2,split=1))
        self.assertEqual(r['matrix']['X']['Y'],1)
        self.assertEqual(r['byRole']['T']['clean'],3)
    def test_empty_source(self):
        self.assertEqual(group([])['regions']['n'],0)
        self.assertEqual(group([])['anyRisk'],0)

if __name__=='__main__':
    unittest.main()
