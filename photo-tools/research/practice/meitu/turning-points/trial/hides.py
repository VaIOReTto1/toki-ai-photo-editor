"""Mask one type of information in the preceding text exercise, keeping the original order."""
from pathlib import Path
import sys
from choices import digest, schedule, selected
from card import describe

SHOWN={'m':'x','n':'y','r':'x','t':'y'}
ARMS='abc'
PROMPTS={
    'action.md':'992f3935cbdb4e2d136dc506aacf48b0dda0f5cb508a4d2991d36af474c095b8',
    'aim.md':'52a73de0aa540322de2cbb067b0fdaa12511d6cf47eac4c8da9678b0600341ad',
    'masks.md':'e5f7551f377ae4818e9c094ac42554a9b2a2912abff5613008a3e8a4884f72c6'
}


def entry(work,k):
    out={}
    for arm in ARMS:
        name=work/f'{arm}{(k-1)//30+1:02d}.txt'
        cols=name.read_text(encoding='utf-8').splitlines()[(k-1)%30].split('|')
        assert len(cols)==8 and int(cols[0])==k
        warm=['偏冷','冷暖维持','偏暖'][1+int(cols[3])]
        colour=['偏淡','浓淡维持','偏浓'][1+int(cols[4])]
        y='，'.join('0'if not int(t)else f'{int(t):+d}'for t in cols[2].split(','))
        out[arm]=(cols[5],f'三段变化 {y}　{warm}　{colour}')
    return out


def options(work,k,side,original):
    if side not in SHOWN or not 1<=k<=300:raise ValueError('Mismatched task')
    order=schedule()[k][SHOWN[side]]
    col=int(side in 'rt')
    lead=''
    if col:
        values=[v.split('=')[1]for v in describe(original).split('~')[:3]]
        lead='原图三段起点 '+'，'.join(values)
    parts=entry(work,k)
    return lead,[parts[a][col] for a in order]


def decode(path):
    path=Path(path)
    side=path.stem[0]
    lot=int(path.stem[1:])
    assert side in SHOWN and 1<=lot<=10 and path.name==f'{side}{lot:02d}.txt'
    raw=path.read_bytes()
    lines=raw.decode('utf-8').splitlines()
    assert len(lines)==30
    order=schedule()
    out={}
    for k,v in enumerate(lines,1+30*(lot-1)):
        ident,pick,note=v.split('|')
        assert ident==str(k) and len(note.strip())>=3 and not (set(note)&set(';:；：'))
        out[k]=selected(pick,order[k][SHOWN[side]])
    return digest(raw),out


if __name__=='__main__':
    for p in sys.argv[1:]:
        h,d=decode(p)
        print(Path(p).name,h,len(d))
