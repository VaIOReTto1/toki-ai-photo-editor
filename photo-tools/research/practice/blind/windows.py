"""Supplemental manual alignment check for the original U regions. No voting input."""
from collections import Counter,defaultdict
import json,re
from audit import entries, obj, valid
from score import ROOT, read_tsv

TAGS='YMXQ'
ROLES='TRP'
BUCKETS=('clean','miss','mixedRisk','unsure','split')

def classify(a,b):
    assert a in TAGS and b in TAGS
    if a==b=='Y':
        return 'clean'
    if a==b=='X':
        return 'miss'
    if a in 'MX' and b in 'MX':
        return 'mixedRisk'
    if 'Q' in (a,b):
        return 'unsure'
    return 'split'

def group(data):
    def sums(codes):
        cnt=Counter(codes)
        return {'n':sum(cnt.values()),**{k:cnt[k]for k in BUCKETS}}
    allcodes=[x for s in data for x in s['codes']]
    paired=Counter(a+b for s in data for a,b in zip(*s['reviews'],strict=True))
    return dict(photos=len(data),regions=sums(allcodes),
         byRole={char:sums(s['codes'][i] for s in data)for i,char in enumerate(ROLES)},
         fullAgreement=sum(s['codes']==['clean']*3 for s in data),
         anyMiss=sum('miss'in s['codes'] for s in data),
         anyRisk=sum(any(x in ('miss','mixedRisk')for x in s['codes'])for s in data),
         matrix={a:{b:paired[a+b]for b in TAGS}for a in TAGS})

def report(root=ROOT):
    rows=entries(root)
    population={x['id']:x['group']for x in read_tsv(root/'inputs.tsv')}
    sheets=obj(root/'entries'/'windows-panels.json')
    log=read_tsv(root/'windows.tsv')
    assert len(log)==600 and len(sheets)==len({s['sha'] for s in sheets})==120
    paired=defaultdict(list)
    counts=Counter()
    for j,page in enumerate(sheets):
        a,b,c=1+j//60,1+(j//10)%6,1+j%10
        assert (page['phase'],page['part'],page['page'])==(a,b,c)
        assert len(page['ids'])==5 and valid(page['sha'])
        for offset,i in enumerate(page['ids']):
            v=log[5*j+offset]
            n=5*(c-1)+offset+1
            assert (a,b,n,i)==(int(v['phase']),int(v['part']),int(v['n']),v['id'])
            assert len(paired[i])==a-1
            counts[a,b,rows[i,'U']['cell']]+=1
            assert re.fullmatch('[YMXQ]{3}',v['TRP'])
            assert len(v['evidence'])>=25
            paired[i].append(v['TRP'])
    assert len(counts)==120 and set(counts.values())=={5}
    assert set(paired)==set(population) and len(paired)==300
    items=[]
    for i,reviews in sorted(paired.items()):
        assert len(reviews)==2
        codes=[classify(*v)for v in zip(*reviews,strict=True)]
        items.append(dict(id=i,reviews=reviews,codes=codes,group=population[i]))
    out={k:group([s for s in items if k=='all'or k==s['group']])
           for k in ['all','portrait','scene','mobile']}
    return out,items

def check(root=ROOT):
    stats,items=report(root)
    assert obj(root/'windows-report.json')==stats
    print('Checked',len(items),'photos, 900 regions, 1,800 independent region readings.')

if __name__=='__main__':
    check()
    import sys
    if "--check" not in sys.argv:
        print(json.dumps(report()[0],indent=2))
