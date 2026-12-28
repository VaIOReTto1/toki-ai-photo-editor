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

# Counts for actual picks, conditional ranking, and self-selection must stay distinct.
panel = read('practice/review.json')
groups = panel['groups']
assert len({x['id'] for x in groups}) == len(groups)
assert len(groups)*100 == stats['sources']['main']
assert panel['n'] == counts['base'] == sum(x['n'] for x in groups)
subjects = {v['category']:v['n'] for v in stats['types'] if v['book']=='main'}
for g in groups:
    assert subjects[g['name']]==100 and g['n']==20
    assert (here/'practice'/(g['id']+'.md')).is_file()
for key in ('selected','rank','withReference','selfSelection'):
    observed=Counter()
    for g in groups:
        assert sum(g[key].values())==g['n'] and min(g[key].values())>=0
        observed.update(g[key])
    assert observed==panel[key]
for winner,detail in panel['preference'].items():
    assert winner in ('base','own')
    n=panel['selected'][winner]
    assert n<=panel['rank'][winner]
    assert 0<=detail['closerLumaAfter']<=n
    for key in ('issues','selfSelection','withReference'):
        assert sum(detail[key].values()) == n

stage=panel['stages']
full=Counter()
for g in groups:
    if 'steps' in g:
        steps=g['steps']
        assert steps['attempts']==120==steps['tested']+steps['globalOnly']
        assert steps['tested']==steps['kept']+steps['reverted']
        full.update(steps)
assert full==stage['steps'] and stage['batches']*20==full['attempts']
assert Counter(stage['layers'])==Counter(stage['keptLayers'])+Counter(stage['revertedLayers'])
assert stage['keptLayers']['trials']>=full['kept']
assert stage['revertedLayers']['trials']>=full['reverted']
examples=read('practice/layer-examples.json')
assert len({(x['phase'],x['number']) for x in examples})==len(examples)
for sample in examples:
    assert sample['retain'] in ('global','local') and sample['reason']
    assert 1<=sample['number']<=20 and sample['phase'][:-1] in {x['id'] for x in groups if 'steps' in x}
    for n,step in enumerate(sample['steps'],1):
        assert step['n']==n and step['task']==('global' if n==1 else 'mask')
        assert step['reason'] and step['values']
        w,h=step['impact']['size']
        changed=step['impact']['changed']
        assert 0<=changed<=w*h
        assert abs(changed*100/(w*h)-step['impact']['percent'])<=.00051
        if n==1:
            continue
        diag=step['diagnostic']
        assert diag['added']['changed']==changed
        if n==len(sample['steps']):
            assert diag['final']==diag['added']
        for record in (diag['added'],diag['final']):
            assert 0<=record['changed']<=record['selected']<=record['spatial']<=w*h
            center=record['centerPercent']
            assert (record['changed']==0)==(center is None)==(record['peak']==0)
            if center is not None:
                assert len(center)==2 and all(0<x<100 for x in center)
print('Reversed-order comparisons:',panel['n'],'Staged trials:',full['attempts'],'Layer trials:',stage['layers']['trials'])

# Verify the re-read separately from the historical snapshot.
import runpy
runpy.run_path(str(here / 'practice/recheck/verify.py'))

# Run the separately frozen blind experiments, secondary ranks and the searchable text index.
import subprocess
import sys
blind = here / 'practice' / 'blind'
subprocess.run([sys.executable, '-m', 'unittest', 'test_score', 'test_selection', 'test_windows'], cwd=blind, check=True)
subprocess.run(['node', '--test', 'reference.test.cjs'], cwd=blind, check=True)
subprocess.run([sys.executable, 'audit.py'], cwd=blind, check=True)
subprocess.run([sys.executable, 'windows.py', '--check'], cwd=blind, check=True)
subprocess.run([sys.executable, 'mirror.py'], cwd=blind, check=True)
subprocess.run([sys.executable, 'tone.py'], cwd=blind, check=True)
subprocess.run([sys.executable, 'sensitivity.py'], cwd=blind.parent / 'recheck', check=True)
subprocess.run([sys.executable, 'verify.py'], cwd=blind.parent / 'sampling', check=True)
subprocess.run([sys.executable, '-m', 'unittest', 'test_study'], cwd=blind.parent / 'relight', check=True)
subprocess.run([sys.executable, 'study.py'], cwd=blind.parent / 'relight', check=True)
subprocess.run([sys.executable, 'retrospective.py'], cwd=blind.parent / 'relight', check=True)
subprocess.run([sys.executable, '-m', 'unittest', 'test_tradeoffs', 'test_displays'], cwd=blind.parent, check=True)
subprocess.run([sys.executable, 'tradeoffs.py'], cwd=blind.parent, check=True)
subprocess.run([sys.executable, 'direction.py'], cwd=blind.parent, check=True)
subprocess.run(['node', 'spots.cjs'], cwd=blind.parent / 'relight', check=True)
revisit=blind.parent / 'relight' / 'global-check'
subprocess.run([sys.executable, '-m', 'unittest', 'test_audit'], cwd=revisit, check=True)
subprocess.run([sys.executable, 'audit.py'], cwd=revisit, check=True)
subprocess.run([sys.executable, 'paired.py'], cwd=revisit, check=True)
# The G series compares decisions over a shared set, not independent edits.
g=blind.parent / 'selection'
subprocess.run([sys.executable, '-m', 'unittest', 'test_analysis', 'test_verify',
                'test_cards', 'test_report', 'test_crosscheck'], cwd=g, check=True)
subprocess.run(['node', '--test', 'policy.test.cjs', 'design.test.cjs', 'pages.test.cjs', 'rims.test.cjs'], cwd=g, check=True)
subprocess.run(['node', 'pages.cjs'], cwd=g, check=True)
subprocess.run(['node', 'rims.cjs'], cwd=g, check=True)
for task in ['dissent_verify.py', 'verify.py', 'crosscheck.py']:
    subprocess.run([sys.executable, task], cwd=g, check=True)
for task in ['describe.py', 'report.py', 'cards.py', 'rim_report.py']:
    subprocess.run([sys.executable, task, '--check'], cwd=g, check=True)
subprocess.run(['node', 'reader.test.cjs'], cwd=blind.parent / 'reader', check=True)
subprocess.run([sys.executable, 'build.py', '--check'], cwd=blind.parent / 'reader', check=True)
subprocess.run([sys.executable, '-m', 'unittest', 'test_build'], cwd=blind.parent / 'reader', check=True)
subprocess.run(['node', '--test', 'cases.test.cjs'], cwd=here.parent / 'skills/film-room', check=True)

# Meitu records. These checks only read text and generate local numerical fixtures.
meitu = blind.parent / 'meitu'
import os
meitu_env = dict(os.environ, TOKI_MEITU_BOOK='1')
subprocess.run(['node', '--test', *sorted(p.name for p in meitu.glob('*.test.cjs'))], cwd=meitu, env=meitu_env, check=True)
subprocess.run([sys.executable,'-Werror','-m','unittest','discover','-p','test_*.py'], cwd=meitu, env=meitu_env, check=True)
for command in [
    ['node','audit.cjs'],['node','audit.cjs','--reserve'],['node','receipt.cjs'],['node','grey.cjs'],
    ['node','single-step.cjs'],
    [sys.executable,'verify.py'],[sys.executable,'verify.py','--reserve'],
    [sys.executable,'diagnose.py'],[sys.executable,'diagnose.py','--reserve'],
    [sys.executable,'counts.py'],[sys.executable,'counts.py','--reserve'],
    [sys.executable,'contrast.py'],[sys.executable,'fallback.py'],[sys.executable,'matched.py'],
    [sys.executable,'tradeoffs.py'],[sys.executable,'compare_reference.py'],[sys.executable,'followup.py'],[sys.executable,'cards.py'],[sys.executable,'book.py'],
]:
    subprocess.run(command,cwd=meitu,check=True)
subprocess.run(['node','--test','meitu-cases.test.cjs','meitu-original.test.cjs'],cwd=here.parent/'skills/film-room',check=True)

# The complementary trial reuses the same image and trial checks with a disjoint catalogue.
subprocess.run([sys.executable, 'lighting.py'], cwd=meitu, check=True)
subprocess.run(['node', 'colour-check.cjs'], cwd=meitu, check=True)
extra = meitu / 'transfer'
for command in [
    [sys.executable, 'frame.py'], ['node', 'audit.cjs'], [sys.executable, 'results.py'],
    ['node', 'receipt.cjs'], [sys.executable, 'writeup.py'], [sys.executable, 'exposure.py'],
    [sys.executable, 'transitions.py'], ['node', 'probe.cjs'], ['node', 'probe.test.cjs'],
    [sys.executable, 'case_review.py'], [sys.executable, 'small_step.py'],
    [sys.executable, '-Werror', '-m', 'unittest', 'test_transfer', 'test_review']
]:
    subprocess.run(command, cwd=extra, check=True)

# One registered 300-photo experiment, offline text checks and synthetic color charts only.
fresh = meitu / 'lightroom'
for command in [
    [sys.executable, 'frame.py'], [sys.executable, 'archive.py'], [sys.executable, 'paths.py'], ['node', 'chart.cjs'],
    ['node', 'chart-fit.cjs'], ['node', 'bounds.cjs'], ['node', 'red.cjs'], ['node', 'stack.cjs'], ['node', 'whites.cjs'],
    ['node', 'audit.cjs'], ['node', 'replay.cjs', 'confirm'], ['node', 'distance.cjs'],
    [sys.executable, 'results.py'], [sys.executable, 'strength.py'], [sys.executable, 'post.py'],
    [sys.executable, 'transitions.py'], [sys.executable, 'consistency.py'], [sys.executable, 'orientation.py'],
    [sys.executable, 'overlap.py'], [sys.executable, 'direction.py'], [sys.executable, 'hsl.py'],
    [sys.executable, 'preference.py'],
    ['node', 'close.cjs'], [sys.executable, 'close_notes.py'], ['node', 'migration.cjs'],
    [sys.executable, 'writeup.py'], ['node', 'reader-pack.cjs'],
    ['node', '--test', 'transfer.test.cjs', 'reader-layout.test.cjs', 'close.test.cjs', 'migration.test.cjs'],
    [sys.executable, '-Werror', '-m', 'unittest', 'test_evidence']
]:
    subprocess.run(command, cwd=fresh, check=True)
