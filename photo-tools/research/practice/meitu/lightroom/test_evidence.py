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

class Colour(unittest.TestCase):
    def test_rollback(self):
        from hsl import effect,degree
        from strength import risk
        areas=[[10,9,2,9,3],[10,0,1,1,1],[10,2,2,2,2]]
        off=[[10,100,4,7,5],[10,100,1,1,1],[14,7,4,5,4]]
        point=[dict(id='L004'),dict(M=dict(base=dict(areas=areas))),dict(Q='M'),
            dict(M=dict(logs=[dict(group='hsl',settings={'HSL-饱和度-红色':-9},offAreas=off)]))]
        item=dict(q=dict(group='scene'),new=point,
                 ref=dict(status='pass',reference=dict(areas=[areas[0],off[1],off[2]])))
        z=effect(item,'new')
        self.assertFalse(z['weak'])
        self.assertEqual(degree(z['values'][2]),2)
        self.assertEqual(z['cost'],[-2,0,2])
        item['ref']['status']='layout'
        self.assertNotIn('cost',effect(item,'new'))
        point[2]['Q']='O'
        self.assertIsNone(effect(item,'new'))
        self.assertEqual(risk(point[1],'O')['upper'],0)
    def test_exposure_risk(self):
        from strength import risk
        def z(k):
            return dict(areas=[[],[],[k,0,12,2]],all=dict(n=1000,atTop=10,shift=2))
        data=dict(source=[[],[],[100,0,12,1]],N=dict(lights=['亮度'],mild=z(107),base=z(110),strong=z(102)))
        r=risk(data,'N')
        self.assertEqual([r['upper'],r['lower'],r['hazard'],r['opening']],[10,2,8,10])
        self.assertEqual(r['near'],.01)

class Distance(unittest.TestCase):
    def test_order_and_thresholds(self):
        from preference import difference,summary
        q=dict(id='z',pair='QB',result='L')
        d=dict(Q=dict(mae=[10,10,10]),B=dict(mae=[12,6,10]))
        self.assertEqual(difference(q,d),(2000,-4000))
        self.assertEqual(difference(dict(q,result='W'),d),(-2000,4000))
        self.assertIsNone(difference(dict(q,result='split'),d))
        self.assertIsNone(difference(q,None))
        a,b=summary([q,dict(q,result='T'),dict(q,id='unknown')],dict(z=d,unknown=None))
        self.assertEqual(a,[3,1,1,1,0,0,1,0,0,1,1,0,0])
        self.assertEqual(b,[1,0,0,0,1,0,'+2.000','-2.000'])
        a,b=summary([dict(q,result='T')],dict(z=d))
        self.assertEqual(b[-2:],['—','—'])

class Confidence(unittest.TestCase):
    def test_mirrors(self):
        from consistency import again,category
        self.assertEqual(again('W','L','高'),('高','other'))
        self.assertEqual(again('L','L','低'),('低','same'))
        self.assertEqual(again('T','L','中'),('T','choose'))
        self.assertEqual(again('W','R','低'),('低','R'))
        self.assertEqual(again('R','R','低'),('R','R'))
        self.assertEqual(category(dict(repeat=True,independent=['M','M'])),'重复')
        self.assertEqual(category(dict(repeat=False,independent=['T','T'])),'无唯一共识')
        self.assertEqual(category(dict(repeat=False,independent=['O','O'])),'同选一张')

class History(unittest.TestCase):
    def test_active_path(self):
        from histories import path
        steps=[('start',0,'Exposure','+3'),('fresh',1,'Reset Settings',''),
           ('base',2,'Exposure','+1.5'),('colour',3,'Vibrance','18'),
           ('saved',4,'Exposure','+0.50'),('future',5,'Saturation','2')]
        kind,(p,d,n)=path(steps,'saved',dict(Exposure='0.5',Vibrance='18'))
        self.assertEqual([kind,p['lcl'],p['clc'],p['back'],p['suffix'],n],['ok',1,0,1,1,3])
        self.assertEqual(d['Exposure']['less'],1)
        self.assertNotIn('Saturation',d)
        self.assertNotIn('again',d['Vibrance'])
        self.assertEqual(path(steps,None,{})[0],'noSelected')
        self.assertEqual(path(steps,'not-present',{})[0],'unmatched')
    def test_neighbouring_drag(self):
        from histories import path
        steps=[('a',1,'Exposure','1.7'),('b',2,'Exposure','0.5'),('c',2,'Saturation','12')]
        kind,(p,d,n)=path(steps,'c',dict(Exposure='0.50',Saturation='0'))
        self.assertEqual((n,p['both'],p['bothUntied']),(3,1,0))
        self.assertEqual(d['Exposure']['again'],1)
        self.assertEqual(d['Exposure']['afterAnother'],0)
        self.assertEqual(d['Saturation']['verified'],0)

if __name__=='__main__':
    unittest.main()
