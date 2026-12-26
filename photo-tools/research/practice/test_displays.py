"""Reconcile reported identical preview pixels with the anonymised layouts and original vote slots."""
import csv
import json
from pathlib import Path
import unittest

HERE=Path(__file__).resolve().parent

class TileChecks(unittest.TestCase):
    def check(self,d,n):
        folder=HERE/d
        render=json.loads((folder/'tiles.json').read_text())
        panels=json.loads((folder/'entries'/'panels.json').read_text())
        first=set()
        native=set()
        equal=[]
        index={}
        for p in panels:
            self.assertNotIn(p['sha'],first)
            first.add(p['sha'])
            for row in p['images']:
                loc=p['round'],p['session'],row['n']
                self.assertNotIn(loc,index)
                digests=row['order']
                self.assertEqual(len(digests),3)
                index[loc]=digests
                native.update(digests)
                pairs=['OAB'[a]+'OAB'[b] for a in range(3)for b in range(a+1,3)if digests[a]==digests[b]]
                if pairs:
                    equal.append(dict(round=p['round'],session=p['session'],n=row['n'],native=pairs,shown=pairs))
        self.assertEqual(len(first),n//2)
        self.assertEqual(render,dict(panels=n//2,triples=3*n,tiles=9*n,distinctNative=len(native),
                           distinctRendered=len(native),ambiguousRendered=0,equal=equal,collisions=[]))
        decisions={r['id']:r for r in map(json.loads,(folder/'cases.jsonl').read_text().splitlines())}
        with (folder/'choices.tsv').open() as handle:
            votes=list(csv.DictReader(handle,delimiter='\t',quoting=csv.QUOTE_NONE))
        self.assertEqual(len(votes),3*n)
        for row in votes:
            loc=tuple(int(row[z]) for z in ['round','session','n'])
            original,a,b=index.pop(loc)
            case=decisions[row['id']]
            self.assertEqual(a==b,case['same'])
            self.assertEqual(a==original,row['left'] in case['equals'])
            other=('V' if d=='relight'else 'U') if row['left']=='B' else 'B'
            self.assertEqual(b==original,other in case['equals'])
        self.assertFalse(index)
    def test_blind(self):
        self.check('blind',300)
    def test_relight(self):
        self.check('relight',180)

if __name__=='__main__':
    unittest.main()
