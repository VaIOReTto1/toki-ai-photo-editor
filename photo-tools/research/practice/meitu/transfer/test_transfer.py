"""Check against the complementary source ledger and the actual shown tiles."""
import unittest
from collections import Counter
from copy import deepcopy
import json
from results import ROOT,records,compute,contest,recover
from writeup import allrows,fixed,own_notes,paragraph
from frame import verify

class Tests(unittest.TestCase):
    def test_split_and_baseline(self):
        rows=verify()
        self.assertEqual(Counter(q['group']for q in rows),{'scene':100,'mobile':100,'portrait':100})
        self.assertEqual(Counter(q['cell']for q in rows),{str(i):12 for i in range(1,26)})
        self.assertEqual(len(set(r['previous']for r in rows)),300)
        self.assertEqual(set(q['wave']for q in rows),{'paired'})
        self.assertEqual([q['id']for q in rows],[f'X{i:03d}'for i in range(1,301)])

    def test_primary(self):
        doc,rows,source=compute()
        self.assertEqual(doc,json.loads((ROOT/'results.json').read_text(encoding='utf8')))
        self.assertEqual(list(doc['primary']),['x-QP'])
        self.assertEqual(list(doc['descriptive']),['x-SP'])
        a=doc['primary']['x-QP']
        self.assertEqual(a['n'],300)
        self.assertEqual(a['p'],max(a['pSign'],a['pCluster']))
        self.assertEqual(a['p'],a['pHolm'])
        self.assertEqual(sum(a['cells']),a['w']-a['l'])
        self.assertEqual(sum(a[k]for k in ('w','l','tie','reject','same','split','display')),300)
        self.assertEqual({r['id'] for r in rows if r['pair']=='QP'},set(source))
        self.assertEqual(len({r['ticket']for r in rows if r['ticket']})*2,len(records('votes/j')))

    def test_altered_verdict_does_not_pass(self):
        observed=records('comparisons/j')
        changed=deepcopy(observed)
        changed[0]['result']='L' if changed[0]['result']!='L' else 'W'
        with self.assertRaises(AssertionError):
            recover(verify(),1,25,'c','j',contest,lambda x:changed if x=='comparisons/j'else records(x))
        # A disconnected ticket alone must also fail even if the rest of the report agrees.
        panels=records('votes/j')
        with self.assertRaises(AssertionError):
            recover(verify(),1,25,'c','j',contest,lambda x:panels[:-1] if x=='votes/j'else records(x))

    def test_locked_samples_and_paste(self):
        rows=allrows()
        notes=own_notes(rows)
        self.assertEqual(len(fixed(rows)),6)
        for (group,w),id_ in fixed(rows).items():
            groupids=[r['id'] for r in rows if r['group']==group and r['results']['x-QP']==w]
            self.assertEqual(id_,min(groupids) if groupids else None)
            if id_:self.assertIn(id_,notes)
        for q in rows:
            for k in 'MN':
                block=paragraph(q,k)
                self.assertGreaterEqual(len(block.splitlines()),20)
                self.assertFalse(any(t in block for t in ['曲线','局部','滤镜','粉色','洋红色','裁剪','AI']))
if __name__=='__main__':unittest.main()
