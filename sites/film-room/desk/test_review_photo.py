"""Offline workflow tests using deterministic colour blocks. No source photographs."""
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import review_photo as r

import subprocess
from functools import lru_cache
@lru_cache
def fixture(case):
    return subprocess.check_output(['node','fixture.cjs',case],cwd=Path(__file__).resolve().parent)

GOALS=['视线预期','色彩预期','保护对象']
MATCH=['视线复核','色彩复核','保护复核']

class FinalistCheck(unittest.TestCase):
    def test_unselected_phone_finalist_needs_the_exact_global(self):
        def log(phase,**kw):
            return dict(external=dict(workflow='phone-v1',phase=phase,**kw))
        def detail(name,hash_):
            return log('local',steps=[dict(parameters=dict(basis=dict(base=name,baseHash=hash_))),{}])
        focus=dict(order=['a','original','b'],baselines={'a':'ga','b':'gb'})
        proofs={'a':detail('ga','h1'),'b':detail('gb','h2'),'ga':log('global',result='h1')}
        with self.assertRaisesRegex(ValueError,'对应的手机全局底稿'):
            r.verify_finalist_bases(focus,proofs)
        proofs['gb']=log('global',result='changed')
        with self.assertRaisesRegex(ValueError,'对应的手机全局底稿'):
            r.verify_finalist_bases(focus,proofs)
        proofs['gb']=log('global',result='h2')
        r.verify_finalist_bases(focus,proofs)
        focus['baselines']['b']='ga'
        with self.assertRaisesRegex(ValueError,'底稿配对'):
            r.verify_finalist_bases(focus,proofs)
        proofs['b']=detail('original','o')
        r.verify_finalist_bases({'order':focus['order']},proofs)


class ReviewTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.enterContext(patch.object(r,'ROOT',root))
        self.d=root/'test'/'photo1'
        self.d.mkdir(parents=True)
        self.original=self.d/'original'
        self.original.write_bytes(fixture('original'))
        self.out=self.d/'release.jpg'
        self.meta=dict(group='test',number=1,id='photo1',sha=r.digest(self.original),
                       size=self.original.stat().st_size,expires=time.time()+360)
        self.write('info.json',self.meta)
        r.run(self.d,'start')
        self.sheet='compare-01.png'

    def write(self,name,data):
        (self.d/name).write_text(json.dumps(data))

    def fill(self,value='test'):
        p=r.read(self.d,r.PLAN)
        p['decisions']={k:k+('observed' if i<2 else value) for i,k in enumerate(r.FIELDS)}
        p['baseline']='none'
        p['trial']=dict(mode='direct',counter='保留原有暗面',regions={
            'target':dict(label='衣领',rect=[.1,.1,.4,.4]),
            'reference':dict(label='窗',rect=[.5,.1,.9,.5]),
            'protect':dict(label='手',rect=[.2,.6,.8,.9])})
        self.write(r.PLAN,p)

    def prepare(self):
        self.fill()
        r.run(self.d,'vision',goals=GOALS)
        for src,target in [('result',self.out.name),('alternative','bold.jpg'),('original',self.sheet),
                           ('original','before.jpg'),('result','after.jpg')]:
            (self.d/target).write_bytes(fixture(src))
        for n in ('bold.jpg',self.out.name):
            self.write(n+'.steps.json',dict(version=1,source=self.meta['sha'],result=r.digest(self.d/n),
                tool='Synthetic image fixture',toolVersion='1.0',
                steps=[dict(n=1,action='channel test',area='all',reason='measure response',
                            parameters={'offset':10 if n==self.out.name else -10},decision='keep'),
                       dict(n=2,action='export',area='all',reason='fixture type',
                            parameters={'format':'JPEG'},decision='keep')]))
        names=['bold.jpg','original',self.out.name]
        self.write(self.sheet+'.json',dict(sha=r.digest(self.d/self.sheet),
            key=[dict(name=n,hash=r.digest(self.d/n)) for n in names]))
        self.write(self.sheet+'.review.json',dict(pick=3,firstLook='test selection',leftToRight=names))
        self.write('pair.json',dict(source=self.meta['sha'],result=r.digest(self.out),
               before=r.digest(self.d/'before.jpg'),after=r.digest(self.d/'after.jpg'),
               encoding=dict(format='jpeg',version=1,profile='srgb',quality=93,subsampling='4:4:4',
                             size=r.image_info(self.d/'before.jpg')['pixels'],
                             bytes=[(self.d/f).stat().st_size for f in ('before.jpg','after.jpg')])))

    def stage(self,action='check',note=None,**kw):
        return r.run(self.d,action,self.out.name,note,**kw)

    def advance(self,n):
        if n in (3,4):
            self.stage('inspect')
        return self.stage('pass',str(n),sheet=self.sheet,match=MATCH,risk='risk '+str(n))

    def test_external_parameters_bound_to_review(self):
        self.prepare()
        name=self.out.name+'.steps.json'
        record=r.read(self.d,name)
        step=record['steps'][0]
        step['parameters']={}
        self.write(name,record)
        with self.assertRaisesRegex(ValueError,'参数'):self.advance(1)
        step['parameters']={'offset':10}
        self.write(name,record)
        self.advance(1)
        step['parameters']={'offset':12}
        self.write(name,record)
        with self.assertRaisesRegex(ValueError,'对照记录'):self.advance(2)

    def test_read_before_proof(self):
        with self.assertRaisesRegex(ValueError,'先看本张原片'):
            r.run(self.d,'vision',goals=GOALS)
        self.prepare()
        self.assertIn('observed',r.run(self.d,'show'))
        p=r.read(self.d,r.PLAN)
        p['decisions'][r.FIELDS[0]]='changed after the edit'
        self.write(r.PLAN,p)
        with self.assertRaisesRegex(ValueError,'修前观察已变化'):self.advance(1)

    def test_different_photo_same_analysis(self):
        self.prepare()
        other=self.d.parent/'photo2'
        other.mkdir()
        f=other/'original'
        f.write_bytes(fixture('alternative'))
        info={**self.meta,'id':'photo2','number':2,'sha':r.digest(f),'size':f.stat().st_size}
        (other/'info.json').write_text(json.dumps(info))
        r.run(other,'start')
        p=r.read(other,r.PLAN)
        p['decisions']=r.read(self.d,r.PLAN)['decisions']
        p['trial']=r.read(self.d,r.PLAN)['trial']
        p['decisions'][r.FIELDS[0]]+='  '
        (other/r.PLAN).write_text(json.dumps(p))
        with self.assertRaisesRegex(ValueError,'完全相同'):
            r.run(other,'vision',goals=GOALS)
        p['decisions'][r.FIELDS[1]]='different location and light'
        (other/r.PLAN).write_text(json.dumps(p))
        r.run(other,'vision',goals=GOALS)

    def test_one_targeted_proof_still_requires_five_reviews(self):
        self.prepare()
        key=r.read(self.d,self.sheet+'.json')
        key['key']=key['key'][1:]
        self.write(self.sheet+'.json',key)
        self.write(self.sheet+'.review.json',dict(pick=2,firstLook='test choice',leftToRight=['original',self.out.name]))
        for n in range(1,6):
            with self.assertRaisesRegex(ValueError,'未完成'):self.stage()
            prompt=self.advance(n)
            if n==4:self.assertIn('observed',prompt)
        self.assertEqual(len(self.stage('receipt')['rounds']),5)

    def test_five(self):
        with self.assertRaisesRegex(ValueError,'修前构思'):self.advance(1)
        self.prepare()
        with self.assertRaisesRegex(ValueError,'锁定'):r.run(self.d,'vision',goals=GOALS)
        with self.assertRaisesRegex(ValueError,'换序'):self.stage('pass','1')
        for n in range(1,6):
            with self.assertRaisesRegex(ValueError,'未完成'):self.stage()
            with self.assertRaisesRegex(ValueError,'未完成'):self.stage('receipt')
            if n==5:
                with self.assertRaisesRegex(ValueError,'三项'):self.stage('pass','5')
                with self.assertRaisesRegex(ValueError,'照抄'):self.stage('pass','5',match=GOALS)
            text=self.advance(n)
            if n==4:self.assertIn(GOALS[0],text)
            with self.assertRaises(ValueError):self.advance(n)
        self.assertIn(r.digest(self.out),self.stage())
        self.assertEqual(len(self.stage('receipt')['rounds']),5)
        self.fill('new')
        with self.assertRaisesRegex(ValueError,'0/5'):self.stage()

    def test_return_and_revision(self):
        self.prepare()
        self.advance(1)
        self.stage('return','需返修')
        with self.assertRaisesRegex(ValueError,'退回'):self.advance(2)
        self.out.write_bytes(fixture('alternative'))
        with self.assertRaisesRegex(ValueError,'0/5'):self.stage()
        self.out.write_bytes(self.original.read_bytes())
        with self.assertRaisesRegex(ValueError,'0/5'):self.stage()

    def test_different_file_after_fifth(self):
        self.prepare()
        for n in range(1,6):self.advance(n)
        self.out.write_bytes(fixture('alternative'))
        with self.assertRaisesRegex(ValueError,'0/5'):self.stage('receipt')

    def test_review_inputs(self):
        self.prepare()
        for n in range(1,6):self.advance(n)
        (self.d/'after.jpg').write_bytes(self.original.read_bytes())
        with self.assertRaisesRegex(ValueError,'网页'):self.stage('receipt')
        self.write(self.sheet+'.review.json',dict(firstLook='',leftToRight=[]))
        with self.assertRaisesRegex(ValueError,'对照'):self.stage('receipt')

    def test_return_early_still_needs_a_real_valid_decision_to_advance(self):
        self.fill()
        plan=r.read(self.d,r.PLAN)
        for field in r.FIELDS[2:]:
            plan['decisions'][field]=''
        self.write(r.PLAN,plan)
        r.run(self.d,'vision',goals=GOALS)
        with self.assertRaisesRegex(ValueError,'待补充'):
            r.run(self.d,'pass','original','no winner',sheet=self.sheet)
        with self.assertRaisesRegex(ValueError,'过期'),patch.object(time,'time',return_value=self.meta['expires']):
            r.run(self.d,'return','original','no winner')
        r.run(self.d,'return','original','none of the drafts improves the scene')
        record=json.loads(next(self.d.glob('review-*.json')).read_text())
        self.assertEqual(record['rounds'][0]['rejectedFile'],'original')
        self.assertEqual(len(record['rounds'][0]['incomplete']),len(r.FIELDS)-2)
        self.assertEqual(record['rounds'][0]['decision'],'return')
        r.run(self.d,'rethink','original','background brighter, gaze no clearer',goals=['a','b','c'])
        with self.assertRaisesRegex(ValueError,'待补充'):
            r.run(self.d,'receipt','original')

    def test_bad_size_can_be_rejected_but_never_delivered(self):
        self.prepare()
        for case,reason in [('tiny','80%'),('wrongsize','尺寸')]:
            name=case+'.png'
            (self.d/name).write_bytes(fixture(case))
            r.run(self.d,'return',name,'test '+reason)
            with self.assertRaisesRegex(ValueError,reason):
                r.run(self.d,'receipt',name)
        rows=[json.loads(p.read_text())['rounds'][0] for p in self.d.glob('review-*.json')]
        self.assertEqual(len(rows),2)
        for v in rows:
            self.assertTrue(any(v['note'][5:] in issue for issue in v['incomplete']))
        r.run(self.d,'rethink','wrongsize.png','wrong direction',goals=['a','b','c'])
        with self.assertRaisesRegex(ValueError,'尺寸'):
            r.run(self.d,'pass','wrongsize.png','test')

    def test_size_and_expiry(self):
        self.prepare()
        for case,reason in [('tiny','80%'),('wrongsize','尺寸')]:
            self.out.write_bytes(fixture(case))
            with self.assertRaisesRegex(ValueError,reason):self.stage()
        with patch.object(time,'time',return_value=self.meta['expires']):
            with self.assertRaisesRegex(ValueError,'过期'):self.stage()

    def test_blind_choice(self):
        self.prepare()
        path=self.sheet+'.review.json'
        for pick in (1,2,'tie','reject',None):
            self.write(path,dict(r.read(self.d,path),pick=pick))
            with self.assertRaisesRegex(ValueError,'首选'): self.advance(1)

    def test_fork_and_local(self):
        self.prepare()
        p=r.read(self.d,r.PLAN)
        p['baseline']='missing.png'
        self.write(r.PLAN,p)
        with self.assertRaisesRegex(ValueError,'整体稿'):self.advance(1)
        p['baseline']='bold.jpg'
        self.write(r.PLAN,p)
        self.advance(1)
        with self.assertRaisesRegex(ValueError,'risk'):self.stage('pass','two')
        self.advance(2)
        with self.assertRaisesRegex(ValueError,'inspect'):self.stage('pass','three',risk='texture')
        rep=json.loads(self.stage('inspect'))
        self.assertIn('withoutLocal',rep)
        self.advance(3)
        self.advance(4)
        self.advance(5)
        report=next(self.d.glob('evidence-*-3.json'))
        self.write(report.name,dict(r.read(self.d,report.name),results={}))
        with self.assertRaisesRegex(ValueError,'检测记录'): self.stage('receipt')

    def test_cannot_change_regions(self):
        self.prepare()
        p=r.read(self.d,r.PLAN)
        p['trial']['regions']['target']['rect'][0]=.2
        self.write(r.PLAN,p)
        with self.assertRaisesRegex(ValueError,'取样区'):self.advance(1)

    def test_wrong_photo(self):
        self.prepare()
        self.meta['number']=2
        self.write('info.json',self.meta)
        with self.assertRaisesRegex(ValueError,'记录与原片'):self.stage()
        self.original.write_bytes(self.out.read_bytes())
        with self.assertRaisesRegex(ValueError,'批次或原片'):self.stage()

if __name__=='__main__':unittest.main()
