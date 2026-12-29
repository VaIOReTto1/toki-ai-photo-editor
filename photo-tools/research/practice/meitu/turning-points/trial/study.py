"""Original-only roster and proposal validation for the three-arm replication."""
import json
import sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'fieldtest'))
import records as r
import score as s

FIXED = {
    'register.json':'5571bf9fa714374166f34156ca8dba39c9201cf7116019ea10ef84e59ca03587',
    'reserve.json':'5380e89727f59da1656c16dc1544b73719c52634a7c5d97a22e12b6355bdbd9e',
    'plan.md':'2cb9981bdbd2641da19d41cd631f46c9357c5947a218e40226e02e997d7d7930',
    'arms.md':'390c63f52fd5f987276ffdc3cd5a1b804448df6186154ea3e139ae091b1e2951',
    'card.py':'cefbeab70fd95634ee465a092f5d3440fc37186186c09aa87eea4451df153233',
    'task.md':r.DIGESTS['task.md'],
    'only-a.md':'bc7cdbfcf68f14920a729e6d7c5a945874c706f8aebbd5a680cd9433c126ee4c',
    'only-b.md':'0a8ee5d3e8e9af356349d435459b667ae7d3bfc131183d69e5d70139442a8204',
    'only-c.md':'afe78b77f48cf5bce381f10791dd9fb1981d238998494e223cfddbf7a018b334',
}
ARMS = 'abc'


def verified(path):
    data = path.read_bytes()
    if r.sha(data) != FIXED[path.name]:
        raise ValueError('Changed file ' + path.name)
    return data


def roster(work):
    for home, files in ((HERE, ('plan.md','arms.md','card.py')),
                        (work, ('task.md','only-a.md','only-b.md','only-c.md','card.py'))):
        for name in files:
            verified(home/name)
    db = json.loads(verified(work/'register.json'))
    fix = json.loads(verified(work/'reserve.json'))
    assert len(fix) == len(set(fix.values())) == 20
    items = {v['slot']:v for v in db['items']}
    for k, idx in fix.items():
        assert 0 <= idx < 30
        v = db['reserve'][idx]
        assert v['pool'] == items[int(k)]['pool'] == 'PPR10K'
        items[int(k)] = dict(v, slot=int(k))
    assert sorted(items) == list(range(1,301))
    rows = list(items.values())
    assert len({v['grid'] for v in rows}) == len({v['pixels'] for v in rows}) == 300
    assert len({v['shoot'] for v in rows if 'shoot' in v}) == 100
    for v in rows:
        v['lot'] = (v['slot']-1)//30+1
        assert v['pastShoot'] == (v['group']=='portrait')
        assert v['similarity'] <= (.915 if v['pastShoot'] else .981)
    counts = Counter((v['lot'],v['group']) for v in rows)
    assert len(counts) == 30 and set(counts.values()) == {10}
    return rows


def check_previous(work, previous):
    first = json.loads(r.verified(previous/'register.json').read_bytes())
    later = json.loads(verified(work/'register.json'))
    for key in ('grid', 'pixels', 'shoot'):
        def used(db):
            return {d[key] for d in db['items']+db['reserve'] if key in d}
        assert not used(first).intersection(used(later)), key
    return True


def answers(work):
    return s.fixed_answers(work, arms=ARMS)
