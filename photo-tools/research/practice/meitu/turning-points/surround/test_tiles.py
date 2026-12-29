"""Local checks on synthetic arrays. Does not require video files."""
import unittest
import numpy as np
import near
import trail


class Tiles(unittest.TestCase):
    def test_centre_ring(self):
        # Eight by eight tiles of two pixels. The middle is not in either ring.
        im=np.zeros((18,18,3))
        im[1:11,1:11]=63
        im[3:9,3:9]=90
        im[5:7,5:7]=134
        desc,values=near.field(im,[0,0,18,18],2,True)
        np.testing.assert_allclose(desc[0],[134,134,134,134,0,63])
        np.testing.assert_allclose(values[:,0],[134,112,112,112,112])
        p=near.places([0,0,18,18],2)
        self.assertEqual(len(p),16)
        np.testing.assert_equal(p[0],[5,5,5])

    def test_matching(self):
        block=np.array([[100,100,100,100,2,t]for t in (90,160,90,150)],float)
        xy=np.array([[i,50,0]for i in (0,40,80,120)])
        pairs=near.matching(block,xy,8,3,25)
        np.testing.assert_equal(pairs,[[1,0],[3,2]])
        from unittest.mock import patch
        with patch.object(near,'cKDTree',None):
            np.testing.assert_equal(near.matching(block,xy,8,3,25),pairs)
        self.assertEqual(len(near.matching(block[:2],xy[:2],10,3,25)),0)
        for attr,bad in enumerate((104,96,96,98.49,4.1,114.9)):
            copy=block[:2].copy()
            copy[1,attr]=bad
            self.assertEqual(len(near.matching(copy,xy[:2],8,3,25)),0)

    def test_cumulative(self):
        # Equal colour initially. A change in the two surroundings affects
        # different centres unevenly, then the difference disappears.
        xy=np.array([[40*i,50,i//2] for i in range(24)])
        def matrices(da,db):
            a,b=100+da,100+db
            z=np.array([[a,a,a,a,1,149],[b,b,b,b,1,107]]*12,float)
            return np.stack([z,z,z])
        frames=[matrices(*p)for p in [(0,0),(4,7),(7,9),(6,6)]]
        out=trail.analyze(xy,frames,8,3,25,4)
        self.assertTrue(out['ok'])
        self.assertEqual(out['n'],12)
        self.assertEqual([z['y']for z in out['steps']],[-3,2])
        self.assertEqual([z['y']for z in out['breaks']],[1])
        self.assertEqual([z['y']for z in out['last']],[-3,0])
        self.assertEqual(out['last'][1]['below'],0)
        for key in ('early','late','tail'):
            np.testing.assert_allclose(out['bands'][key],[0,-3,-2,0])
        self.assertFalse(trail.analyze(xy,frames,8,3,50,4)['ok'])


if __name__=='__main__':
    unittest.main()
