import unittest
from cards import FIELDS,BASIC,paragraph,position,safe,lines
from diagnose import settings
from compare_reference import boxdiff,gap

class RecordCheck(unittest.TestCase):
    def test_one_mixed_block_per_draft_and_fail_closed(self):
        self.assertEqual((len(BASIC),len(set(FIELDS))),(20,43))
        n=0
        for cell in [1]:
            keys=f'{cell:02d}'
            measurements=lines('measure/'+keys)
            logs=lines('steps/'+keys)
            for j,m in enumerate(measurements):
                for i,k in enumerate('MN'):
                    entries=settings(logs[2*j+i])
                    q=dict(ev=m,params={k:entries})
                    txt=paragraph(q,k)
                    pairs=[s.split(' ') for s in txt.splitlines()]
                    self.assertEqual([p[0] for p in pairs[:20]],BASIC)
                    self.assertTrue(all(int(p[1]) for p in pairs[20:]))
                    self.assertEqual({a:int(b) for a,b in pairs if int(b)},entries)
                    entries['亮度']=entries.get('亮度',0)+1
                    with self.assertRaises(AssertionError):paragraph(q,k)
                    n+=1
        self.assertEqual(n,48)

    def test_escaping_and_positions(self):
        self.assertNotIn('<',safe('[x](<p>)|a'))
        self.assertNotIn('[x]',safe('[x](<p>)|a'))
        with self.assertRaises(AssertionError):safe('a\nb')
        self.assertEqual(position('B','NOM'),'原片')
        self.assertEqual(position('B',['O','N/strong','N/mild']),'另一稿强')
        self.assertEqual(position('R','NM'),'均不留')

    def test_distance_and_direction(self):
        ev=lines('measure/01')[0]
        src=ev['source'][0][0]
        example=dict(Q='M',S='O',ev=ev,ref={'areas':[[src-1,None]],'mae':{'O':[4.2],'M':[0.3]}})
        self.assertAlmostEqual(gap(example,'Q',0),-3.9)
        self.assertAlmostEqual(gap(example,'S',0),0)
        self.assertEqual(boxdiff(example,'S',0,0),0)
        self.assertIsNone(boxdiff(example,'Q',0,1))

class HslTradeoffTest(unittest.TestCase):
    def test_physical_windows_and_colours(self):
        from tradeoffs import disjoint, motion, qtile
        q=dict(width=101,height=71,boxes=[[0,0,50,100],None,[50,0,100,100]])
        self.assertFalse(disjoint(q))
        q['width']=100
        self.assertTrue(disjoint(q))
        self.assertEqual(motion([100,None,0,0,8],[100,None,3,0,12]),5)
        self.assertEqual(qtile(range(1,11),90),'9.00')
        self.assertEqual(qtile([],90),'—')

    def test_operation_table_signs_and_unmodified_seal(self):
        from cards import trail,fmt
        ev=lines('measure/01')[0]
        steps=lines('steps/01')[:2]
        q=dict(ev=ev,log={k:x for k,x in zip('MN',steps)})
        r=trail(q)
        self.assertEqual(len(r),sum(len(z['logs']) for z in steps))
        z=steps[0]['logs'][0]
        self.assertEqual(r[0][3],fmt(z['areas'][0][0]-ev['source'][0][0]))
        self.assertEqual(r[0][5],fmt(z['offAreas'][0][0]-ev['M']['base']['areas'][0][0]))
        self.assertEqual(r[0][7],fmt(z['offAreas'][2][3]-ev['M']['base']['areas'][2][3]))
        self.assertTrue(trail(q,True)[-1][0].startswith('对照另一稿'))
        steps[-1]['logs'][-1]['areas'][0][0]+=1
        with self.assertRaises(AssertionError):trail(q)

    def test_fixed_examples_ignore_input_order_and_keep_empty_cells(self):
        from followup import pick
        from matched import direction
        data=[dict(group='portrait',id='M700',results={'reserve-QB':'L','reserve-QO':'W'}),
              dict(group='portrait',id='M850',results={'reserve-QB':'W','reserve-QO':'L'}),
              dict(group='portrait',id='M821',results={'reserve-QB':'W','reserve-QO':'L'})]
        cells,loss=pick(data)
        self.assertEqual(cells[:2],[['portrait','W','M821'],['portrait','L','M700']])
        self.assertEqual([v for g,s,v in cells[2:]],[None]*4)
        self.assertEqual(loss,['M821','M850'])
        vals=[[1,2,4],[-1,-1,-1],[0,0,0],[1,0,1],[None,None,None]]
        self.assertEqual([direction(z) for z in vals],list(range(5)))
