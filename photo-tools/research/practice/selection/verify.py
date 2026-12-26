"""Rebuild all decisions from text. No photos, credentials or network required."""
from collections import Counter,defaultdict
from pathlib import Path
from hashlib import sha256
import csv,json,re
import analysis

ROOT=Path(__file__).resolve().parent
IDS=[f'G{i+1:03d}'for i in range(600)]
LABELS='OAB'
ORDERS={'ABO','AOB','BAO','BOA','OAB','OBA'}

def digest(v):
    assert isinstance(v,str)and re.fullmatch('[0-9a-f]{64}',v),v
    return v

def lines(name):
    return [json.loads(r)for r in (ROOT/(name+'.jsonl')).read_text(encoding='utf8').splitlines()]

def unique(items,key):
    result={}
    for item in items:
        k=key(item)
        assert k not in result,k
        result[k]=item
    return result

def inputs():
    with (ROOT/'inputs.tsv').open(encoding='utf8')as f:
        data=list(csv.DictReader(f,delimiter='\t'))
    assert [r['id']for r in data]==IDS
    assert len({digest(r['pixels'])for r in data})==len({digest(r['grid'])for r in data})==600
    assert sha256(''.join(r['grid']+'\n' for r in data).encode()).hexdigest()=='9917f003d96dce34052afb4cdc6cf45422ca70433f8d5531c43459e198d58cbe'
    for i,r in enumerate(data):
        assert int(r['cell'])==1+i//24
        assert float(r['similarity'])<=.981
    assert Counter((r['cell'],r['group'])for r in data)==Counter({
        (str(i),g):8 for i in range(1,26)for g in ('portrait','scene','mobile')})
    assert len({r['sid'].split('_')[0]for r in data if r['group']=='portrait'})==200
    assert len({r['sid']for r in data})==600
    assert {int(r['draw'])for r in data}==set(range(1,601))
    pools={'portrait':{'PPR10K':200},'mobile':{'daylight':70,'indoor':70,'sunset/sunrise':54,'night':6},
           'scene':{'风光':22,'水景':22,'天气':22,'城市':28,'建筑':24,'植物':22,'动物':20,'静物':20,'室内':20}}
    assert Counter((r['group'],r['pool'])for r in data)=={(g,p):n for g,z in pools.items()for p,n in z.items()}
    return unique(data,lambda r:r['id'])

class Boards:
    def __init__(self,name):
        self.pages=unique(lines('boards/'+name),lambda r:(r['team'],r['step']))
        self.rows={}
        self.seen=defaultdict(set)
        for (team,s),page in self.pages.items():
            digest(page['sha'])
            stage,idx=s[0],int(s[1:])
            ids=page['ids']
            assert 0<len(ids)<=6 and len(set(ids))==len(ids)==len(page['proof'])
            width=len(page['proof'][0])
            assert width in (1,2,3)
            solo=width==1
            size,span=(330,3)if solo else(268,2)
            assert page['width']==span*((size+3)*width+12)
            assert page['height']==((len(ids)+span-1)//span)*(size+25)
            for j,(ident,strip) in enumerate(zip(ids,page['proof']),1):
                assert len(strip)==width and ident not in self.seen[team,stage]
                self.seen[team,stage].add(ident)
                row=(team,stage,ident)
                self.rows[row]=(idx,j,strip)
                for q in strip:
                    digest(q['pixels']);digest(q['tile'])
                    assert q['title']=='--'or q['title'].split()[0]==f'{j:02d}'
            if idx>1:assert len(self.pages[(team,stage+str(idx-1))]['ids'])==6
    def pop(self,team,s,ident,page,line):
        p,j,strip=self.rows.pop((team,s,ident))
        assert (page,line)==(p,j)
        return strip
    def finish(self):
        assert len(self.rows)==0

def recipe(opt,source,count,width,height):
    assert len(opt['recipe']['layers'])==count
    assert len(opt['steps'])==count+1
    assert opt['code'].strip()and opt['reason'].strip()
    last=source
    for i,step in enumerate(opt['steps']):
        assert i==step['index']and step['input']==last
        now=digest(step['pixels'])
        delta=step['impact']
        n=delta['changed']
        assert (now==last)==(n==0)
        assert 0<=n<=width*height
        assert abs(100*n/(width*height)-delta['percent'])<.00051
        assert 0<=delta['lighter']+delta['darker']<=n
        last=now
    assert last==opt['pixels']
    return last

def vote(q,letters,minlen=15):
    assert q['at']in set(letters)and q['conf'] in {'高','中','低'}
    assert len(q['reason'].strip())>=minlen

def cards(views,s,labels,d):
    assert len(views)==len(s)==len(labels)
    for c,tag,symbol in zip(views,s,labels):
        assert c['title'].strip().split()[-1]==symbol
        assert (c['pixels'],c['tile'])==d[tag]

def author(data,limit=25):
    b=Boards('authors')
    allrows={}
    assert len(b.pages)==12*limit
    for i in range(1,limit+1):
        rows=lines(f'authors/{i:02d}')
        assert [r['id']for r in rows]==IDS[(i-1)*24:i*24]
        team=f'a{i:02d}'
        for n,r in enumerate(rows):
            ident=r['id']
            assert r['source']==data[ident]['pixels']
            assert len(r['regions'])==3 and len(r['intent'].strip())>=18
            for x,y,w,h in r['regions']:assert 0<=x<w<=100 and 0<=y<h<=100
            assert r['first']in {'AB','BA'}
            assert set(r['options'])==set(r['tiles'])==set(LABELS)
            view=b.pop(team,'g',ident,n//6+1,n%6+1)
            assert len(view)==1 and view[0]['pixels']==r['source']
            assert r['options']['O']['pixels']==r['source']
            assert r['options']['O']['code']=='0 0 0 0 0'
            for j,label in enumerate(r['first'],1):
                assert r['options'][label]['reason']==f'方向{j}'
            photos={k:(recipe(o,r['source'],0,r['width'],r['height']),digest(r['tiles'][k]))
                    for k,o in r['options'].items()}
            assert len(set(v[0]for v in photos.values()))==3
            p,h=r['initial'],r['self']
            vote(p,LABELS);vote(h,'XYZT')
            assert p['order']=='OAB' and h['order']in {'ABO','BOA'}
            assert (p['page'],p['line'])==(n//6+1,n%6+1)
            for s,entry,labs in [('p',p,LABELS),('h',h,'XYZ')]:
                cards(b.pop(team,s,ident,entry['page'],entry['line']),entry['order'],labs,photos)
            allrows[ident]=r
    b.finish()
    return allrows

def picture(r):
    return {k:(o['pixels'],r['tiles'][k])for k,o in r['options'].items()}

def position(q):
    return 'T'if q['at']=='T'else q['order']['XYZ'.index(q['at'])]

def readers(prefix,data,a):
    assert prefix in ('c','r')
    q=lines('votes/'+prefix)
    assert len(q)==1200
    b=Boards(prefix)
    assert len(b.pages)==200
    seen=unique(q,lambda z:(z['id'],z['round']))
    orders=Counter()
    cohorts=Counter()
    grouped={}
    for ident in a:
        x,y=[seen[ident,n]for n in (1,2)]
        for row in [x,y]:
            team=row['team']
            assert re.fullmatch(prefix+'[0-9]{2}',team)
            assert (row['round']-1)*10<int(team[1:])<=row['round']*10
            assert row['order']in ORDERS
            cards(b.pop(team,'v',ident,row['page'],row['line']),row['order'],'XYZ',picture(a[ident]))
            orders[row['round'],row['order']]+=1
            cohorts[team,data[ident]['group']]+=1
            if prefix=='c':vote(row,'XYZT')
            else:
                assert re.fullmatch('[XYZ]([>=][XYZ]){2}',row['at'])
                assert set(row['at'][::2])==set('XYZ')
                vote(row,[row['at']])
        assert (x['page'],x['line'])!=(y['page'],y['line'])
        if prefix=='c':assert all(u!=v for u,v in zip(x['order'],y['order']))
        else:assert y['order']==x['order'][::-1]
        grouped[ident]=[x,y]
    assert len(orders)==12 and set(orders.values())=={100}
    assert len(cohorts)==60 and set(cohorts.values())=={20}
    b.finish()
    return grouped

def choose(a,c):
    result={}
    for ident,r in a.items():
        p=r['initial']['at']
        h=position(r['self'])
        x,y=map(position,c[ident])
        duplicate=len(set(r['tiles'].values()))!=3
        result[ident]=dict(id=ident,P=p,H=p if duplicate or h=='T' else h,
                           D=p if duplicate or x!=y or x=='T' else x,duplicate=duplicate)
    assert list(result.values())==lines('choices')
    return result


def local(a,s):
    records=lines('local')
    rows=unique(records,lambda q:(q['id'],q['base']))
    expected={(i,k)for i,v in s.items()for k in [v['P'],v['H'],v['D']]}
    assert set(rows)==expected
    b=Boards('local')
    counts=Counter(v['team']for v in rows.values())
    assert len(counts)==(len(rows)+23)//24 and max(counts.values())<=24
    assert max(counts.values())-min(counts.values())<=1
    finals={}
    for (i,k),r in rows.items():
        t=r['team']
        assert re.fullmatch(r'l\d\d',t)
        assert len(r['reason'].strip())>=14 and len(r['note'].strip())>=11
        before=a[i]['options'][k]
        px,view=picture(a[i])[k]
        single,pair=[b.pop(t,stage,i,r['page'],r['line'])for stage in ('l','s')]
        assert len(single)==1 and len(pair)==3
        assert single[0]['pixels']==px==pair[0]['pixels']
        assert pair[0]['tile']==view
        assert pair[0]['title'].strip().split()[-1]=='B'
        assert r['pick']in ('L','B')
        if r['code']=='-':
            assert r['pick']=='B'and 'attempt'not in r and 'changes'not in r
            assert pair[1]['title']==pair[2]['title']=='--'
        else:
            v=r['attempt']
            assert v['reason']==r['reason']and v['code']==before['code']+' '+r['code']
            assert v['recipe']['global']==before['recipe']['global']
            assert v['steps'][0]==before['steps'][0]
            assert v['steps'][1]['input']==px
            assert pair[1]['pixels']==recipe(v,a[i]['source'],1,a[i]['width'],a[i]['height'])
            assert pair[1]['title'].strip().split()[-1]=='L'
            assert pair[2]['title'].strip().split()[-1]=='Change'
            changed=r['changes']['changed']
            assert v['steps'][1]['impact']['changed']==changed
            if r['pick']=='L':
                assert changed>0 and pair[1]['tile']!=view
        z=pair[int(r['pick']=='L')]
        assert z['pixels']==r['pixels']
        finals[i,k]=z['pixels'],z['tile']
    b.finish()
    return rows,finals

def make_trials(a,s,finals):
    result,tickets=[],{}
    for stage,letter in [('base','u'),('final','f')]:
        n=0
        for cell,i in enumerate(a):
            p=s[i]['P']
            view=lambda k:picture(a[i])[k]if stage=='base'else finals[i,k]
            xp,xt=view(p)
            issued={}
            for mode in ['H','D']:
                alt=s[i][mode]
                yp,yt=view(alt)
                same=xp==yp
                if same:assert xt==yt
                display=not same and xt==yt
                ticket=None
                if not same and not display:
                    if yt not in issued:
                        n+=1
                        key=f'{letter}{n:04d}'
                        issued[yt]=key
                        tickets[key]=dict(id=i,kind=stage,initial=p,alternative=alt,images={p:(xp,xt),alt:(yp,yt)})
                    ticket=issued[yt]
                result.append(dict(stage=stage,mode=mode,id=i,cell=cell//24+1,
                                   initial=p,selected=alt,same=same,display=display,ticket=ticket))
    assert lines('trials')==result
    return result,tickets

def assignment(tickets):
    teams=unique(lines('assignment'),lambda q:q['team'])
    requests={}
    totals=Counter()
    for name,d in teams.items():
        stage,round_,rows=d['kind'],d['round'],d['rows']
        assert re.fullmatch(r'[uf][0-9]{2}',name)
        assert name[0]==dict(base='u',final='f')[stage]and round_ in (1,2)
        assert 0<len(rows)<=42 and len({r['id']for r in rows})==len(rows)
        for j,q in enumerate(rows):
            ticket=q['ticket']
            item=tickets[ticket]
            assert q['id']==item['id']and stage==item['kind']
            assert len(q['order'])==2 and set(q['order'])==set(item['images'])
            assert (ticket,round_)not in requests
            record=dict(team=name,round=round_,page=j//6+1,line=j%6+1,**q)
            requests[ticket,round_]=record
            if round_==1:totals[stage]+=1 if q['order'][0]==item['initial']else -1
    assert set(requests)=={(k,z)for k in tickets for z in (1,2)}
    assert all(abs(v)<=1 for v in totals.values())
    for k in tickets:
        x,y=[requests[k,z]for z in (1,2)]
        assert x['order']==y['order'][::-1]and x['line']!=y['line']and x['team']!=y['team']
    return requests

def decisions(tickets,requests):
    votes={}
    for prefix in ('u','f'):
        b=Boards(prefix)
        for row in lines('votes/'+prefix):
            ticket=row['ticket']
            assert ticket[0]==prefix
            i=row['id']
            item=tickets[ticket]
            vote(row,'ABTR')
            answer={k:row[k]for k in ('at','conf','reason')}
            key=ticket,row['round']
            assert row=={**requests[key],**answer}
            assert key not in votes
            strip=b.pop(row['team'],'v',i,row['page'],row['line'])
            cards(strip,row['order'],'AB',item['images'])
            raw=row['at']
            mapped=raw if raw in 'TR'else ('L'if row['order']['AB'.index(raw)]==item['initial']else 'W')
            votes[key]={**row,'mapped':mapped}
        b.finish()
    assert set(votes)==set(requests)
    return votes

def results(ts,votes):
    rows=[]
    for trial in ts:
        ticket=trial['ticket']
        values=[votes[ticket,r]['mapped']for r in [1,2]]if ticket else[]
        q=dict(**trial,votes=values)
        rows.append(dict(**q,outcome=analysis.result(q)))
    return rows,analysis.primary(rows)

def load(through='full'):
    d={'data':inputs()}
    d['authors']=a=author(d['data'])
    if through=='authors':return d
    d['choose']=c=readers('c',d['data'],a)
    d['choices']=s=choose(a,c)
    if through=='choose':return d
    d['local'],d['finals']=local(a,s)
    if through=='local':return d
    d['trials'],d['tickets']=make_trials(a,s,d['finals'])
    d['requests']=assignment(d['tickets'])
    if through=='assignment':return d
    d['votes']=decisions(d['tickets'],d['requests'])
    d['rows'],d['primary']=results(d['trials'],d['votes'])
    if through=='main':return d
    d['rank']=readers('r',d['data'],a)
    return d

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('--through',choices=['authors','choose','local','assignment','main','full'],default='full')
    args=ap.parse_args()
    d=load(args.through)
    print('Verified records', {k:len(z)for k,z in d.items()})
    if 'primary'in d:
        report=json.loads((ROOT/'results.json').read_text())
        assert d['primary']==report
        assert d['rows']==lines('outcomes')
        print('Four pre-registered tests match the sealed votes')
