from PIL import Image
from pathlib import Path
from io import BytesIO
import numpy as np
import hashlib,json
def identify(data, measurements, boxes):
 im=Image.open(BytesIO(data))
 if im.size!=(5923,3949) or im.mode!='RGB' or im.getexif().get(274,1)!=1:
  raise ValueError('成片尺寸或颜色格式不符')
 arr=np.asarray(im)
 factor=3949/1080
 offset=(5923-960*factor)/2
 rows={}; errors=[]
 for name,panel in boxes.items():
  (x,y,r,b),other=panel
  bounds=[round(offset+x*factor),round(y*factor),round(offset+r*factor),round(b*factor)]
  x1,y1,x2,y2=bounds
  observed=arr[y1:y2,x1:x2].mean((0,1))
  nominal=np.asarray([v['rgb'] for v in measurements['regions'][name]])
  err=np.abs(nominal-observed).mean(axis=1)
  errors.append(err)
  rows[name]=dict(box=bounds,rgb=[round(float(v),3) for v in observed],mae=[round(float(v),3) for v in err])
 return dict(sha256=hashlib.sha256(data).hexdigest(),size=[5923,3949],meanRGBError=[round(float(v),3) for v in np.mean(errors,axis=0)],perBox=rows)
