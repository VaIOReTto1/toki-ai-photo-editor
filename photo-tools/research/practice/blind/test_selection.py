import unittest
from selection import layout,describe,summary,parse,options,vote

def synthetic():
    rows={}
    for j in range(300):
        i=f'T{j+1:03}'
        u={'cell':1+j//30,'source':'orig','options':[
            {'label':'O','pixels':'orig'},
            {'label':'A','variants':['00'],'pixels':'first'},
            {'label':'B','variants':['11'],'pixels':'other'},
            {'label':'C','variants':['01'],'pixels':'cross'}],
            'initial':{'pixels':'first'},'trial':{'base':'B','attempt':{'pixels':'local'}},
            'final':{'pixels':'local'}}
        rows[i,'U']=u
        rows[i,'B']={'source':'orig','final':{'pixels':'baseline'}}
    return rows

def ranks(rows,alternate=False):
    sheets=layout(rows)
    rec=[]
    for q in sheets:
        first='cross' if not alternate or q['phase']==1 else 'other'
        def symbol(z):
            return 'OABCDEF'[q['order'].index(z)]
        ranking='>'.join(symbol(v) for v in [first,'baseline','local','first','other'if first=='cross' else 'cross','orig'])
        rec.append(dict(q,ranking=ranking,reason='比对同一像素身份，其他选项在这轮没有排到第一位。'))
    return describe(rows,sheets,rec)

class SelectionTests(unittest.TestCase):
    def test_balance_and_order(self):
        data=synthetic()
        data['T001','B']['final']['pixels']='orig'
        data['T001','U']['trial']['attempt']['pixels']='other'
        data['T001','U']['final']['pixels']='other'
        sheets=layout(data)
        self.assertEqual(len(sheets),600)
        for r in sheets[:300]:
            a,b=[s for s in sheets if s['id']==r['id']]
            self.assertEqual(a['order'][0],'orig')
            self.assertEqual(a['order'][1:],b['order'][1:][::-1])
            self.assertEqual(len(a['order']),4 if r['id']=='T001'else 6)
        for group in range(1,7):
            ids=[q['id']for q in sheets[:300]if q['group']==group]
            self.assertEqual([sum(data[i,'U']['cell']==j for i in ids)for j in range(1,11)],[5]*10)

    def test_do_not_count_different_alternatives(self):
        data=synthetic()
        l=ranks(data)
        self.assertTrue(all(s['recovered']==['C'] and s['betterCross']==['C']for s in l))
        alt=ranks(data,True)
        self.assertTrue(all(s['recovered']==[] and s['betterCross']==[]for s in alt))
        s=summary(alt,{r['id']:'B'for r in alt})
        self.assertEqual(s['B']['recovered'],0)
        self.assertEqual(s['U']['n'],0)
        self.assertEqual(s['all']['retainedLocal'],{'split':300})

    def test_ties_and_missing_letters(self):
        v=parse('abc','A=O>B')
        self.assertEqual(vote([v,v],'a','b'),'tie')
        self.assertEqual(vote([v,v],'a','a'),'same')
        self.assertEqual(vote([v,v],'a','c'),'first')
        for bad in ['A=O','A=O>B>A','O>>A=B','O=>A=B','A>O>B>C']:
            with self.assertRaises(AssertionError):
                parse('abc',bad)

if __name__=='__main__':
    unittest.main()
