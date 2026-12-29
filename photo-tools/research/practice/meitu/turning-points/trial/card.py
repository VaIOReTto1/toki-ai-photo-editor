"""An optional original-only numeric card. No lookup by source, no references."""
import numpy as np


def describe(x):
    a=x.astype(np.float64).reshape(-1,3)
    y=a@[.2126,.7152,.0722]
    u=np.sort(y)
    d=len(y)//4
    values=[u[:d].mean(),u[d:-d].mean(),u[-d:].mean(),*np.percentile(u,[5,95])]
    t=a/255
    linear=np.where(t<=.04045,t/12.92,((t+.055)/1.055)**2.4)
    xyz=linear @ np.array([[.4124564,.3575761,.1804375],
                          [.2126729,.7151522,.0721750],
                          [.0193339,.1191920,.9503041]]).T / [.95047,1.,1.08883]
    f=np.where(xyz>(6/29)**3,np.cbrt(xyz),(29/6)**2*xyz/3+4/29)
    X,Y,Z=f.T
    c=np.hypot(500*(X-Y),200*(Y-Z))
    counts=[np.mean(y>=245),np.mean(a.max(axis=1)>=250),np.mean(c>=40)]
    labels=['D','M','H','P05','P95','Y245','RGB250','C40']
    numbers=[f'{t:.0f}' for t in values]+[f'{q*100:.1f}%' for q in counts]
    return '~'.join(k+'='+v for k,v in zip(labels,numbers))
