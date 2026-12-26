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

    def test_region_preview_checks_orientation_and_preserves_the_original_plan(self):
        vision=self.d/r.VISION
        tmp=self.d/'hold-vision.json'
        vision.replace(tmp)
        before={p.name:r.digest(p) for p in self.d.iterdir() if p.is_file()}
        report=Path(self.node('regions.cjs',self.d))
        self.assertEqual(report.parent.parent,self.d)
        box=json.loads(report.read_text())
        self.assertEqual(box['size'],[180,224])
        self.assertFalse(box['locked'])
        self.assertEqual(box['source'],before['original'])
        self.assertEqual(box['marker'],r.digest(report.parent/'locations.png'))
        for row in box['zones']:
            self.assertEqual(row['sha'],r.digest(report.parent/row['file']))
            self.assertEqual(row['count'],(row['x2']-row['x1'])*(row['y2']-row['y1']))
        self.assertEqual(before,{p.name:r.digest(p)for p in self.d.iterdir() if p.is_file()})
        tmp.replace(vision)
        another=Path(self.node('regions.cjs',self.d))
        self.assertTrue(json.loads(another.read_text())['locked'])
        self.assertNotEqual(another,report)
        self.p['trial']['regions']['target']['rect'][0]=.18
        self.put(r.PLAN,self.p)
        self.node('regions.cjs',self.d,fail=True)
        self.put('info.json',{**r.read(self.d,'info.json'),'expires':0})
        self.node('regions.cjs',self.d,fail=True)
        self.assertEqual(len(list(self.d.glob('regions-*'))),2)

    def test_inspection_replays_layers_without_changing_photo_or_review(self):
        self.make('map', {'balance':[3,0,0]}, [
            {'range':[-1,0,255,256], 'balance':[6,0,0]},
            {'range':[-1,0,255,256], 'balance':[0,12,0]},
            {'range':[-1,0,255,256], 'mix':0, 'balance':[6,0,0]}])
        before={p.name:r.digest(p) for p in self.d.iterdir() if p.is_file()}
        file=Path(self.node('inspect.cjs',self.d,'map'))
        self.assertEqual(file.parent.parent,self.d)
        self.assertEqual(file.stat().st_mode & 0o077,0)
        self.assertEqual(before,{p.name:r.digest(p) for p in self.d.iterdir() if p.is_file()})
        report=json.loads(file.read_text())
        self.assertEqual(report['size'],[180,224])
        self.assertEqual(report['proof'],before['map.png.proof.json'])
        rows=report['rows']
        self.assertEqual(len(rows),4)
        relation=report['relations']
        self.assertEqual(relation['version'],1)
        self.assertEqual(len(relation['definition']),3)
        self.assertEqual(relation['source'],rows[0]['added']['relations']['before'])
        self.assertEqual(relation['final'],rows[-1]['added']['relations']['after'])
        self.assertEqual(relation['final'],rows[1]['final']['relations']['after'])
        self.assertIn('target-protect',relation['change']['gaps'])
        table=file.parent/report['stages']['file']
        self.assertEqual(table.stat().st_mode & 0o077,0)
        self.assertEqual(report['stages']['sha256'],r.digest(table))
        summary=table.read_text()
        self.assertIn(report['output'],summary)
        self.assertIn('已保留局部层数 3',summary)
        self.assertNotIn('undefined',summary)
        lines=[s.split('\t') for s in summary.splitlines()]
        for region,role in zip('TRP',('target','reference','protect')):
            (line,)=[l for l in lines if l[:2]==[region,'平均亮度']]
            start,base,global_change,local_change,end=map(float,line[2:])
            self.assertEqual(start,relation['source'][role]['meanY'])
            self.assertEqual(base,rows[0]['added']['relations']['after'][role]['meanY'])
            self.assertEqual(end,relation['final'][role]['meanY'])
            self.assertAlmostEqual(base-start,global_change,places=3)
            # Overlapping masks cannot be added as if they were independent.
            self.assertAlmostEqual(end-base,local_change,places=3)
        (gap,)=[l for l in lines if l[:2]==['T−P','红减蓝']]
        self.assertEqual(float(gap[-1]),relation['final']['gaps']['target-protect']['redMinusBlue'])
        self.assertEqual(rows[-1]['final']['relations']['change']['protect']['meanY'],0)
        added=rows[1]['added']['relations']['change']['target']
        net=rows[1]['final']['relations']['change']['target']
        # Red moves the same amount in this window. Green changes only when masks overlap.
        self.assertEqual(added['redMinusBlue'],net['redMinusBlue'])
        self.assertNotEqual(added['greenResidual'],net['greenResidual'])
        self.assertNotEqual(added['meanY'],net['meanY'])
        self.assertNotIn('final',rows[0])
        self.assertNotEqual(rows[1]['added']['peak'],rows[1]['final']['peak'])
        self.assertIn('inspect-protected-region',rows[2]['checks'])
        self.assertEqual(rows[3]['checks'],['empty-selection'])
        self.assertIsNone(rows[3]['final']['centerPercent'])
        for row in rows:
            for key in ('added','final'):
                if key in row:
                    step=row[key]
                    self.assertEqual(step['sha256'],r.digest(file.parent/step['map']))
                    self.assertEqual(step['changed'],step['impact']['changed'])
        self.assertNotEqual(file,Path(self.node('inspect.cjs',self.d,'map')))
        recipe=r.read(self.d,'map.recipe.json')
        self.put('map.recipe.json',{**recipe,'reason':'different reason'})
        self.node('inspect.cjs',self.d,'map',fail=True)
        self.put('map.recipe.json',recipe)
        self.node('inspect.cjs',self.d,'../map',fail=True)
        self.put('info.json',{**r.read(self.d,'info.json'),'expires':0})
        self.node('inspect.cjs',self.d,'map',fail=True)
        self.assertEqual(len(list(self.d.glob('inspection-*'))),2)

    def test_stages_report_zero_local_movement_for_a_global_choice(self):
        self.make('global_only',{'balance':[12,-2,5]},[])
        target=Path(self.node('inspect.cjs',self.d,'global_only')).parent/'stages.txt'
        text=target.read_text()
        self.assertIn('已保留局部层数 0',text)
        cells=[s.split('\t')for s in text.splitlines()if '\t'in s][1:]
        self.assertEqual(len(cells),33)
        for row in cells:
            self.assertEqual(len(row),7)
            self.assertEqual(row[3],row[6])
            self.assertIn(row[5],['0','—'])

    def test_inspection_catches_a_misplaced_mask_and_rejects_mask_changes(self):
        # Input has EXIF 6. Mask coordinates use the upright image.
        script="""
const sharp=require('sharp')
const data=Buffer.alloc(180*224)
for(let y=170;y<180;y++)data.fill(255,180*y+36,180*y+56)
sharp(data,{raw:{width:180,height:224,channels:1}}).toColourspace('b-w')
  .png().toBuffer().then(b=>process.stdout.write(b))
"""
        mask=self.d/'area.png'
        mask.write_bytes(subprocess.check_output(['node','-e',script],cwd=HERE))
        self.make('patch',{},[{'range':[-1,0,255,256]},
                              {'mask':'area.png', 'balance':[12,4,0]}])
        p=Path(self.node('inspect.cjs',self.d,'patch'))
        rows=json.loads(p.read_text())['rows']
        # A neutral layer contributes no change at first, then dilutes the patch.
        self.assertEqual(rows[1]['added']['changed'],0)
        self.assertGreater(rows[1]['final']['changed'],180)
        self.assertEqual(rows[1]['checks'],['target-unchanged','inspect-protected-region'])
        step=rows[2]['final']
        self.assertEqual(step['spatial'],200)
        self.assertEqual(step['selected'],200)
        self.assertEqual(step['areas']['target']['changed'],0)
        self.assertGreater(step['areas']['protect']['changed'],180)
        self.assertEqual(rows[2]['checks'],['target-unchanged','inspect-protected-region'])
        self.assertAlmostEqual(step['centerPercent'][0],25.56,delta=.6)
        self.assertAlmostEqual(step['centerPercent'][1],78.13,delta=.6)
        mask.write_bytes(mask.read_bytes()+b'changed')
        self.node('inspect.cjs',self.d,'patch',fail=True)

    def compare(self,*names):
        p=Path(self.node('compare.cjs',self.d,*names))
        items=r.read(self.d,p.name+'.json')['key']
        # Synthetic test fixtures require a known winner, never do this in a review.
        choice=next(i+1 for i,item in enumerate(items) if item['name']=='local.png')
        self.node('compare.cjs','reveal',p,str(choice),'fixture')
        self.node('compare.cjs','reveal',p,str(choice),'replacement',fail=True)
        return p.name

    def focus_setup(self):
        settings={'balance':[1,2,0]}
        self.make('base',settings)
        self.make('other',{'balance':[0,0,-5]})
        self.make('local',settings,[{'range':[-1,0,255,256],'balance':[3,-8,0]}])
        self.put(r.PLAN,self.p)

    def focus_pair(self):
        sheet=Path(self.node('compare.cjs','focus',self.d,'local.png','other.png','base.png'))
        first=r.read(self.d,sheet.name+'.json')
        names=[c['name']for c in first['key']]
        order=first['focus']['order']
        self.assertCountEqual(order,['original','local.png','other.png'])
        self.assertEqual([x for x in order if x!='original'],
                         [x for x in names if x in ('local.png','other.png')][::-1])
        self.assertEqual(r.digest(self.d/(sheet.name+'.focus.png')),first['focus']['sha'])
        position=lambda n: str(names.index(n)+1)
        second=lambda n: str(order.index(n)+1)
        return sheet,position,second

    def test_focus_records_both_looks_and_binds_the_same_proof(self):
        self.focus_setup()
        sheet,pos,second=self.focus_pair()
        # Read actual rendered panels, not just their layout metadata.
        with Image.open(sheet) as a, Image.open(str(sheet)+'.focus.png') as b:
            self.assertEqual(a.size,(180*4+6*3,224))
            self.assertEqual(b.size,(180*3+6*2,224))
            def tile(board,n):
                start=(int(n)-1)*186
                return board.crop((start,0,start+180,224)).tobytes()
            for name in ('local.png','other.png','original'):
                self.assertEqual(tile(a,pos(name)),tile(b,second(name)))
        self.node('compare.cjs','confirm',sheet,'1','missing first look',fail=True)
        view=self.node('compare.cjs','reveal',sheet,pos('local.png'),'close look')
        self.assertEqual(view,str(sheet)+'.focus.png')
        self.assertFalse(Path(str(sheet)+'.review.json').exists())
        self.node('compare.cjs','reveal',sheet,'1','repeat',fail=True)
        self.node('compare.cjs','confirm',sheet,'4','out of range',fail=True)
        data=json.loads(self.node('compare.cjs','confirm',sheet,second('local.png'),'second look'))
        self.assertTrue(data['agrees'])
        self.assertEqual(data['selected'],data['second']['selected'])
        self.assertEqual(data['selected']['name'],'local.png')
        self.node('compare.cjs','confirm',sheet,'1','repeat',fail=True)
        r.run(self.d,'pass','local.png','file and position kept',sheet=sheet.name)
        prior=r.read(self.d,sheet.name+'.first.json')
        self.put(sheet.name+'.first.json',{**prior,'firstLook':'changed'})
        with self.assertRaisesRegex(ValueError,'初选'):
            r.run(self.d,'pass','local.png','new risk',risk='risk')

    def test_focus_does_not_approve_a_reversal_or_a_missing_preference(self):
        self.focus_setup()
        for label in ['other.png','original','tie','reject']:
            with self.subTest(choice=label):
                sheet,pos,second=self.focus_pair()
                self.node('compare.cjs','reveal',sheet,pos('local.png'),'before')
                k=label if label in ('tie','reject') else second(label)
                info=json.loads(self.node('compare.cjs','confirm',sheet,k,'after'))
                self.assertFalse(info['agrees'])
                with self.assertRaisesRegex(ValueError,'复看未一致'):
                    r.run(self.d,'pass','local.png','blocked',sheet=sheet.name)
        sheet,pos,second=self.focus_pair()
        self.node('compare.cjs','reveal',sheet,pos('local.png'),'first')
        path=Path(str(sheet)+'.focus.png')
        path.write_bytes(path.read_bytes()+b'changed')
        self.node('compare.cjs','confirm',sheet,second('local.png'),'again',fail=True)

    def test_focus_can_compare_just_two_and_keeps_the_expiry(self):
        self.focus_setup()
        self.node('compare.cjs','focus',self.d,'base.png',fail=True)
        self.node('compare.cjs','focus',self.d,'base.png','base.png',fail=True)
        p=Path(self.node('compare.cjs','focus',self.d,'local.png','base.png'))
        self.node('compare.cjs','reveal',p,'tie','no clear difference')
        meta=r.read(self.d,'info.json')
        self.put('info.json',{**meta,'expires':0})
        self.node('compare.cjs','confirm',p,'tie','too late',fail=True)
        self.assertFalse((self.d/(p.name+'.review.json')).exists())

    def test_identical_pixels_different_files_cannot_win_a_preview(self):
        # Two valid, differently encoded synthetic files, visually identical.
        for i in (0,9):
            code="""const sharp=require('sharp')
sharp({create:{width:180,height:224,channels:3,background:'#706656'}})
.png({compressionLevel:Number(process.argv[1])}).toBuffer().then(b=>process.stdout.write(b))"""
            (self.d/f'tile{i}.png').write_bytes(subprocess.check_output(['node','-e',code,str(i)],cwd=HERE))
        self.assertNotEqual(r.digest(self.d/'tile0.png'),r.digest(self.d/'tile9.png'))
        for focus in (False,True):
            with self.subTest(focus=focus):
                args=['focus'] if focus else []
                sheet=Path(self.node('compare.cjs',*args,self.d,'tile0.png','tile9.png'))
                key=r.read(self.d,sheet.name+'.json')
                names=[item['name']for item in key['key']]
                pick=str(names.index('tile0.png')+1)
                answer=self.node('compare.cjs','reveal',sheet,pick,'first impression preserved')
                if focus:
                    self.assertEqual(answer,str(sheet)+'.focus.png')
                    second=str(key['focus']['order'].index('tile0.png')+1)
                    answer=self.node('compare.cjs','confirm',sheet,second,'same nominal file')
                note=json.loads(answer)
                self.assertEqual(note['firstLook'],'first impression preserved')
                positions=sorted([names.index(n)+1 for n in ('tile0.png','tile9.png')])
                self.assertEqual(note['equalTiles'],[positions])
                if focus:
                    self.assertFalse(note['agrees'])
                    self.assertIn('equalTiles',note['second'])
                with self.assertRaisesRegex(ValueError,'展示像素完全相同'):
                    r.check_display(self.d,sheet.name,key,note,True)
                if not focus:
                    with self.assertRaisesRegex(ValueError,'展示像素完全相同'):
                        r.run(self.d,'pass','tile0.png','no false win',sheet=sheet.name)
                key['key'][0]['view']['rgb']='0'*64
                with self.assertRaisesRegex(ValueError,'展示像素与记录不符'):
                    r.check_display(self.d,sheet.name,key,note,True)

    def test_reveal_reports_the_selected_proof_only(self):
        global_settings=dict(chroma=.91)
        self.make('base',global_settings)
        self.make('local',global_settings,[dict(range=[10,35,76,125],balance=[8,0,0])])
        for requested in ['base.png','local.png','original','tie','reject']:
            sheet=Path(self.node('compare.cjs',self.d,'base.png','local.png'))
            keys=r.read(self.d,sheet.name+'.json')['key']
            choice=next((str(i+1)for i,x in enumerate(keys)if x['name']==requested),requested)
            result=json.loads(self.node('compare.cjs','reveal',sheet,choice,'first impression'))
            self.assertEqual(r.read(self.d,sheet.name+'.review.json'),result)
            receipt=result['selected']
            if requested in ('tie','reject'):
                self.assertIsNone(receipt)
            else:
                self.assertEqual(receipt['name'],requested)
                self.assertEqual(receipt['hash'],r.digest(self.d/requested))
                if requested=='original':
                    self.assertEqual(receipt['kind'],'original')
                else:
                    self.assertEqual(receipt['global'],global_settings)
                    self.assertEqual(len(receipt['layers']),int(requested=='local.png'))
                    if requested=='local.png':
                        self.assertGreater(receipt['layers'][0]['changedAtAdd'],0)
                        self.assertEqual(receipt['layers'][0]['reason'],'range test 0')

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
        first=r.read(self.d,sheet+'.review.json')
        self.put(sheet+'.review.json',{**first,'selected':{**first['selected'],'layers':[]}})
        with self.assertRaisesRegex(ValueError,'揭晓时'):
            step('pass','1',sheet=sheet)
        self.put(sheet+'.review.json',first)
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
