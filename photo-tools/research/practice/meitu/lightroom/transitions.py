"""How proposals and anonymous selection contribute. Locked decisions only."""
from collections import Counter
from results import compute,records,ROOT,md,LABEL,GROUPS,write
from verify import save_or_check
from post import read_arm
def examine(inputs,trials):
    by={key:read_arm(key=='B')for key in 'QB'}
    pair={k:{u['id']:u for u in trials if u['pair']==k}for k in ('QB','SU','QM','QS','QO','BO')}
    allrecipes=Counter()
    labels=[];details={};joint=[]
    for arm,db in by.items():
        for q,a in db.items():
            auth,measure,choice,steps=a
            for k in 'MN':
                code=tuple(sorted((key,n)for row in steps[k]['logs']for key,n in row['settings'].items()))
                assert code
                allrecipes[code]+=1
        for key in ['全部']+GROUPS:
            c=Counter()
            for i,z in db.items():
                if key!='全部'and inputs[i]['group']!=key:continue
                auth,m,v,t=z
                c['asked']+=1
                c['same']+=int(v['repeat'])
                c['first'+v['S']]+=1;c['last'+v['Q']]+=1
                jointpick=not v['repeat'] and v['independent'][0]==v['independent'][1]!='T'
                c['review']+=int(jointpick)
                if v['S']!=v['Q']:
                    assert jointpick
                    c['replace']+=1
                    if v['S']=='O':c['fromOriginal']+=1
                    if v['Q']=='O':c['toOriginal']+=1
                    if arm=='Q':c['switch'+pair['QS'][i]['result']]+=1
            labels.append([arm,LABEL.get(key,key),c['asked'],*[c[f+z]for f in ['first','last']for z in 'MNO'],
                          c['review'],c['replace'],c['fromOriginal'],c['toOriginal']])
            details[arm+'/'+key]=dict(c)
    assert sum(allrecipes.values())==1200
    score=lambda t:1 if t=='W'else -1 if t=='L'else 0
    for left,right,tag in [(False,False,'双方未换'),(True,False,'仅新组换'),(False,True,'仅旧组换'),(True,True,'双方都换')]:
        ids=[i for i in inputs if all((by[k][i][2]['S']!=by[k][i][2]['Q'])==r for k,r in [('Q',left),('B',right)])]
        grades=lambda k:[pair[k][i]['result']for i in ids]
        o,n=grades('SU'),grades('QB')
        if not left and not right:assert o==n
        seq=[score(u)-score(v)for u,v in zip(n,o)]
        joint.append([tag,len(ids),o.count('W'),o.count('L'),n.count('W'),n.count('L'),sum(seq)])
    assert sum(r[1]for r in joint)==300
    h=details['Q/全部']
    assert h.get('replace',0)==sum(v for k,v in h.items()if k.startswith('switch'))
    return dict(distribution=labels,by=details,joint=joint,
        recipes=dict(n=sum(allrecipes.values()),distinct=len(allrecipes),largest=max(allrecipes.values())))

def save(record=False):
    tally,trials,source=compute()
    r=examine(source,trials)
    h=Counter(r['by']['Q/全部'])
    f=r['recipes']
    q=tally['descriptive']['QS']
    head=tally['primary']['QB']
    g=tally['descriptive']['SU']
    assert sum(z[-1]for z in r['joint'])==head['net']-g['net']
    assert h['switchW']==q['w']and h['switchL']==q['l']
    counts=['# 两稿、初选和复选分别做了什么','',
      f"两组在 300 张照片上交了 {f['n']:,} 份有实际改变的稿子。按非零字段和数值、忽略填写先后，有 {f['distinct']:,} 种组合，出现最多的一组共 {f['largest']} 次。即使数值不同，也不能仅据此认定判断足够细致。",'',
      'M 为作者优先想试的方案，N 为独立的另一种处理，O 为原片。Q 表示新组，B 表示旧组。两名复选者都明确选同一格且三格画面互异才有机会换。统计里的“有效共识”包含与初选相同的意见。','',
      *md(['流程','范围','张','初 M','初 N','初 O','终 M','终 N','终 O','有效共识','换稿','换出原片','换回原片'],r['distribution']),
      f"新组复选换稿 {h['replace']} 次，其中双轮确认胜过自己初选的 {q['w']} 次、输给自己初选的 {q['l']} 次，其余 {h['replace']-q['w']-q['l']} 次未分胜负。旧组没有单独安排终稿对自己初选的验收，不补算。",'',
      '## 双方初选相遇，到最终稿相遇','',
      *md(['发生的变化','张数','初选新胜','初选旧胜','终稿新胜','终稿旧胜','新组净胜变化'],r['joint']),
      '表内四类是试验后形成的分组，不是四场独立试验。两组在一张原片上各自写稿，评审也可能看见不同的竞争版本。表中净胜变化包含换稿和评审波动的共同影响，不能归因给单个操作。','']
    save_or_check(ROOT/'selection.json',r,record)
    write('selection.md','\n'.join(counts),record)
    return r
if __name__=='__main__':
    import sys
    assert sys.argv[1:]in ([],['--record'])
    print('Transitions verified',save('--record'in sys.argv)['recipes'])
