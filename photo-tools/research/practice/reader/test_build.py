"""Confirm that the pocket index keeps identities and displayed measurements separate."""
from collections import Counter
import json
import re
import unittest

import build

def payload(page):
    value,=re.findall('<script id="records" type="application/json">(.*?)</script>',page,re.S)
    return json.loads(value)

class Reader(unittest.TestCase):
    def test_inline_text_round_trip(self):
        sample=[{'title':'</script>您好 & <位置> %%JS%%'}]
        doc=build.render(sample)
        self.assertEqual(doc.count('</script>'),2)
        self.assertEqual(payload(doc),sample)

    def test_receipts(self):
        page=(build.HERE/'选稿复盘.html').read_text(encoding='utf8')
        records=payload(page)
        self.assertEqual(len(records),len(set(d['id']for d in records)))
        total=Counter(q['kind']for q in records)
        self.assertEqual(total['base'],179)
        self.assertEqual(total['own'],130)
        self.assertTrue(all(any(a=='对照专家 C 后的补记'for a,b in r['sections'])==(r['kind']=='base')
                            for r in records if r['kind'] in ('base','own')))
        self.assertEqual(total['new'],300)
        self.assertEqual(total['global'],600)
        group=[r for r in records if r['kind']=='global']
        self.assertEqual([r['id']for r in group],[f'G{i:03d}'for i in range(1,601)])
        for r in group:
            self.assertEqual(len(r['sections']),7)
            self.assertEqual(len(dict(r['sections'])['另看三幅如何排序']),2)
            self.assertIn('底稿验收',r['summary'])
            self.assertTrue(r['title']and r['lesson'])
        for phase,label,n in [('T','new',300),('R','follow',180)]:
            if phase=='R' and not (build.NEXT/'report.json').exists():
                continue
            scores=build.HERE.parent/f'tradeoffs-{phase}.json'
            data=json.loads(scores.read_text(encoding='utf8'))['groups']['all']
            rows=[d for d in records if d['kind']==label]
            self.assertEqual(len(rows),n)
            if phase=='R':
                questions=build.tab(build.NEXT/'scene-checks.tsv')
                self.assertEqual(len(questions),n)
                for r,q in zip(rows,questions,strict=True):
                    self.assertEqual(r['id'],q['id'])
                    self.assertIn(q['visible'],r['title'])
                    self.assertIn('揭晓后复看　'+q['question'],r['title'])
                    self.assertIn('构思',dict(dict(r['sections'])['精简流程']))
                self.assertIn('开关',rows[28]['visible'])
                self.assertIn('动物',rows[28]['topic'])
                checks=Counter(t for r in rows for t in r['tags'])
                self.assertEqual(checks['至少一份底稿被反选'],52)
                self.assertEqual(checks['精简底稿被反选'],30)
                self.assertEqual(checks['现行底稿被反选'],26)
                self.assertEqual(checks['三处补测'],12)
                for r in rows:
                    self.assertEqual(len(dict(r['sections'])['另看两套底稿']),7)
                self.assertIn('93.1',str(dict(rows[30]['sections'])['三处亮度补测']))
            tags=Counter(t for d in rows for t in d['tags'])
            for tag,check,field in [('改动较大稿胜','smallerMove','contrary'),
                    ('改动较小稿胜','smallerMove','match'),('较暗底稿胜','lowerBase','match'),
                    ('较亮底稿胜','lowerBase','contrary'),('参考 RGB 更近仍落选','closerToRef','contrary')]:
                self.assertEqual(tags[tag],data[check][field])
            for r in rows:
                sections=dict(r['sections'])
                self.assertEqual(len(sections['盲评与把握']),3)
                for role in ('现行流程','修订流程' if phase=='T'else '精简流程'):
                    steps=sections[role]
                    retained=dict(steps)['锁定']
                    untouched=retained.startswith('原片。')
                    self.assertEqual(untouched,'没有实际改动' in dict(steps)['全局'])
                    self.assertEqual(sum(k.endswith(' ✓')for k,_ in steps),int(not untouched))

if __name__=='__main__':
    unittest.main()
