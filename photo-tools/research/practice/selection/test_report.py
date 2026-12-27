"""Tables are secondary. Verify denominator labels with tiny synthetic records."""
import unittest
import describe as d
import report

class Displays(unittest.TestCase):
    def test_triple_and_pair_comparisons_can_disagree_even_if_both_prefer_the_third(self):
        first=dict(stage='base',ticket='u',id=1,mode='D',initial='A',selected='O',outcome='W')
        rows=[first,dict(first,id=2,outcome='L'),dict(first,id=3),dict(first,id=4),
              dict(first,stage='final'),dict(first,ticket=None)]
        v=lambda at:dict(at=at,order='OAB')
        rank={1:[v('Z>Y>X')]*2,2:[v('Z>X>Y')]*2,3:[v('X=Y>Z')]*2,4:[v('Z>Y>X'),v('Z>X>Y')]}
        detail=report.independent_switches(dict(rows=rows,rank=rank))
        c=detail['D','toOriginal']
        self.assertEqual([c[x] for x in ('n','W','L','T','split','other','bothWin','bothLoss','reverse')],
                         [4,1,1,1,1,3,0,0,2])
        self.assertEqual(detail['H','toOriginal']['n'],0)

    def test_support_tracks_what_happened_before_fallback(self):
        ranks={}
        db={'choose':{},'choices':{}}
        for n,(x,y)in enumerate(['XX','XX','YY','YX','TZ']):
            db['choose'][n]=[dict(order='OAB',at=k)for k in (x,y)]
            db['choices'][n]=dict(P='O',D='A'if n==2 else 'O',duplicate=n==0)
            ranks[n]=[dict(O=0,A=1,B=1),dict(A=int(n!=1),O=0,B=1)]
        result=d.selector_support(db,ranks)
        self.assertEqual(result['unanimous'],dict(n=2,bothTop=0,bothInclude=1,bothOther=1))
        for k in ['duplicate','different','sameInitial','changedAgree','hasTie']:
            self.assertEqual(result[k]['n'],1)
        self.assertEqual(result['changedAgree']['bothOther'],1)
        self.assertEqual(result['sameInitial']['bothInclude'],1)
        self.assertEqual(result['sameInitial']['bothTop'],0)

    def test_relative_to_original(self):
        cases=[(dict(A=0,O=1,B=2),dict(A=0,O=1,B=2)),
               (dict(O=0,A=1,B=1),dict(O=0,B=1,A=2)),
               (dict(A=0,O=0,B=0),dict(O=0,A=1,B=0))]
        db={'choices':{i:dict(P='O',H='A',D='B')for i in range(3)},
            'data':{i:dict(group='scene')for i in range(3)}}
        tables=d.against_original(db,dict(enumerate(cases)))
        self.assertEqual(tables['scene'],tables['all'])
        q=tables['all']
        self.assertEqual(q['opportunity'],1)
        self.assertEqual(q['bothBelow'],1)
        self.assertEqual(q['P']['kept'],3)
        self.assertEqual(q['P']['miss'],1)
        self.assertEqual(q['H']['split'],1)
        self.assertEqual(q['H']['miss'],0)
        self.assertEqual(q['D']['T'],1)
        self.assertEqual(q['D']['twoPoor'],1)
        self.assertEqual(q['D']['avoidable'],1)
        self.assertEqual(q['D']['L'],2)

    def test_position_switch_maps_the_same_version(self):
        x=dict(order='OAB',at='X')
        y=dict(order='ABO',at='X')
        both=dict(order='ABO',at='Z')
        m=d.position_switch([(x,y)])
        self.assertEqual(m['02']['firstOnly'],1)
        self.assertEqual(m['01']['firstOnly'],1)
        self.assertEqual(m['12']['neither'],1)
        self.assertEqual(m,d.position_switch([(y,x)]))
        self.assertEqual(d.position_switch([(x,both)])['02']['both'],1)
        u=d.position_switch([(x,dict(order='ABO',at='T'))])
        self.assertTrue(all(q['tie']==1 and q['n']==1 for q in u.values()))

    def test_layouts(self):
        x=dict(order='OAB',page=1,line=2)
        y=dict(order='BAO',page=3,line=2)
        z=dict(order='ABO',page=1,line=3)
        self.assertEqual(d.layout_check([(x,y),(x,z),(x,x)]),dict(n=3,sameLine=2,sameSlot=1,sameCenter=2))

    def test_secondary_labels(self):
        # Two distinct orders, same preference for B, both rank the omitted A first.
        votes=[{'order':'OAB','at':'Y>Z>X'}, {'order':'BAO','at':'Y>X>Z'}]
        stacks={'SYN':[d.ranking(v)for v in votes]}
        data=[dict(id='SYN',ticket='test',outcome='W',initial='O',selected='B')]
        out=d.outcome_given_rank(data,stacks)
        self.assertEqual(out['outside']['bothPreferThird'],1)
        self.assertEqual(out['consistency']['confirm'],1)
        self.assertEqual(out['pairByRank']['W']['net'],1)
        self.assertNotIn('reverse',out['consistency'])
        v=d.rank_report({'choices':{'SYN':dict(P='O',H='A',D='B')}},stacks)
        self.assertEqual(v['methods']['H']['mean'],1)
        self.assertEqual(v['methods']['D']['mean'],.5)
        self.assertEqual(v['methods']['P']['mean'],0)

    def test_unchanged_comparison_can_flip(self):
        t='TEST'
        db=dict(finals={(t,'A'):['1'],(t,'B'):['2']},
                local={(t,'A'):{},(t,'B'):dict(attempt=True,pick='B')},
                authors={t:{'options':{'A':{'pixels':'1'},'B':{'pixels':'2'}}}})
        x=dict(id=t,ticket='sample',initial='A',selected='B',outcome='W')
        y=dict(x,outcome='L')
        out=d.cross_stage(db,[x],[y])
        self.assertEqual(out['byPair']['samePair']['opposite'],1)
        self.assertEqual(out['local']['none/reverted']['loss'],1)
        self.assertEqual(out['verdicts']['samePair']['W/L'],1)

    def test_summary_order_and_denominator(self):
        case={'n':600,'same':583,'display':1,'shown':16,'w':9,'l':4,'tie':0,
              'reject':1,'split':2,'net':5,'rate':5/600,'decision':'inconclusive',
              'decisive':13,'wilson':(.3,.9),'pSign':.04,'pCluster':.08,'pHolm':.32}
        db={'primary':{k+'-'+s:case for k in 'HD' for s in ('base','final')}}
        summary,cis=report.main_table(db)
        self.assertEqual(summary.count('0.83%'),4)
        self.assertEqual(cis.count('69.23%'),4)
        self.assertEqual(cis.count('0.3200'),4)
        self.assertEqual(summary.count('证据不足'),4)
        with self.assertRaises(AssertionError):report.table(['a','b'],[['a']])

if __name__=='__main__':unittest.main()
