"""Work with a single queued photo. Never log or persist the work reference."""
from pathlib import Path
import sys, os, hashlib, json, getpass, urllib.request as http, urllib.error, time, re
import review_photo, publisher
from review_photo import run, digest
os.umask(0o077)
url = os.environ.get('TOKI_SITE', '').rstrip('/') + '/api/work/'
class DirectOnly(http.HTTPRedirectHandler):
    def redirect_request(self,*a):return None
client=http.build_opener(DirectOnly())
def sha(data):return hashlib.sha256(data).hexdigest()
def call(op,body=b'1',extra=None,raw=False):
    if not re.fullmatch(r'https://[a-zA-Z0-9.-]+(?::[0-9]+)?/api/work/', url):
        raise SystemExit('Set TOKI_SITE to the HTTPS origin of your own deployment.')
    if isinstance(body,dict):body=json.dumps(body).encode()
    fields={**headers,**(extra or {})}
    for attempt in range(3):
        request=http.Request(url+op,data=body,headers={**fields,**publisher.authorize(key,op,fields,body)})
        try:
            with client.open(request,timeout=100) as r:
                data=r.read()
            return data if raw else json.loads(data)
        except urllib.error.HTTPError as e:
            if e.code<500 or attempt==2:raise
        except OSError:
            if attempt==2:raise
        time.sleep(2**attempt)
def checked(v,reason):
    if not v:raise ValueError(reason)
def main():
    global headers, key
    key=publisher.signing_key()
    op=sys.argv[1]
    checked(op in ('get','vision','review','post'),'action')
    auth=json.loads(getpass.getpass('Work: '))
    checked(all(re.fullmatch('[a-f0-9]{64}',auth[k]) for k in ('ref','owner')),'reference')
    headers={'X-Work-Ref':auth['ref'],'X-Work-Owner':auth['owner'],'Content-Type':'application/octet-stream','X-Film':'1'}
    record=call('claim')
    m=record['photo']
    g,uid=m['group'],m['id']
    checked(re.fullmatch(r'\d{4}-\d\d-\d\d\.\d\d',g) and re.fullmatch('[0-9a-f]{32}',uid),'id')
    # Keep a rework's fresh concept, candidates and review log separate. Preserve
    # the hour/id layout required by the six-hour local cleaner.
    revision=record['revision']
    m['source_id'],m['revision']=uid,revision
    local=uid if revision==1 else sha(f'{uid}:{revision}'.encode())[:32]
    m['id']=g+'-'+local
    d=review_photo.ROOT/g/m['id']
    d.mkdir(mode=0o700,parents=True,exist_ok=True)
    def active():checked(time.time()<m['expires'],'expired')
    active()
    if record['delivered'] and op!='post':
        print('staged only, resume with verified post',g,m['number'])
        return
    if op=='get':
        p=d/'original'
        if not p.exists() or digest(p)!=m['sha']:
            full=call('original',raw=True)
            checked(len(full)==m['size'] and sha(full)==m['sha'],'source mismatch')
            active()
            p.write_bytes(full)
        (d/'info.json').write_text(json.dumps(m))
        if not (d/'photo-plan.json').exists():run(d,'start')
        print('ready',g,m['number'],str(d),m['size'],m['expires'])
        return
    saved=json.loads((d/'info.json').read_text())
    checked(all(m[k]==saved[k] for k in ('id','group','sha','number','expires','size','source_id','revision')),'wrong photo')
    if op in ('vision','review'):
        run(d,'show')
        call(op,{'vision':digest(d/review_photo.VISION)})
        print(op,g,m['number'])
        return
    file=sys.argv[2]
    checked(re.fullmatch(r'[a-zA-Z0-9_-]+\.(png|jpg)',file),'file')
    review=run(d,'receipt',file)
    b=(d/file).read_bytes()
    q=json.loads((d/'pair.json').read_text())
    checked(review['result']==sha(b) and sha(b)==q['result'] and m['sha']==q['source'],'review')
    p=(d/'before.jpg').read_bytes()
    v=(d/'after.jpg').read_bytes()
    checked(q['before']==sha(p) and q['after']==sha(v),'preview mismatch')
    name='Film-'+str(m['number']).zfill(2)+Path(file).suffix
    active()
    if record['delivered']:
        checked(record['delivered']==review['result'],'staged file differs from reviewed file')
    state=call('begin',dict(name=name,size=len(b),sha=q['result'],review=review))
    call('before',p)
    call('after',v)
    while not state.get('done'):
        active()
        at=state['offset']
        part=b[at:at+8388608]
        checked(part,'empty part')
        state=call('part',part,{'X-Work-Sha':q['result'],'X-Work-Part':sha(part),'X-Work-Offset':str(at)})
        checked(state['offset']>at,'upload stalled')
    checked(call('file',raw=True)==b and call('view',raw=True)==v and call('reference',raw=True)==p,'readback')
    call('finish',{'sha':q['result']})
    print('verified',g,m['number'],len(b),q['result'][:12],flush=True)
if __name__=='__main__':main()
