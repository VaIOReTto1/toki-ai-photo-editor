import itertools
import unittest
from unittest.mock import patch
import verify
import describe as desc

class Audit(unittest.TestCase):
    def test_title_must_match_actual_visible_row(self):
        x='a'*64
        tile=dict(title='01 O',pixels=x,tile=x)
        pages=[dict(team='test',step='p1',ids=['G001'],width=1035,height=355,proof=[[tile]],sha=x)]
        with patch.object(verify,'lines',return_value=pages):
            verify.Boards('test')
            tile['title']='02 O'
            with self.assertRaises(AssertionError):verify.Boards('test')

    def test_ordering_and_ties(self):
        for order in verify.ORDERS:
            for labels in itertools.permutations('XYZ'):
                for a,b in itertools.product('=>',repeat=2):
                    v={'order':order,'at':labels[0]+a+labels[1]+b+labels[2]}
                    ranks=desc.ranking(v)
                    k=[order['XYZ'.index(c)]for c in labels]
                    self.assertEqual(sum(desc.score(ranks,j)for j in 'OAB'),1.5)
                    self.assertEqual(desc.best(ranks),'T'if a=='='else k[0])
                    self.assertEqual(desc.compare(ranks[k[0]],ranks[k[2]]),'T'if a==b=='='else 'W')
                    self.assertEqual(ranks[k[1]],int(a=='>'))

    def test_policy(self):
        ids=['G001','G002','G003','G004']
        def example(k,v):
            return {'at':v,'order':k}
        a={i:dict(initial={'at':'B'},self=example('ABO','X'),tiles=dict(A='1',B='2',O='3'))for i in ids}
        a['G004']['tiles']['O']='2'
        c={i:[example('AOB','Y'),example('OBA','X')]for i in ids}
        c['G002'][0]['at']='T'
        c['G003'][0]['at']='X'
        result=[dict(id=i,P='B',H='A'if j<3 else'B',D='B'if j else'O',duplicate=j==3)for j,i in enumerate(ids)]
        with patch.object(verify,'lines',return_value=result):
            self.assertEqual(list(verify.choose(a,c).values()),result)

    def test_reversed_votes(self):
        t='u0001'
        jobs={t:dict(initial='O',images={'O':('0','v0'),'B':('b','vb')})}
        requests={}
        sample={}
        for j,order in enumerate(('BO','OB'),1):
            team=f'u{j:02}'
            item=dict(team=team,page=1,line=1,round=j,id='G001',order=order,ticket=t)
            requests[t,j]=item
            cards=[dict(title='01 '+s,pixels=jobs[t]['images'][k][0],tile=jobs[t]['images'][k][1])for s,k in zip('AB',order)]
            sample[team,'v','G001']=(1,1,cards)
        for left,right in itertools.product('ABTR',repeat=2):
            def stub(name):
                if name=='votes/u':
                    return [dict(**requests[t,i],at=x,reason='仅为测试顺序反转与共识判定生成的记录',conf='低')
                            for i,x in enumerate((left,right),1)]
                if name=='votes/f':return []
                raise ValueError(name)
            class Boards:
                def __init__(self,key):self.rows=sample.copy()if key=='u'else{}
                pop=verify.Boards.pop
                finish=verify.Boards.finish
            with patch.object(verify,'lines',side_effect=stub),patch.object(verify,'Boards',Boards):
                ans=verify.decisions(jobs,requests)
            self.assertEqual(ans[t,1]['mapped'],dict(A='W',B='L').get(left,left))
            self.assertEqual(ans[t,2]['mapped'],dict(B='W',A='L').get(right,right))

    def test_duplicate_comparisons(self):
        a={'G001':{'options':{'O':{'pixels':'x'},'A':{'pixels':'y'},'B':{'pixels':'z'}},
                   'tiles':dict(O=1,A=2,B=3)}}
        s={'G001':dict(P='B',H='A',D='O')}
        finals={('G001','B'):('z',3),('G001','A'):('q',2),('G001','O'):('r',2)}
        def expect(stage,mode,n):
            return dict(id='G001',cell=1,initial='B',selected=s['G001'][mode],stage=stage,mode=mode,
                        same=False,display=False,ticket=n)
        with patch.object(verify,'lines',return_value=[expect(k,m,n)for k,m,n in [
                    ('base','H','u0001'),('base','D','u0002'),('final','H','f0001'),('final','D','f0001')]]):
            result,tickets=verify.make_trials(a,s,finals)
            self.assertEqual(len(result),4)
            self.assertEqual(len(tickets),3)
        self.assertEqual(desc.switch(result[0]),'changedEdit')
        self.assertEqual(desc.switch(result[1]),'toOriginal')

    def test_different_visual_positions(self):
        def plans(t,n,rows):
            return {'team':t,'kind':'base','round':n,'rows':[{'id':'G001','order':'AB'if n==1 else'BA','ticket':r}for r in rows]}
        tickets={'u0001':dict(id='G001',kind='base',initial='A',images={'A':1,'B':2})}
        with patch.object(verify,'lines',return_value=[plans('u01',1,tickets),plans('u02',2,tickets)]):
            with self.assertRaises(AssertionError):verify.assignment(tickets)

if __name__=='__main__':unittest.main()
