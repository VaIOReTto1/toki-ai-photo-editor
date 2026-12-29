"""Check the stored time and position envelopes. Python standard library only."""
from pathlib import Path
from collections import Counter, defaultdict
from itertools import groupby
import json
import argparse

HERE = Path(__file__).resolve().parent
CATEGORIES = ('overlap', 'withinDrift', 'brief', 'separated')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def state(left, right, i, k, threshold):
    gap = round(max(right['low'][i][k]-left['high'][i][k],
                    left['low'][i][k]-right['high'][i][k]), 4)
    if gap <= 0:
        return 'overlap'
    if gap <= threshold:
        return 'withinDrift'
    if min(len(left['frames']), len(right['frames'])) < 3:
        return 'brief'
    return 'separated'


def adjusted_thresholds(data, controls):
    # A robustness check, not a codec model. Only the same clip, region
    # and metric may contribute extra variation.
    limits = {key:[list(r) for r in rec['driftMax']] for key,rec in data['sources'].items()}
    for c in controls:
        key = c['clip']
        for region, row in c['readings'].items():
            i = data['sources'][key]['regions'].index(region)
            for field, entry in row.items():
                k = data['fields'].index(field)
                limits[key][i][k] = max(limits[key][i][k], entry['difference'])
    return limits


def collect(data, panels, keyframes, controls):
    limits = adjusted_thresholds(data, controls)
    counts = Counter()
    metric = defaultdict(lambda: defaultdict(Counter))
    paths = []
    for key, s in data['sources'].items():
        panel = panels[key]
        counts.update(dict(clips=1, steps=len(panel['steps']), frames=s['frames'],
                           regions=len(s['regions']), seams=len(s['checks']),
                           windows=len(s['windows'])))
        assert s['regions'] == list(panel['regions'])
        observed = set()
        for n, group in groupby(s['windows'], lambda r: r['step']):
            assert n not in observed
            observed.add(n)
            w = list(group)
            p = panel['steps'][n-1]
            assert w[0]['kind']=='base' and w[0]['frames']==p['startSamples']
            assert all(a['value'] and a['kind']!='base' for a in w[1:])
            counts.update(dict(studied=1, holds=len(w)-1, windowRegions=len(s['regions'])*len(w)))
            for j in range(1, len(w)):
                refs = [('base', w[0])]
                if j >= 2:
                    refs.append(('previous', w[j-1]))
                for origin, a in refs:
                    b = w[j]
                    width = abs(a['value']-b['value'])
                    # A change of prediction group during either hold or in the gap
                    # can introduce a new compression pattern. Keep the raw numbers.
                    cut = [int(f) for f in keyframes[key]
                           if a['frames'][0] < int(f) <= b['frames'][-1]]
                    regular = all(x['kind'] != 'sample' for x in [a,b])
                    pieces = [origin, origin+'Key' if cut else origin+'NoKey']
                    if origin == 'previous':
                        size = ('same' if width == 0 else '1-3' if width <= 3 else
                                '4-10' if width <= 10 else '11+')
                        pieces += [size]
                        if width:
                            pieces += ['different']
                            if not cut:
                                pieces += ['differentNoKey']
                                if width <= 3:
                                    pieces += ['smallNoKey']
                                if regular:
                                    pieces += ['regularNoKey']
                                    if width <= 3:
                                        pieces += ['regularSmallNoKey']
                            if regular:
                                pieces += ['noSparse']
                                if width <= 3:
                                    pieces += ['noSparse1-3']
                    outcomes = defaultdict(list)
                    for name in pieces:
                        counts[name+'Pairs'] += 1
                    for i, region in enumerate(s['regions']):
                        for k, field in enumerate(data['fields']):
                            flag = state(a,b,i,k,s['driftMax'][i][k])
                            for name in pieces:
                                metric[name][field][flag] += 1
                            if key == 'sunset':
                                metric[origin+'Sunset'][field][flag] += 1
                            extra = state(a,b,i,k,limits[key][i][k])
                            metric[origin+'Adjusted'][field][extra] += 1
                            if key == 'sunset':
                                metric[origin+'SunsetAdjusted'][field][extra] += 1
                            if not cut and regular and width:
                                metric[origin+'AdjustedRegularNoKey'][field][extra] += 1
                            if flag == 'separated':
                                outcomes[field].append(region)
                    if origin == 'previous':
                        paths.append(dict(clip=key,step=n,control=p['control'],
                                          values=[a['value'],b['value']],
                                          kind=[a['kind'],b['kind']],keyFrames=cut,separated=dict(outcomes)))
    totals = {k:{f:[c[f][flag] for flag in CATEGORIES] for f in data['fields']}
              for k,c in metric.items()}
    return dict(counts=dict(counts), categories=CATEGORIES, totals=totals, paths=paths,
                limits=limits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = read(HERE/'readings.json')
    panels = read(HERE.parents[1]/'response/recordings/panels.json')
    result = collect(data, panels, read(HERE/'keyframes.json'),read(HERE/'hold_check.json'))
    payload = json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n'
    if args.check:
        if json.loads(payload) != read(HERE/'summary.json'):
            raise ValueError('Summary changed. Check original time windows and reference files.')
        print('Window comparison matches.')
        return
    print(payload, end='')


if __name__ == '__main__':
    main()
