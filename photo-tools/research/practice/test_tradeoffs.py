"""Make sure signal-free and direction conflicts never create bonus votes."""
import unittest
import tradeoffs as t

class Tradeoffs(unittest.TestCase):
    def test_split_and_tied_measurements(self):
        rows=[dict(winner=y,picks={'x':p}) for y,p in [('undecided','equal'),('current','equal'),
             ('new','current'),('new','new'),('current','current')]]
        self.assertEqual(t.count(rows,'x'),dict(n=5,noDecision=1,noSignal=1,match=2,contrary=1,currentWins=1,picksCurrent=2))
        self.assertTrue(t.both({'picks':{'x':'new','y':'current'}},'x','y'))
        self.assertFalse(t.both({'picks':{'x':'new','y':'equal'}},'x','y'))
    def test_pre_local_retained_base(self):
        rec={'final':{'from':'L'},'trial':{'base':'B'},'initial':{'pick':'A','readings':[
           {'label':k,'percentiles':'0/'+str(v)+'/230'} for k,v in [('O',90),('A',98),('B',102)]]}}
        self.assertEqual(t.middle(rec,True),90)
        self.assertEqual(t.middle(rec),102)
        self.assertEqual(t.direction(90,100,101),'bothUp')
        self.assertEqual(t.direction(120,100,101),'bothDown')
        for v in [100,101]:
            self.assertEqual(t.direction(v,100,101),'straddleOrUnchanged')
        self.assertEqual(t.policy(0,1),'new')
        self.assertEqual(t.policy(3,3),'equal')
if __name__=='__main__':
    unittest.main()
