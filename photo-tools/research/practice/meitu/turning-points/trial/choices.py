"""Paired, order-balanced preference checks. Reviewers read only anonymous proposals."""
from collections import Counter
from itertools import permutations
from pathlib import Path
from hashlib import sha256
import json

PAIR = 'xy'
ARMS = 'abc'
SETS = ('0','1','2','3','12','13','23','123')
POLICY = 'b1c5c656c657853d29cbe0a80b0c60149464c752e8f77853a2975c6f458fd672'


def digest(data):
    return sha256(data).hexdigest()


def schedule():
    # Rotate each triple to avoid the same slot position in the other view.
    # Each method appears exactly ten times at each position per reviewer per lot.
    orders = [''.join(s) for s in permutations(ARMS)]
    result = {}
    for b in range(10):
        slots = sorted(range(30*b+1,30*b+31),
                       key=lambda n:digest(('order-T2-'+str(n)).encode()))
        for i,k in enumerate(slots):
            original = orders[i%6]
            shift = 1+(i//6+b)%2
            result[k] = dict(x=original, y=original[shift:]+original[:shift])
            assert all(a!=b for a,b in zip(result[k]['x'],result[k]['y']))
        for side in PAIR:
            assert Counter(result[k][side] for k in slots) == {w:5 for w in orders}
    return result


def read(work,k):
    parts = {}
    for letter in ARMS:
        filename = work/f'{letter}{(k-1)//30+1:02d}.txt'
        entry = filename.read_text(encoding='utf-8').splitlines()[(k-1)%30].split('|')
        assert len(entry)==8 and int(entry[0])==k
        parts[letter] = [entry[i] for i in (1,5,6,7)]
    return parts


def options(work,k,side):
    if side not in PAIR or len(side)!=1 or not 1<=k<=300:
        raise ValueError('Invalid sheet')
    data=read(work,k)
    order=schedule()[k][side]
    return ['｜'.join(data[arm]) for arm in order]


def selected(value,order):
    if value not in SETS or sorted(order)!=list(ARMS):
        raise ValueError('Invalid entry or display order')
    if value=='0':
        return ()
    return tuple(sorted(order[int(digit)-1] for digit in value))


def decode(path,side,batch):
    if side not in PAIR or len(side)!=1 or not 1<=batch<=10:
        raise ValueError('Unknown batch')
    raw = Path(path).read_bytes()
    lines = raw.decode('utf-8').splitlines()
    assert len(lines)==30
    response = {}
    order = schedule()
    for k,row in enumerate(lines,1+(batch-1)*30):
        slot, choice, back, note = row.split('|')
        assert str(k)==slot and len(note.strip())>=5
        assert not set(note)&set(';:；：')
        response[k]=tuple(selected(v,order[k][side]) for v in (choice,back))
    return digest(raw),response


if __name__=='__main__':
    import sys
    for filename in sys.argv[1:]:
        stem=Path(filename).stem
        assert len(stem)==3
        sha,subset=decode(filename,stem[0],int(stem[1:]))
        print(stem,sha,len(subset))
