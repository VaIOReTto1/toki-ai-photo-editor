"""Guard against sign errors, silent reuse, dropped ties, and local mismatch."""
import copy,unittest
from collections import Counter
from frame import verify,check_records,load,BASE,ROOT
from results import evaluate,split,designated,PAIRS
from post import overlap,zone,compare,regions,group,settings_count

def trial(q,pair,status):
    codes={'same':[],'display':[],'split':['L','W']}
    return dict(id=q['id'],pair=pair,test='fresh-'+pair,cell=int(q['cell']),
       same=status=='same',display=status=='display',votes=codes.get(status,[status,status]),result=status)

class Paired(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs=verify()
    def test_primary(self):
        rows=[trial(q,p,'same'if p=='QB' else'W')for q in self.inputs for p in PAIRS]
        r=evaluate(self.inputs,rows)
        self.assertEqual(set(r['primary']),{'QB'})
        p=r['primary']['QB']
        self.assertEqual((p['net'],p['decision'],p['same'],p['wilson']),(0,'inconclusive',300,None))
        with self.assertRaises(AssertionError):evaluate(self.inputs,rows[:-1])
        rows[0]['votes']=['L','W']
        with self.assertRaises(AssertionError):evaluate(self.inputs,rows)
    def test_cluster(self):
        for status in 'WL':
            rows=[trial(q,p,status if q['cell']=='1'else 'split')for q in self.inputs for p in PAIRS]
            z=evaluate(self.inputs,rows)['primary']['QB']
            self.assertLess(z['pSign'],.05)
            self.assertEqual((z['split'],z['pCluster'],z['decision']),(288,1.,'inconclusive'))
            self.assertAlmostEqual(abs(z['rate']),.04)
    def test_revisit(self):
        rows=[trial(q,p,'split' if p=='QB' else 'L')for q in self.inputs for p in PAIRS]
        q=designated(rows,{z['id']:z for z in self.inputs})
        self.assertEqual(q['losses'],q['unique'])
        self.assertEqual(len(q['losses']),300)
        self.assertEqual(Counter(z[1]for z in q['main']),{'W':3,'L':3,'WL':3})
        self.assertEqual(split(dict(result='split',votes=['T','W'])),'WT')
    def test_local(self):
        self.assertAlmostEqual(overlap([10,20,30,40],[28,20,48,40]),.1)
        self.assertAlmostEqual(overlap([10,20,30,40],[12,22,17,30]),1.)
        r=dict(boxes=[[0,0,10,10],[40,0,50,10],[85,0,95,10]])
        x=[[30],[38],[144]]
        z={'O':x,'Q':[[38],[30],[144]],'B':[[31],[40],[144]]}
        m=[r,dict(source=x),{},{}]
        c=dict(q=dict(id='T0',group='portrait'),new=m,old=m,ref=dict(status='pass',regions={'new':z,'old':z},
                reference=dict(areas=[[38],[30],[20]]),control=dict(areas=[[22],[46],[210]])))
        sample=zone(c)
        self.assertEqual(sample['region'],[0,1])
        self.assertTrue(sample['near'])
        self.assertEqual(sample['arm'],'new')
        self.assertEqual(sample['both'],{'O':False,'Q':True,'B':False})
        d=copy.deepcopy(c)
        d['ref']['status']='orientation'
        self.assertIsNone(zone(d))
        self.assertEqual(regions([c])['additional']['portrait'],'T0')
    def test_reject_overlap(self):
        r=dict(boxes=[[4,20,20,30],[10,22,19,29],[5,19,18,34]])
        f=[r,dict(source=[[30],[33],[39]]),{},{}]
        y=dict(areas=[[90],[17],[4]])
        self.assertIsNone(zone(dict(new=f,old=f,ref=dict(status='pass',reference=y,control=y))))

if __name__=='__main__':
    unittest.main()
