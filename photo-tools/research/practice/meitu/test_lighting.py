"""The within-photo contrast is directional, independent of placement and of any votes."""
import unittest
from lighting import paired,summarize

def arm(boost,ys,dy):
    def areas(n):
        return [[n+dy],[60],[n]]
    def column(n):
        return dict(areas=areas(n),all=dict(newFull=0,n=1))
    return dict(mild=column(ys[0]),base=column(ys[1]),strong=column(ys[2]),lights=['x']*boost)

class Lighting(unittest.TestCase):
    def setUp(self):
        self.u=arm(1,[70,75,80],10)
        self.v=arm(2,[87,100,77],30)
    def row(self,m,n):
        return dict(ev=dict(source=[[12],[34],[56]],M=m,N=n),
                    a=dict(width=200,height=100,boxes=[[0,0,40,40],[30,40,50,90],[50,50,90,90]]))
    def test_unordered_and_nonmonotonic(self):
        expected=dict(focus=13,guard=13,move=25,full=0)
        self.assertEqual(paired(self.row(self.u,self.v)),expected)
        self.assertEqual(paired(self.row(self.v,self.u)),expected)
        self.assertIsNone(paired(self.row(self.u,self.u)))
        self.assertIsNone(paired(self.row(self.v,self.v)))
        self.assertIsNone(paired(self.row(dict(self.u,lights=[]),self.v)))
    def test_equal_differences_overlap_and_negative(self):
        n=arm(2,[60,62,63],2)
        r=self.row(self.u,n)
        same=self.row(self.u,dict(self.u,lights=['a','b']))
        overlap=self.row(self.u,self.v)
        overlap['a']['boxes'][0]=[40,40,80,80]
        all3=[r,same,overlap]
        self.assertEqual(summarize('all',all3)[:5],['all',3,1,1,1])
        self.assertEqual(summarize('cut',all3,True)[:5],['cut',2,0,1,1])
        self.assertEqual(summarize('cut',[r],True)[5:],['-7.00','-7.00','-13.00'])

if __name__=='__main__':unittest.main()
