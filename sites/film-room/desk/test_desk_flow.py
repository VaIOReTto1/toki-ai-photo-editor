"""Offline integration fixtures only. No queue, credentials, network or real pictures."""
import json
from pathlib import Path
import subprocess
import tempfile
import os
from unittest.mock import patch
import time
import unittest

from PIL import Image
import evidence
import review_photo as r

HERE = Path(__file__).resolve().parent
FIXTURE = """
const sharp=require('sharp')
const data=Buffer.alloc(3*224*180)
for(let i=0;i<data.length;i+=3) {
  const n=i/3
  data[i]=n%224;data[i+1]=Math.floor(n/224);data[i+2]=(n*41%251)
}
sharp(data,{raw:{width:224,height:180,channels:3}}).withMetadata({orientation:6})
.withIccProfile('p3').jpeg({quality:90}).toBuffer().then(b=>process.stdout.write(b))
"""

class Desk(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(r, 'ROOT', root))
        self.enterContext(patch.dict(os.environ, {'TOKI_ROLLS':str(root)}))
        tmp=tempfile.TemporaryDirectory(dir=root,prefix='fixture-')
        self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)/'dummy'
        self.d.mkdir()
        src=self.d/'original'
        src.write_bytes(subprocess.check_output(['node','-e',FIXTURE],cwd=HERE))
        self.put('info.json',dict(group=self.d.parent.name,number=1,id=self.d.name,
            sha=r.digest(src),size=src.stat().st_size,expires=time.time()+240))
        r.run(self.d,'start')
        self.p=p=r.read(self.d,r.PLAN)
        self.assertEqual(p['source']['pixels'],[180,224])
        self.assertEqual(p['source']['profile'],'p3')
        p['decisions']={k:k+' fixture' for k in r.FIELDS}
        p['baseline']='base.png'
        p['trial']=dict(mode='fork',counter='darker',regions={
            'target':dict(label='patch',rect=[.05,.2,.3,.45]),
            'reference':dict(label='mid',rect=[.5,.1,.9,.5]),
            'protect':dict(label='high',rect=[.1,.7,.8,.9])})
        self.put(r.PLAN,p)
        r.run(self.d,'vision',goals=['one','two','three'])
    def put(self,name,value):
        (self.d/name).write_text(json.dumps(value))
    def node(self,*args,fail=False):
        run=subprocess.run(['node',*args],cwd=HERE,capture_output=True,text=True)
        self.assertEqual(run.returncode!=0,fail,run.stderr or run.stdout)
        return (run.stderr if fail else run.stdout).strip()
    def make(self,name,global_,layers=()):
        self.node('proof.cjs',self.d,name,'init')
        f=name+'.recipe.json'
        self.put(f,{**r.read(self.d,f),'reason':'fixture '+name,'global':global_,'layers':layers,
                    'layerNotes':['range test '+str(i) for i in range(len(layers))]})
        self.node('proof.cjs',self.d,name)
    def compare(self,*names):
        p=Path(self.node('compare.cjs',self.d,*names))
        items=r.read(self.d,p.name+'.json')['key']
        # Synthetic test fixtures require a known winner, never do this in a review.
        choice=next(i+1 for i,item in enumerate(items) if item['name']=='local.png')
        self.node('compare.cjs','reveal',p,str(choice),'fixture')
        self.node('compare.cjs','reveal',p,str(choice),'replacement',fail=True)
        return p.name
    def test_end_to_end(self):
        self.node('proof.cjs',self.d,'nulltest','control')
        with self.assertRaisesRegex(ValueError,'像素与原片相同'):
            evidence.summary(self.d/'original',self.d/'nulltest.control.png',self.p['trial']['regions'])
        self.node('pair.cjs',self.d,'nulltest.control.png','control')
        self.assertFalse((self.d/'pair.json').exists())
        self.assertTrue((self.d/'neutral-after.jpg').is_file())
        g=dict(curve=[[0,0],[70,63],[255,255]])
        self.make('base',g)
        self.make('alt',dict(chroma=.94))
        self.make('local',g,[dict(range=[10,35,76,125],balance=[2,1,0],mix=.85)])
        self.assertEqual(r.image_info(self.d/'local.png')['profile'],'p3')
        log=r.read(self.d,'local.png.proof.json')['trace']
        self.assertEqual(log['input']['size'],[180,224])
        self.assertEqual(log['input']['orientation'],6)
        self.assertEqual(log['output']['file'],r.digest(self.d/'local.png'))
        self.assertEqual(log['input']['icc'],log['output']['icc'])
        self.assertEqual(len(log['steps']),2)
        self.assertEqual(log['steps'][0]['output'],log['steps'][1]['input'])
        self.assertEqual(log['steps'][0]['output'],r.read(self.d,'base.png.proof.json')['trace']['output']['pixels'])
        self.assertGreater(log['steps'][1]['impact']['changed'],0)
        def step(action,note=None,**kw):
            return r.run(self.d,action,'local.png',note,**kw)
        self.p['baseline']='original'
        self.put(r.PLAN,self.p)
        with self.assertRaisesRegex(ValueError,'第二份'):
            step('pass','1',sheet=self.compare('local.png'))
        sheet=self.compare('base.png','local.png','alt.png')
        self.p['baseline']='alt.png'
        self.put(r.PLAN,self.p)
        with self.assertRaisesRegex(ValueError,'相同全局'): step('pass','1',sheet=sheet)
        self.p['baseline']='base.png'
        self.put(r.PLAN,self.p)
        saved=r.read(self.d,'local.png.proof.json')
        inconsistent=r.read(self.d,'local.png.proof.json')
        inconsistent['trace']['steps'][1]['input']='bad'
        self.put('local.png.proof.json',inconsistent)
        with self.assertRaisesRegex(ValueError,'不连续'):step('pass','1',sheet=sheet)
        self.put('local.png.proof.json',saved)
        self.assertIn('absY90',step('pass','1',sheet=sheet))
        step('pass','2',risk='b')
        full=json.loads(step('inspect'))
        self.assertEqual(full['source']['icc'],full['result']['icc'])
        self.assertIn('withoutLocal',full)
        self.assertIn('localDelta',full)
        self.assertEqual(full['result']['orientation'],1)
        step('pass','3',risk='c')
        self.node('pair.cjs',self.d,'local.png')
        enc=r.read(self.d,'pair.json')['encoding']
        self.assertEqual(enc['size'],[180,224])
        self.assertEqual(enc['subsampling'],'4:4:4')
        self.assertEqual(enc['quality'],94)
        small=json.loads(step('inspect'))
        self.assertIn('vsFull',small)
        self.assertEqual(small['preview']['result']['size'],[180,224])
        step('pass','4',risk='d')
        step('pass','5',risk='e',match=['xx','yy','zz'])
        self.assertIn(r.digest(self.d/'local.png'),step('check'))
        self.assertEqual(len(step('receipt')['rounds']),5)
        self.node('pair.cjs',self.d,'after.jpg',fail=True)
        record=r.read(self.d,'pair.json')
        self.put('pair.json',{k:v for k,v in record.items() if k!='encoding'})
        with self.assertRaisesRegex(ValueError,'网页'):step('receipt')
        self.put('pair.json',record)
        saved_recipe=r.read(self.d,'local.recipe.json')
        self.put('local.recipe.json',{**saved_recipe,'reason':'changed'})
        with self.assertRaisesRegex(ValueError,'配方已变化'):step('receipt')
        self.put('local.recipe.json',saved_recipe)
        self.put('local.png.proof.json',{**r.read(self.d,'local.png.proof.json'),'control':True})
        with self.assertRaisesRegex(ValueError,'试稿记录'):step('receipt')
    def test_layer_notes_required(self):
        self.node('proof.cjs',self.d,'notes','init')
        f='notes.recipe.json'
        self.put(f,{**r.read(self.d,f),'reason':'fixture','layers':[dict(range=[0,12,234,255],chroma=.9)]})
        self.assertIn('layerNotes',self.node('proof.cjs',self.d,'notes',fail=True))
        self.assertFalse((self.d/'notes.png').exists())

    def test_preview_changes_scale_and_preserves_orientation(self):
        big=FIXTURE.replace('224*180','1800*1350').replace('width:224,height:180','width:1800,height:1350')
        src=self.d/'original'
        src.write_bytes(subprocess.check_output(['node','-e',big],cwd=HERE))
        self.put('info.json',{**r.read(self.d,'info.json'),'sha':r.digest(src),'size':src.stat().st_size})
        # Neutral JPEG preview pair of a large, rotated tagged fixture.
        (self.d/'sizing.jpg').write_bytes(src.read_bytes())
        self.node('pair.cjs',self.d,'sizing.jpg','control')
        a,b=self.d/'neutral-before.jpg',self.d/'neutral-after.jpg'
        self.assertEqual(r.digest(a),r.digest(b))
        self.assertLess(a.stat().st_size,1048576)
        w,h=r.image_info(a)['pixels']
        self.assertLess(h,1800)
        self.assertEqual(4*w,3*h)
    def test_rethink(self):
        self.make('testa',dict(chroma=.9))
        vision=r.digest(self.d/r.VISION)
        def change():
            r.run(self.d,'rethink','testa.png','test',goals=['dark','warm','quiet'])
        with self.assertRaisesRegex(ValueError,'退回'): change()
        r.run(self.d,'return','testa.png','too bright')
        change()
        self.assertEqual(r.digest(self.d/r.VISION),vision)
        self.assertIn('dark',r.run(self.d,'show'))
        with self.assertRaisesRegex(ValueError,'构思后'):r.run(self.d,'check','testa.png')
        self.make('testb',dict(chroma=.97))
        with self.assertRaisesRegex(ValueError,'0/5'):r.run(self.d,'check','testb.png')
        self.assertEqual(r.digest(self.d/r.HISTORY),r.read(self.d,'testb.png.proof.json')['direction'])
        old=next(self.d.glob('review-*.json'))
        self.put(old.name,{**r.read(self.d,old.name),'photo':None})
        with self.assertRaisesRegex(ValueError,'改判'): r.run(self.d,'show')
    def test_local_changes_outside_target(self):
        a=dict(Y=60,RG=6,GB=2,span=25,step=3,nearWhitePct=0)
        before={role:a for role in evidence.ROLES}
        rep={'lookAgain':[],'edited':dict(target=dict(a,Y=65),reference=dict(a,Y=72),
                                         protect=dict(a,RG=10,nearWhitePct=3))}
        evidence.local_effect(rep,before)
        self.assertEqual(rep['localDelta']['reference']['Y'],12)
        self.assertEqual(len(rep['lookAgain']),3)
        self.assertIn('参照区',' '.join(rep['lookAgain']))
        self.assertIn('保护区',' '.join(rep['lookAgain']))
    def test_channel_counts(self):
        a=Image.new('RGB',(2,2),(249,20,255))
        b=Image.new('RGB',(2,2),(255,0,255))
        counts=evidence.channel_counts(a,b)
        self.assertEqual(counts['new250plus'],[4,0,0])
        self.assertEqual(counts['new255'],[4,0,0])
        self.assertEqual(counts['new0'],[0,4,0])
        with Image.open(self.d/'original') as im:
            im.transpose(Image.Transpose.ROTATE_270).save(self.d/'bad.png',icc_profile=None)
        with self.assertRaisesRegex(ValueError,'色彩配置'):
            evidence.summary(self.d/'original',self.d/'bad.png',self.p['trial']['regions'])

if __name__=='__main__':unittest.main()
