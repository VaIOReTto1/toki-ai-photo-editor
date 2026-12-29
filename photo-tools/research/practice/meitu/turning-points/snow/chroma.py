from pathlib import Path
import json,hashlib
from PIL import Image
import numpy as np
def color_diff(a,box,radius):
 x,y,r,b=box
 def estimate(i,j):
  region=a[y+j:b+j,x+i:r+i].astype(float)
  return float(np.mean(region[:,:,0]-region[:,:,2]))
 values=[estimate(i,j) for i in range(-radius,radius+1) for j in range(-radius,radius+1)]
 return (estimate(0,0),min(values),max(values))
def verify(photos,p):
 images=[]
 for field in ('before','after'):
  f=p[field];fn=photos/(f['id']+'.raw')
  if hashlib.sha256(fn.read_bytes()).hexdigest()!=f['sha256']:raise ValueError(fn)
  with Image.open(fn) as im:images.append(np.asarray(im.convert('RGB')))
 out={}
 for n,rect in p['regions'].items():
  a,b=[color_diff(x,rect,1) for x in images]
  out[n]=dict(rb=[round(a[0],3),round(b[0],3)],ranges=[[round(v[1],3),round(v[2],3)] for v in (a,b)],delta=[round(b[1]-a[2],3),round(b[2]-a[1],3)])
 return out
