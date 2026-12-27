"""Compare exactly the same authored regions. Requires the completed reserve ballots."""
from diagnose import ROOT,LABEL,GROUPS,lines,collect,md,median
PROFILES=('base','mild','strong')
ROLES={'a':'修订作者','b':'原作者'}
METRICS=[('目标亮度',0,0),('目标间距',0,1),('保护亮度',2,0),('保护间距',2,1),('保护色彩跨度',2,3)]
def chosen(q,p):
    if q['Q']=='O':return q['ev']['source'],q['choice']['key']['O']['pixels']
    s=q['ev'][q['Q']][p]
    return s['areas'],s['pixels']
def distances(q,r):
    assert q['id']==r['id']
    v={}
    for p in PROFILES:
        aa,aid=chosen(q,p)
        bb,bid=chosen(q['control'],p)
        ab,ba=r[p]['QonB'],r[p]['BonQ']
        if aid==bid:
            assert aa==ba and ab==bb
        for arm,a,b in [('a',aa,ba),('b',ab,bb)]:
            assert len(a)==len(b)==3
            for name,i,j in METRICS:
                x,y=a[i][j],b[i][j]
                assert (x is None)==(y is None)
                v[arm,p,name]=None if x is None else round(x-y,3)
    return v
def direction(vals):
    if any(x is None for x in vals):return 4
    if min(vals)>0:return 0
    if max(vals)<0:return 1
    if min(vals)==max(vals)==0:return 2
    return 3
def make_table():
    photos=collect(True)
    extra=lines('matched')
    assert len(extra)==len(photos)==300
    data=[(q,distances(q,v)) for q,v in zip(photos,extra)]
    def by(label):
        if label in GROUPS:return [(q,v) for q,v in data if q['group']==label]
        if label=='全部':return data
        return [(q,v) for q,v in data if {'W':'一致选修订','L':'一致选原方法'}.get(q['results']['reserve-QB'],'其余')==label]
    docs=['# 两套区域下的成对测量','',
          '[预先说明](same-window-plan.md)限定本表只解释修改，不参与选稿或评分。每个框都是作者选中的矩形，不能当作像素级选区。每张有两套框，每个版本都在同一套框中读数。每个格子内先逐张做修订版减原方法，再取中位数，均为 8 位编码单位。间距用原片偏暗和偏亮两组像素的平均亮度差，色彩跨度用每个像素三通道最大与最小之差的区域平均。原片入选时用原始值。','',
          '## 同一批原片，两份独立的位置记录','',
          '全部 300 张分来源、分最终验收结果各列一次。两位作者选的目标可以不同。同一行的两版使用相同的框。无间距的框不计该列，末两列为相应缺失数。这个表使用 base。','']
    rows=[]
    for g in ['全部',*GROUPS,'一致选修订','一致选原方法','其余']:
        s=by(g)
        for arm,label in ROLES.items():
            med=[];na=[]
            for name,i,j in METRICS:
                vals=[x[arm,'base',name] for _,x in s if x[arm,'base',name] is not None]
                med.append(f'{median(vals):+.2f}' if vals else '—')
                if j==1:na.append(len(s)-len(vals))
                else:assert len(vals)==len(s)
            rows.append([LABEL.get(g,g),label,len(s),*med,*na])
    docs+=md(['题组','用谁的框','张',*(x[0] for x in METRICS),'目标缺','保护缺'],rows)
    docs+=['## 强弱假设变化时的方向','',
       '三次全正或全负才记为方向一致，零表示在存档精度下相同。其他包括符号变化、部分为零。每行加上缺失的分母均为 300。符号不代表改善。','']
    rows=[]
    for arm,label in ROLES.items():
        for name,_,_ in METRICS:
            bins=[0]*5
            for _,x in data:
                bins[direction([x[arm,p,name] for p in PROFILES])]+=1
            assert sum(bins)==300
            rows.append([label,name,*bins])
    docs+=md(['用谁的框','指标','均正','均负','均零','其他','缺失'],rows)
    return '\n'.join(docs)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--record',action='store_true')
    record=p.parse_args().record
    path=ROOT/'matched.md'
    text=make_table()
    if record and not path.exists():
        with path.open('x',encoding='utf-8') as f:f.write(text)
    assert text==path.read_text(encoding='utf-8')
    print('Checked both region definitions for 300 matched pairs')
