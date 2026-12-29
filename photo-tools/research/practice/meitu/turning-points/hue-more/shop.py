"""Read only the original stills. No image is saved or resampled."""
from pathlib import Path
import argparse, json, itertools, subprocess, io, time, hashlib
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parent
src=json.loads((root/'shop.json').read_text())
expected=root/'readings.json'
# Pixel coordinates of the 7th still. Avoid black lower bar and the compare icon.
anchors=[(40,103),(122,103),(42,138),(76,149),(111,143),(144,145),(124,172),(209,140),(231,137),(208,161),(196,215),(153,225),(91,255),(134,273),(164,288),(178,308),(111,318),(21,276),(60,293),(231,309)]
# Selected from the enlarged photo in still 9. Right and bottom bounds excluded.
boxes={
 '面颊':[277,193,296,211],'发丝':[330,217,351,254],
 '黄衣袖面':[269,303,305,346],'左侧前臂':[214,377,232,394],
 '挎包':[322,504,348,530],'右侧毛绒挂件':[379,456,397,481],
 '墨绿边框':[8,122,22,210], '左侧白衫':[66,175,128,210],
 '右侧白衫':[431,208,503,245],'红心':[477,120,500,138],
 '叠衣亮顶':[82,350,143,373], '白墙':[95,7,177,29],
 '右下叠衣':[439,473,523,537], '格纹下摆':[216,530,261,563]}
base={7:(1,0),9:(580/275,-163),10:(1,-4),11:(1,0)}
def fetch(row,folder):
 if folder: b=(folder/f"{row['id']}.png").read_bytes()
 else:
  if not row['url'].startswith('https://postfiles.pstatic.net/'):raise ValueError('Unexpected site')
  b=subprocess.run(['curl','-fsS','--proto','=https','--max-time','25','--max-filesize','1500000',row['url']],stdout=subprocess.PIPE,check=True).stdout
  time.sleep(.7)
 if len(b)!=row['bytes'] or hashlib.sha256(b).hexdigest()!=row['sha256']:raise ValueError('Different image '+str(row['id']))
 im=Image.open(io.BytesIO(b))
 assert list(im.size)==row['size'] and im.format=='PNG' and im.n_frames==1
 return np.asarray(im.convert('RGB'),dtype=np.int16)

def align(a,b,scale,intercept):
 # Only compare existing samples at original coordinates. Search +/- 6 output pixels.
 def locate(x,y):
  xx=np.arange(x-10,x+11); yy=np.arange(y-10,y+11)
  src=a[np.ix_(yy,xx)].ravel()
  src=src-src.mean()
  mapped_x=np.floor((xx+.5)*scale).astype(int)
  mapped_y=np.floor((yy+.5)*scale+intercept).astype(int)
  def score(dx,dy):
   v=b[np.ix_(mapped_y+dy,mapped_x+dx)].ravel()
   v-=v.mean()
   return float((v*src).sum()/np.sqrt((src*src).sum()*(v*v).sum()))
  corr,dx,dy=max((score(dx,dy),dx,dy) for dx,dy in itertools.product(range(-6,7),repeat=2))
  return [x,y,dx,dy,round(corr,5)]
 result=[locate(*p) for p in anchors]
 xoff,yoff=np.rint(np.median(np.asarray(result)[:,2:4],axis=0)).astype(int)
 return dict(scale=scale,offset=[int(xoff),int(yoff)+intercept],landmarks=result)

def measure(images):
 y={i:(v.astype(float)@[.2126,.7152,.0722]) for i,v in images.items()}
 identical=(images[7][:350]==images[8][:350]).all(axis=2)
 geo={i:align(y[7],y[i],*base[i]) for i in [9,10,11]}
 geo[7]=dict(scale=1,offset=[0,0])
 def to_frame(i,box):
  frame=geo[i]
  base9=(np.array(box)-geo[9]['offset']*2)/geo[9]['scale']
  return np.round(base9*frame['scale']+frame['offset']*2).astype(int).tolist()
 def summary(i,box):
  # mean Y', median Y', mean max-min, percentage RGB>=250, any channel >=250.
  p=images[i]
  def values(dx,dy):
   l,t,r,b=box
   assert l+dx>=0 and t+dy>=0 and r+dx<=p.shape[1] and b+dy<=p.shape[0]
   region=p[t+dy:b+dy,l+dx:r+dx]
   lum=y[i][t+dy:b+dy,l+dx:r+dx]
   return np.array([lum.mean(),np.median(lum),np.ptp(region,axis=2).mean(),100*(region.min(axis=2)>=250).mean(),100*(region.max(axis=2)>=250).mean()])
  size=4 if i==9 else 2
  variants=np.array([values(dx,dy) for dx,dy in itertools.product(range(-size,size+1),repeat=2)])
  return values(0,0),variants.min(axis=0),variants.max(axis=0)
 def rnd(a):return np.round(a,3).tolist()
 def region(box):
  b={i:to_frame(i,box) for i in base}
  r={i:summary(i,z) for i,z in b.items()}
  diffs={}
  for start,end in [(7,9),(10,11),(7,10),(7,11)]:
   va,la,ha=r[start];vb,lb,hb=r[end]
   diffs[f'{start}-{end}']=[rnd(vb-va),rnd(lb-ha),rnd(hb-la)]
  return {'box':b,'values':{k:rnd(v[0]) for k,v in r.items()},'changes':diffs}
 def count_red(i,box):
  l,t,r,b=box;p=images[i][t:b,l:r]
  excess=p[:,:,0]-p[:,:,1:].max(axis=2)
  return [int((excess>h).sum()) for h in (20,35,50)]
 controls={7:{'brightness':[65,452,94,469],'exposure':[160,452,192,469]},8:{'flash':[86,452,135,469],'pro':[138,452,194,469]},9:{'correction':[58,797,155,821],'natural':[190,797,269,821],'low':[309,797,393,821],'back':[442,797,510,821]},10:{'exposure':[74,450,106,465],'flash':[116,450,156,465],'pro':[160,450,213,465]},11:{'exposure':[74,454,106,469],'flash':[116,454,156,469],'pro':[160,454,213,469]}}
 return dict(same7to8=[int(identical.sum()),int(identical.size)],geometry=geo,ui={i:{k:[v,count_red(i,v)] for k,v in slots.items()} for i,slots in controls.items()},metrics=['mean Y','median Y','mean C','% all >=250','% any >=250'],regions={k:region(v) for k,v in boxes.items()})
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 group=parser.add_mutually_exclusive_group()
 group.add_argument('--fetch',action='store_true')
 group.add_argument('--folder',type=Path)
 parser.add_argument('--check',action='store_true')
 opts=parser.parse_args()
 if opts.fetch or opts.folder:
  images={r['id']:fetch(r,opts.folder) for r in src['frames'] if r['id']!=6}
  results=json.loads(json.dumps(measure(images)))
  if opts.check:assert results==json.loads(expected.read_text())
  else:print(json.dumps(results,ensure_ascii=False,separators=(',',':')))
 else:
  assert opts.check, 'use --fetch, --folder or --check'
  results=json.loads(expected.read_text())
 if opts.check:
  assert set(results['regions'])==set(boxes)
  for name,row in results['regions'].items():
   assert row['box']['9']==boxes[name]
   for step,(delta,lo,hi) in row['changes'].items():
    a,b=step.split('-')
    assert np.allclose(np.subtract(row['values'][b],row['values'][a]),delta,rtol=0,atol=.0011)
    assert all(l<=d<=h for l,d,h in zip(lo,delta,hi))
  print('OK', len(results['regions']),'regions')
