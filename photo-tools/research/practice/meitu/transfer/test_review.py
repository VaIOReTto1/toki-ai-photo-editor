"""Negative controls for the post-outcome notes and the two numerical diagnoses."""
import unittest
from copy import deepcopy
from case_review import (allrows, checked, checked_file, caveats, keyed, publish,
                         verify_notes, verify_probe, overlap, LIMITS, LEVELS, ROOT)
import small_step as small
from tradeoffs import disjoint

class VisualCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=allrows()
        cls.notes=checked_file('review')
        cls.probes=checked_file('probe')
        cls.samples=checked_file('small-step')

    def test_complete_and_no_changes_to_original_picks(self):
        picks=[(r['Q'],r['S'],dict(r['results'])) for r in self.rows]
        data=checked(self.rows)
        self.assertEqual(len(data),300)
        self.assertEqual(len(caveats(data)),31)
        self.assertEqual(len(set(caveats(data).values())),31)
        self.assertEqual(len({item['note'] for item in data.values()}),300)
        self.assertEqual(sum(item['overlap'] is False for item in data.values()),149)
        self.assertEqual(sum(item['overlap'] is None for item in data.values()),14)
        for q in self.rows:
            self.assertEqual(overlap(q),not disjoint(q['a']))
            item=data[q['id']]
            self.assertEqual(len(item['readings']),0 if q['Q']=='O' else 3)
        self.assertEqual(len(LIMITS),8)
        publish(self.rows,data)
        self.assertEqual([(r['Q'],r['S'],r['results'])for r in self.rows],picks)

    def test_false_or_inactive_regulator_and_wrong_frame(self):
        for index,patch in [(0,dict(field='曝光',value=12)),(0,dict(step='退')),
                            (1,dict(field='颗粒')),(1,dict(value=0)),(1,dict(value=True)),
                            (1,dict(value=5)),(1,dict(step='原')),(1,dict(id='X004')),
                            (1,dict(note=self.notes[2]['note'])),(1,dict(note='问'*40+'<img>。')),
                            (1,dict(note='问'*40+'\n曝光 +12。'))]:
            notes=deepcopy(self.notes)
            notes[index].update(patch)
            with self.subTest(index=index,changed=list(patch)),self.assertRaises(AssertionError):
                verify_notes(self.rows,notes)
        with self.assertRaises(AssertionError):
            verify_notes(self.rows,self.notes[:-1])

    def test_probe_join_and_consistency(self):
        probes=self.probes
        for rows in (probes[:-1],[probes[1],probes[0],*probes[2:]]):
            with self.assertRaises(AssertionError):checked(self.rows,self.notes,rows)
        for item,val in [('value',0),('key','O'),('field','曲线')]:
            with self.assertRaises(AssertionError):
                verify_probe(self.rows[1],self.notes[1],{**probes[0],item:val})
        for k,val in [('whole',[0,0,0,0]),('shifts',[[999999,0]]*3),('areas',[[999]*8]*3)]:
            r=deepcopy(probes[0])
            r['base'][k]=val
            with self.assertRaises(AssertionError):verify_probe(self.rows[1],self.notes[1],r)
        q=keyed(probes)['X050']
        self.assertEqual(q['base']['whole'],[1,1,1,0])
        self.assertEqual(q['base']['shifts'],[[0,0]]*3)
        self.assertTrue(all(q[p]['whole'][2]<3 for p in LEVELS))

    def test_all_small_steps_with_same_denominator(self):
        d=small.load(self.rows)
        self.assertEqual(len(d),161)
        pairs=small.pairs(d)
        self.assertEqual(len(pairs),116)
        self.assertEqual(sum(1 for r in pairs.values() if small.contrary(r,'base')),78)
        self.assertEqual(sum(all(small.contrary(r,p) for p in LEVELS) for r in pairs.values()),67)
        self.assertLess(d['X148']['亮度']['base'][1],0)
        self.assertGreater(d['X148']['暗部']['base'][1],0)
        self.assertLess(d['X176']['暗部']['base'][1],0)
        self.assertEqual((ROOT/'small-step.md').read_text(encoding='utf8'),small.report(self.rows,d))
        self.assertEqual(len(small.data_for_reader(self.rows)),161)

    def test_must_keep_every_active_light_and_one_size(self):
        for change in [dict(step=8),dict(step=-3),dict(fields=['暗部']),dict(base=[]),dict(key='O')]:
            with self.assertRaises(AssertionError):
                small.load(self.rows,[{**self.samples[0],**change},*self.samples[1:]])
        with self.assertRaises(AssertionError):small.load(self.rows,self.samples[1:])

if __name__=='__main__':unittest.main()
