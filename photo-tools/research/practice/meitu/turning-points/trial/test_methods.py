"""Checks of the study arithmetic on synthetic numbers, no files from the archive."""
import unittest
import numpy as np

from study import ARMS, r, s
import choices
import layout
import visual
import card
import review
from score_trial import compare, spread


class Arithmetic(unittest.TestCase):
    def test_stable_and_proportional_ties(self):
        src=np.array([[10]*3,[10]*3,[10]*3,[40]*3],float)
        end=src+np.array([[12]*3,[3]*3,[6]*3,[2]*3],float)
        y,alt,all0=r.tone(src,end)
        np.testing.assert_allclose(y,[12,4.5,2])
        np.testing.assert_allclose(alt,[7,7,2])
        self.assertAlmostEqual(all0,5.75)
        self.assertAlmostEqual(np.dot(y,r.WEIGHTS),all0)
        self.assertAlmostEqual(np.dot(alt,r.WEIGHTS),all0)
        # A tie across both quartiles includes the middle only once.
        f=np.full((7,3),10.)
        k,t,mean=r.tone(f,f+np.arange(7)[:,None])
        np.testing.assert_allclose(t,[3,3,3])
        self.assertAlmostEqual(mean,3)
        np.testing.assert_allclose(k,[0,3,6])

    def test_no_change_not_equal_to_a_lift_on_direct_error(self):
        index=s.grade(dict(y=[19,19,19],c=[0,0]), [visual.ZERO])
        for key in ('direct','overall','bias'):
            self.assertAlmostEqual(index[key],19.)
        for key in ('pair','width','targetWidth','tied'):
            self.assertEqual(index[key],0)
        self.assertEqual(index['relative'].sum(),0)
        case=dict(y=[0,-5,12],tied=[0,-5,12],overall=.5,c=[-2,3,4,-5])
        g=s.grade(dict(y=[0,0,0],c=[0,1]),[case])
        np.testing.assert_array_equal(g['colors'],[1,1,0,0])
        np.testing.assert_array_equal(g['relative'],[0,2,0])
        self.assertEqual(g['pair'],(5+17+12)/3)

    def test_votes_per_original(self):
        case=dict(y=[0,0,-12],tied=[0,0,-12],overall=-3.,c=[0]*4)
        p=dict(y=[0,0,7],c=[0,0])
        z=s.grade(p,[visual.ZERO,case])
        self.assertAlmostEqual(z['pair'],(7+19)/3)
        alternatives=[{'y':[0,0,12]},case,visual.ZERO]
        for value,row in [(-7,0),(-6,1),(6,1),(7,2)]:
            m=spread([0,0,value],alternatives)
            expected=np.zeros((3,3))
            expected[row,:]=1/3
            np.testing.assert_allclose(m,expected)
        self.assertEqual(s.direction(2,2),0)

    def test_original_card(self):
        # Display code thresholds and channel limits are deliberately separate.
        rgb=np.array([[[255,0,0],[255,255,255]],[[0,0,0],[0,0,0]]],np.uint8)
        card0=card.describe(rgb)
        self.assertIn('Y245=25.0%',card0)
        self.assertIn('RGB250=50.0%',card0)
        self.assertIn('C40=25.0%',card0)
        self.assertIn('D=0~M=27~H=255',card0)

    def test_sign_enumeration_and_imbalance(self):
        rows=[]
        for b in range(1,11):
            for _ in range(2 if b==1 else 1):
                a={k:0. for k in ('pair','direct','overall','tied')}
                c={k:1. if b==1 else 2. for k in a}
                rows.append(dict(lot=b,eval={'a':a,'c':c}))
        result=compare(rows,'a','c')
        x=result['paired']['pair']
        self.assertEqual(x['signs'],1024)
        self.assertEqual(x['extremes'],2)
        self.assertAlmostEqual(x['delta'],1.9)
        self.assertAlmostEqual(x['perImage'],20/11)
        np.testing.assert_array_equal(x['photo'],[0,0,11])
        self.assertEqual(result['gapOverall'][2,2],11)

class Ballots(unittest.TestCase):
    def test_balance_and_ties(self):
        d=choices.schedule()
        self.assertEqual(len(d),300)
        for i,t in d.items():
            self.assertFalse(any(a==b for a,b in zip(t['x'],t['y'])))
        self.assertEqual(choices.selected('13','cab'),('b','c'))
        self.assertEqual(choices.selected('0','bac'),())
        with self.assertRaises(ValueError):
            choices.selected('21','abc')
        np.testing.assert_allclose(review.rank([2,3,2]),[[.5,.5,0],[0,0,1],[.5,.5,0]])
        np.testing.assert_allclose(review.points(('a','c')),[.5,0,.5])
        np.testing.assert_allclose(review.points(()),[0.,0.,0.])

    def test_text_summary(self):
        data=[dict(choice=[('a',),('a',)],g='scene',where=[[1,0,0],[0,1,0]],
                   length=[2,2,3],count=[0,1,2],quality=[2,2,4]),
              dict(choice=[('a','c'),()],g='scene',where=[[.5,.5,0],[0,0,0]],
                   length=[2,2,3],count=[0,1,2],quality=[0,1,2])]
        tab=review.tabulate(data)
        self.assertAlmostEqual(tab['expected'],.25)
        np.testing.assert_allclose(tab['votes'],[1.25,0,.25])
        self.assertEqual(tab['againstReference']['n'],1)
        np.testing.assert_allclose(tab['againstReference']['averages'],[2,3,.5,1])

    def test_photo_order_and_votes(self):
        schedule=layout.schedule({k:('group',n) for n in [2,3,4] for k in range(30*n+1,30*n+31)})
        self.assertEqual(len(schedule),90)
        for k,x in schedule.items():
            n=(k-1)//30
            self.assertFalse(any(a==b for a,b in zip(x['u'],x['v'])))
            self.assertEqual(sorted(x['u']),list(range(n)))
        panels={str(i):dict(order={'u':[1,0],'v':[0,1]}) for i in range(1,31)}
        lines=[f'{n}|1|亮|2|亮色布上留着一道折光' for n in range(1,31)]
        z='\n'.join(lines).encode()
        self.assertEqual(visual.decode(z,'u',1,panels)[1]['picks'],(1,))
        self.assertEqual(visual.decode(z,'v',1,panels)[1]['picks'],(0,))
        for bad in ['2|暗|0','3|亮|2','12|层|1','1|近|1']:
            with self.assertRaises(AssertionError):
                visual.decode(z.replace('1|亮|2'.encode(),bad.encode()),'v',1,panels)

    def test_visual_subsets_and_weighting(self):
        a=np.array([np.zeros((4,5)),np.ones((4,5))*2,np.ones((4,5))*6])
        common=dict(pos=[1],q=1,k='层',picks=(1,))
        other=dict(pos=[0,1],q=1,k='暗',picks=(0,2))
        data=[dict(n=3,p=[(1,),(1,)],decisions=[common,common],chief=None,errors=a),
              dict(n=3,p=[(1,),(0,2)],decisions=[common,other],chief=2,errors=a)]
        t=visual.summarize(data)
        self.assertAlmostEqual(t['startVote'],.125)
        self.assertEqual(t['agreement']['sameSingle'],1)
        self.assertEqual(t['agreement']['overlap'],1)
        self.assertEqual(t['professionalSolo']['n'],1)
        self.assertEqual(t['first']['n'],0)
        np.testing.assert_allclose(t['source']['mean'],4)
        np.testing.assert_allclose(t['average']['mean'],2.25)
        self.assertAlmostEqual(t['average']['text']['means'][-1],1/3)


if __name__=='__main__':
    unittest.main()
