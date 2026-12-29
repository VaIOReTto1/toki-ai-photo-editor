"""Read native bitmap pixels only. No converted images or copies are written."""
import argparse
import json
from pathlib import Path
import numpy as np
import measure

def quantify():
    source=measure.load("MTO9")
    c=np.ptp(source.astype(np.int16),axis=-1)
    bands=[]
    for left,right in [(0,272),(272,544),(0,544)]:
        positions=[(x,y) for x in [-1,0,1] for y in [-1,0,1]]
        def frame(offset,coords):
            x,y=coords
            return c[4+y:254+y,4+offset+x:268+offset+x]
        base=frame(left,(0,0))
        cur=frame(right,(0,0))
        changes=cur-base
        ranks=[]
        for h in [4,8,12]:
            def count(diff):
                return [int(np.sum(diff>=h)),int(np.sum(diff<=-h))]
            every=np.asarray([count(frame(right,p)-frame(left,q)) for p in positions for q in positions])
            ranks.append({"threshold":h,"increaseDecrease":count(changes),"min":every.min(axis=0).tolist(),"max":every.max(axis=0).tolist()})
        blocks=[]
        for r in range(0,246,6):
            for s in range(0,264,6):
                blocks.append(changes[r:r+6,s:s+6].mean())
        regions=np.asarray(blocks)
        bands.append({"columns":[left,right],"n":int(changes.size),
            "delta":round(float(changes.mean()),4),"meanAbsolute":round(float(np.abs(changes).mean()),4),
            "splitPositiveAndNegative":[round(float(np.maximum(changes,0).mean()),4),round(float(np.minimum(changes,0).mean()),4)],
            "counts":ranks,"blocks6x6":{"n":len(blocks),"increaseAtLeast8":int(np.sum(regions>=8)),"decreaseAtLeast8":int(np.sum(regions<=-8))}})
    return bands

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--folder",dest="input",type=Path)
    group.add_argument("--fetch",dest="online",action="store_true")
    measure.ARGS=parser.parse_args()
    print(json.dumps(quantify(),indent=1))
