"""Offline consistency checks on the public aggregates. Original images stay outside Git."""
import json
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter

here = Path(__file__).resolve().parent

def read(name):
    return json.loads((here / name).read_text(encoding='utf8'))

pairs = read('archive.json')
for n, stage in enumerate(pairs):
    assert stage['total'] == stage['previous'] + stage['added']
    assert stage['inputs'] <= stage['total']
    if n:
        assert stage['previous'] == pairs[n-1]['total']
        assert stage['inputs'] >= pairs[n-1]['inputs']
stats = read('practice/summary.json')
assert sum(stats['sources'].values()) == stats['total'] == stats['uniquePairs']
assert stats['uniqueInput'] <= stats['total']
totals = Counter()
for v in stats['types']:
    assert v['n'] > 0 and v['category']
    totals[v['book']] += v['n']
assert totals == stats['sources']
counts = stats['versions']
assert counts['before'] == counts['after'] == counts['own'] == stats['total']
assert sum(v for k,v in counts.items() if k not in ('before','after')) == stats['uniqueOutputs']
refs = []
for path in (here/'methods').glob('*.jsonl'):
    for line in path.read_text(encoding='utf8').splitlines():
        item = json.loads(line)
        url = urlsplit(item['url'])
        assert url.scheme in ('https', 'http') and url.hostname and item['title'] and item['use']
        refs.append(item['url'])
for sample in read('practice/Q-examples.json'):
    assert sample['retain'] in ('global','local') and sample['reason']
    assert sample['steps'][0]['task']=='global'
    for n, step in enumerate(sample['steps'], 1):
        assert step['n']==n and step['reason'] and step['values']
        w,h = step['impact']['size']
        k = step['impact']['changed']
        assert 0 <= k <= w*h
        assert abs(k*100/(w*h)-step['impact']['percent']) <= .00051
print('Sources:',len(refs),'URLs:',len(set(refs)),'hosts:',len({urlsplit(s).hostname for s in refs}))
print('Archived pairs:',pairs[-1]['total'],'Practice snapshot:',stats['total'],'Unique inputs:',stats['uniqueInput'])
