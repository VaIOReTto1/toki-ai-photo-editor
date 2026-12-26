import itertools
import unittest

from analysis import cluster, holm, primary, result, sign, summarize, wilson


class Results(unittest.TestCase):
    def test_double_judgment(self):
        def trial(*votes, same=False, display=False):
            return dict(cell=1, same=same, display=display, votes=list(votes))
        r=summarize([trial(x,y) for x in 'WLTR' for y in 'WLTR']+[trial(same=True),trial(display=True)])
        self.assertEqual((r['shown'],r['split'],r['net'],r['reject'],r['tie'],r['n']),(16,12,0,1,1,18))
        for key in ('same','display'):
            with self.assertRaises(AssertionError):
                result(trial('W','W',**{key:True}))

    def test_extremes(self):
        self.assertIsNone(wilson(0,0))
        self.assertAlmostEqual(wilson(1,0)[0],.2065493,places=5)
        self.assertEqual(sign(0,0),1)
        self.assertEqual(sign(0,6),.03125)
        self.assertEqual(cluster([0,0,0]),1)
        self.assertEqual(cluster([3]*5+[0]*20),.0625)
        for d in ([-1,2,3,0,-2],[3,2,1,-1,1,1],[4,1,1,0,2]):
            outcomes=[abs(sum(xs)) for xs in itertools.product(*[(x,-x) for x in d])]
            self.assertEqual(cluster(d),sum(x>=abs(sum(d)) for x in outcomes)/len(outcomes))

    def test_holm(self):
        out={str(i):dict(net=1,p=p)for i,p in enumerate([.01,.011,.02,.09])}
        holm(out)
        self.assertEqual([v['pHolm']for v in out.values()],[.04,.04,.04,.09])
        self.assertEqual(out['3']['decision'],'inconclusive')

    def test_census(self):
        data=[dict(id=f'G{i+1:03d}',mode=mode,stage=stage,cell=i//24+1,same=True,display=True,votes=[])
              for mode in 'HD' for stage in ('base','final') for i in range(600)]
        self.assertTrue(all(v['decision']=='inconclusive' for v in primary(data).values()))
        with self.assertRaises(AssertionError):
            primary(data[1:])


if __name__=='__main__':
    unittest.main()
