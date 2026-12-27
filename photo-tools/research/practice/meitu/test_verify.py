from unittest import TestCase
from verify import catalog
from scores import scores,stat

class TestCounts(TestCase):
    def setUp(self):
        self.data=catalog()
        self.observations=[]
        for q in self.data[:600]:
            keys=['main-QM','main-QS']+(['new-QO'] if q['wave']=='new' else ['paired-SP','paired-QP'])
            for k in keys:
                r=dict(test=k,id=q['id'],cell=int(q['cell']),same=False,display=False,
                       votes=['W','W'],result='W')
                self.observations.append(r)

    def test_prespecified_denominators(self):
        calc=scores(self.data,self.observations)
        self.assertEqual(len(calc['primary']),4)
        self.assertEqual(len(calc['descriptive']),1)
        self.assertNotIn('pHolm',calc['descriptive']['main-QS'])
        for k,t in calc['primary'].items():
            self.assertEqual(t['w'],600 if k=='main-QM' else 300)
            self.assertEqual(t['decision'],'better')
            self.assertAlmostEqual(t['pHolm'],8/(1<<25))

    def test_one_ticket_cannot_fill_a_missing_case(self):
        self.observations[0]=self.observations[3]
        with self.assertRaises(AssertionError):scores(self.data,self.observations)

    def test_dissent_and_ties(self):
        for n,settings in enumerate([('W','L'),('T','W'),('R','R'),('T','T')]):
            actual=stat.result(dict(same=False,display=False,votes=settings))
            self.assertEqual(actual,['split','split','R','T'][n])
        for i,q in enumerate(self.observations):
            q.update(votes=[],same=i%2==0,display=i%2==1,result='same' if i%2==0 else 'display')
        calc=scores(self.data,self.observations)
        for k,t in calc['primary'].items():
            self.assertEqual(t['shown'],0)
            self.assertEqual(t['net'],0)
            self.assertIsNone(t['wilson'])
            self.assertEqual(t['decision'],'inconclusive')

class ConfirmationTest(TestCase):
    def setUp(self):
        from verify import catalog
        self.cases=catalog()
        self.trials=[dict(id=q['id'],cell=int(q['cell']),pair=t,test='reserve-'+t,
            same=False,display=False,votes=['W','W'],result='W')
            for q in self.cases if q['wave']=='reserve' for t in ('QB','QO','QM','QS','SU','BO')]

    def test_three_tests_in_one_family(self):
        from scores import confirmation
        r=confirmation(self.cases,self.trials)
        self.assertEqual(list(r['primary']),['reserve-QB','reserve-QO','reserve-QM'])
        self.assertEqual(list(r['descriptive']),['reserve-QS','reserve-SU','reserve-BO'])
        for q in r['primary'].values():
            self.assertEqual(q['net'],300)
            self.assertAlmostEqual(q['pHolm'],6/(1<<25))
        self.assertTrue(all('pHolm' not in v for v in r['descriptive'].values()))

    def test_omitted_and_mislabeled(self):
        from scores import confirmation
        with self.assertRaises(AssertionError):confirmation(self.cases,self.trials[:-1])
        self.trials[0]['pair']='BQ'
        with self.assertRaises(AssertionError):confirmation(self.cases,self.trials)
