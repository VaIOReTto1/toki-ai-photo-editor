"""Check descriptive summaries against one recorded draft without creating or changing votes."""
import unittest
from diagnose import (lines,differential,percentile,settings,light_bins,group_effects,
                      sorted_count,count_verdicts,sensitivity)

class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.ev=lines('measure/01')[0]

    def test_areas_keep_fixed_groups_and_signs(self):
        self.assertEqual(differential(self.ev,'O')['guardY'],0)
        d=differential(self.ev,'M')
        for j,role in enumerate(('focus','guide','guard')):
            for k,unit in enumerate(('Y','Spread','RB','Colour','G','Edge','Low','High')):
                self.assertAlmostEqual(d[role+unit],self.ev['M']['base']['areas'][j][k]-self.ev['source'][j][k])
        self.assertEqual(percentile([{'x':None}],'x'),'—')
        self.assertEqual(percentile([{'x':None},{'x':-24},{'x':-12}],'x'),'-18.0')

    def test_table_labels_cover_first_two_recipes(self):
        logs=lines('steps/01')[:2]
        self.assertEqual(settings(logs[0])['高光'],-24)
        row=dict(id='example',ev=self.ev,Q='M',group='portrait',wave='new',
            delta={k:differential(self.ev,k) for k in 'OMN'},
            params={k:settings(r) for k,r in zip('MN',logs)},log={'M':logs[0]},results={})
        self.assertTrue(any('第一稿' in s for s in light_bins([row],False)))
        self.assertTrue(any('高光' in s for s in group_effects([row])))
        self.assertTrue(any('分歧' in s for s in sensitivity([dict(**row,response='repeat')])))

    def test_dissent_is_not_a_loss_and_no_result_is_invented(self):
        self.assertEqual(count_verdicts([], 'test'),[0]*9)
        cells=[dict(results={'test':k}) for k in ['T','split','R','W','W','same','display']]
        self.assertEqual(count_verdicts(cells,'test'),[7,2,0,1,1,1,1,1,2])
        with self.assertRaises(AssertionError):sorted_count(['D'],'ABCT')

    def test_posthoc_uses_signed_pair_gaps_and_separates_unchanged_legacy(self):
        from contrast import describe,gap
        row=dict(pixels='O',Q='N',ev={'P':{'pixels':'other'}},
                 delta={'P':{'focusSpread':-3},'N':{'focusSpread':-13}})
        self.assertEqual(gap(row),-10)
        self.assertEqual(describe(row),'旧稿宽至少 10')
        row['delta']['N']['focusSpread']=7
        self.assertEqual(describe(row),'新稿宽至少 10')
        row['delta']['N']['focusSpread']=6.9
        self.assertEqual(describe(row),'差不到 10')
        row['delta']['N']['focusSpread']=None
        self.assertEqual(describe(row),'目标无可分明暗')
        row['ev']['P']['pixels']='O'
        self.assertEqual(describe(row),'旧稿保留原片')
