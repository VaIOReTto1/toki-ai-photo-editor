"""Printed after the final ballots. Preserve empty cells, every original loss and missing targets."""
from cards import STAMP,RM,KEYS,fmt,safe
from compare_reference import verify
from matched import distances
from diagnose import GROUPS,LABEL,ROOT,collect,lines,keyed,md
import json
FIRST=['M012','M102','M270','M039','M427','M439']
def pick(rows):
    out=[]
    for g in GROUPS:
        for sign in ['W','L']:
            seq=sorted(q['id'] for q in rows if q['group']==g and q['results'].get('reserve-QB')==sign)
            out.append([g,sign,seq[0] if seq else None])
    losses=sorted(q['id'] for q in rows if q['results'].get('reserve-QO')=='L')
    return out,losses

def link(q):
    return f"[{q['id']}](cases/{int(q['cell']):02d}.md#{q['id'].lower()})"
def read_notes(path,keys):
    d=json.loads((ROOT/path).read_text(encoding='utf-8'))
    assert set(d)==set(keys)
    for s in d.values():assert len(s)>15 and '\n' not in s
    return d
def render():
    rows=collect()+collect(True)
    check=verify(rows)
    book=keyed(rows)
    matched=keyed(lines('matched'))
    picks,lost=pick(rows)
    shortlist=[k for g,v,k in picks if k]
    ids=FIRST+shortlist
    loss=read_notes('second-losses.json',lost)
    pairs=read_notes('second-pairs.json',shortlist)
    reviews=read_notes('ref-review.json',[k for k in ids if check[k]['status']=='pass'])
    docs=['# 留出题和前六问复看','',
      '[选例约定](followup-plan.md)在留出复选和验收前写下。负例全部列出，示例以编号为准。文字为锁票后看图意见，未验证任何新配方。票数一律以[完整统计](confirmation-counts.md)为准。点题号可查完整参数、原先构思、加入与撤回一组参数的记录及两轮原话。','',
      '## 各来源最早的两种决定','',
      '每行按两名作者各自的目标框复核终稿。数值为修订稿减原流程稿。同框先在原片确定较亮、较暗像素，再算两组像素均值之差。正数为修订稿拉得更开。两列可以方向相反，均不替代审美判断。','']
    body=[]
    for g,sign,k in picks:
        won='修订' if sign=='W' else '原流程'
        if not k:
            body.append([LABEL[g],won,'空缺','—','—','无对应题'])
            continue
        q=book[k];d=distances(q,matched[k])
        body.append([LABEL[g],won,link(q),*(fmt(d[t,'base','目标间距']) for t in 'ab'),safe(pairs[k])])
    docs+=md(['来源','两轮选中','题','修订作者框','原作者框','复看结论和代价'],body)
    docs+=['## 留出中原片两轮都赢的题','',
           f'共 {len(lost)} 张。暗部与高光只列该项本身。保护明暗距为修订稿相对原片的变化。','']
    body=[]
    for k in lost:
        q=book[k];z=q['Q']
        p=q['params'][z]
        body.append([link(q),LABEL[q['group']],KEYS[z],p.get('暗部',0),p.get('高光',0),
                     fmt(q['delta'][z]['guardSpread']),safe(loss[k])])
    docs+=md(['题','来源','修订稿','暗部','高光','保护明暗距','看图和回退建议'],body)
    docs+=['## 参考稿解决了什么','',
           '先列首测六问，再列留出示例。两列亮度是整幅相对原片的平均变化量。参考不参与投票，S24 风格 0 不作为专业手工修图证据。','']
    body=[]
    for k in ids:
        q=book[k];r=check[k];flag=r['status']
        body.append([link(q),STAMP[q['group']],fmt(q['delta'][q['Q']]['shift']),
            fmt(r['all']['shift']) if flag=='pass' else '—',
            safe(reviews[k]) if flag=='pass' else RM[flag]])
    docs+=md(['题','参考','美图稿','参考稿','主要区别或暂缓原因'],body)
    return '\n'.join(docs)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--record',action='store_true')
    record=p.parse_args().record
    s=render()
    path=ROOT/'followup.md'
    if record and not path.exists():
        with path.open('x',encoding='utf-8') as f:f.write(s)
    assert s==path.read_text(encoding='utf-8')
    print('Verified fixed example IDs, reference exclusions and every reserve loss to original')
