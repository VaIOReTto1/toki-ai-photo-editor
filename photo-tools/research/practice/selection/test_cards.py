"""Synthetic text only. Check that positions, selections and evidence stay separate."""
import unittest
import cards


class CardTest(unittest.TestCase):
    def test_mixed_borders_are_not_universally_brighter(self):
        tags,text=cards.border(dict(affected=5,after=30000,before=85000,fixedCoreDarkerNeighbor=1))
        self.assertEqual(tags,['白片边界收拢','白片内点不变外点变暗'])
        self.assertIn('从 1.700 到 0.600',text)
        self.assertEqual(cards.border({'affected':0}),([],None))
        self.assertEqual(cards.border(None),([],None))

    def test_slot_mapping(self):
        for choice,real in [('X','B'),('Y','O'),('Z','A'),('T','无唯一首选')]:
            text=cards.order(dict(order='BOA',conf='低',reason='样例',at=choice),'triple')
            self.assertIn('（'+real+'，',text)
        pair=cards.order(dict(order='OB',conf='中',reason='样例',at='B'),'pair')
        self.assertIn('B→B',pair)
        self.assertIn('A→O',pair)
        result=cards.order(dict(order='AOB',conf='高',reason='样例',at='Z>Y=X'),'rank')
        self.assertIn('B>O=A',result)

    def test_order_does_not_relabel_a_draw(self):
        for r,m in [('same','同幅'),('split','未一致'),('T','同票平手'),('R','同票退回')]:
            self.assertEqual(cards.outcome({'outcome':r}),m)
        self.assertNotEqual(cards.outcome({'outcome':'same'}),cards.outcome({'outcome':'display'}))

    def test_group_links_and_untrusted_text(self):
        data=[dict(id=f'G{i:03}',title='原图 <script> 消失',key=f'G{i:03} · sample',
             sections=[('位置',[('原话','<details> 阴影')])],topic='样例',outcome='同一底稿',
             summary='首选 O，回看后 O，复选后 O。底稿验收中自己回看同幅，双人复选同幅。',lesson='两稿同幅。')
             for i in range(1,601)]
        rendered=list(cards.markdown(data))
        self.assertEqual(len(rendered),26)
        for i,(path,content)in enumerate(rendered[:-1]):
            self.assertNotIn('<script>',content)
            self.assertEqual(content.count('<details>'),24)
            self.assertEqual(path.stem,f'{i+1:02}')
        toc=rendered[-1][1]
        self.assertIn('(reviews/25.md#g600)',toc)
        self.assertIn('(reviews/01.md#g001)',toc)
        self.assertEqual(toc.count('](reviews/'),600)


if __name__=='__main__':unittest.main()
