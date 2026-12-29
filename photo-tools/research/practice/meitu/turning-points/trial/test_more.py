"""Tests on invented votes and plain colour triples. No downloads, no study answers."""
import unittest
import sys
import numpy as np
from study import HERE
import maskscore as m
import explore
import opposite
from hides import selected, SHOWN
import choices
import diagnose
sys.path.insert(0,str(HERE.parent/'daylight'))
import compare as cc


def artificial(i):
    n=np.array([1,2,3])
    return dict(lot=i,group='scene',options={'full':[('a',),('b',)],'action':[('a','c'),('a','c')],
                      'aim':[(),('b',)]},
                errors=np.array([np.outer(n,[1,2,3]),np.outer(5-n,[1,2,3])]),
                lengths=n,numbers=5*n,dual=np.array([True,False,False]),
                same={t:np.array(['X','Y','X']) for t in ('action','aim')},
                order=[[0,1,2],[2,0,1]])


class Extra(unittest.TestCase):
    def test_luminosity_and_temperature(self):
        rgb=np.array([[140,80,50],[74,182,124],[173,119,164]],float)/255
        gain=1.24
        boosted=((rgb+.055)*gain**(1/2.4)-.055)*255
        old,eq,ok=cc.components(rgb*255)
        new,other,ok2=cc.components(boosted)
        assert ok.all() and ok2.all()
        np.testing.assert_allclose(new,old*gain**(1/3),rtol=1e-8)
        np.testing.assert_allclose(eq,other,rtol=1e-8)
        _,_,infra=cc.components(np.array([[0,0,0],[241,250,241],[255,255,255],[50,50,50]]))
        self.assertEqual(infra.tolist(),[False,False,False,True])
        p=diagnose.chroma(np.tile(rgb*255,(40,1)),np.tile(boosted,(40,1)))
        np.testing.assert_allclose(p['both']['residual'],[0,0],atol=1e-8)
        self.assertGreater(p['both']['raw'][1],0)

    def test_colour_range(self):
        self.assertEqual(cc.decide([2.5,2,3],2),0)
        self.assertEqual(cc.decide([3.1,2.5,4],2),1)
        self.assertEqual(cc.decide([-4,-5,-2.1],2),-1)
        self.assertEqual(cc.delta([[[2],[1],[4]],[[3],[2],[5]]],0),[1,-2,4])

    def test_presentation(self):
        self.assertEqual(SHOWN,dict(m='x',n='y',r='x',t='y'))
        for j,both in choices.schedule().items():
            for code in ('0','1','2','3','12','13','23','123'):
                self.assertEqual(selected(code,both[SHOWN['m']]),selected(code,both['x']))
                self.assertEqual(selected(code,both[SHOWN['t']]),selected(code,both['y']))

    def test_masked_votes(self):
        fake=[artificial(i)for i in range(1,11)]
        sample=m.measure(fake)
        a=sample['conditions']['action']
        np.testing.assert_allclose(a['score'],[5,0,5])
        self.assertEqual(a['dual']['onePicked'],10)
        self.assertEqual(a['dual']['one'],20)
        self.assertEqual(a['identical']['withTwin'],20)
        self.assertFalse(a['identical']['split'])
        self.assertEqual(a['agreed']['n'],0)
        np.testing.assert_allclose(a['all']['errors'],[[2,4,6],[3,6,9]])
        b=sample['conditions']['aim']
        self.assertEqual(b['all']['n'],10)
        self.assertEqual(b['agreement']['skip'],10)
        np.testing.assert_allclose(b['score'],[0,5,0])
        q=sample['comparison']['action-full']
        np.testing.assert_allclose(q['delta'],[0,-.5,.5])
        self.assertEqual(q['counts']['overlap'],10)
        fake[0]['options']['action']=[('a',),('c',)]
        self.assertEqual(m.condition(fake,'action')['identical']['split'],2)

    def test_two_way_checks(self):
        pool=[(k,{'order':{'u':[0,1],'v':[1,0]}}) for k in range(1,21)]
        def duos(h,j):
            def returns(side,x):
                raw='\n'.join(f"{k}|{x}|"+("近|0" if x=="AB" else "彩|1")+"|窗边保留了暖光" for k in range(1,21))
                return opposite.decode(raw.encode(),side,1,pool)[1]
            decisions=[returns('h',h),returns('j',j)]
            return dict(p=[d['picks'] for d in decisions],decisions=decisions,
                        n=2,chief=None,errors=np.stack([np.zeros((4,5)),np.ones((4,5))]))
        counts=[duos(*q)for q in [('A','B'),('B','A'),('A','A'),('B','B'),('B','AB')]]
        self.assertEqual(tuple(map(opposite.category,counts)),opposite.CATS)
        d=opposite.describe(list(zip(counts,[counts[0],counts[1],counts[0],counts[2],counts[0]])))
        self.assertEqual(d['before']['counts']['tie'],1)
        self.assertEqual(d['after']['labels']['original'],3)
        self.assertEqual(d['transitions']['bothFirst']['original'],1)
        self.assertEqual(d['allFour']['all']['n'],2)
        np.testing.assert_allclose(d['allFour']['all']['mean'],.5)
        with self.assertRaises(AssertionError):
            duos('BA','A')

    def test_source_bins_keep_ties(self):
        b=explore.bins([{'top':k}for k in (0,1,4,8)],[{'top':k}for k in (0,1,4,7,8)],'top')
        self.assertEqual([v['n']for v in b['rows']],[2,1,2])


if __name__=='__main__':
    unittest.main()
