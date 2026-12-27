"""Prespecified counts. Reuse the exact estimators of the previous selection study."""
import importlib.util
from pathlib import Path

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('global_stats',HERE.parent/'selection/analysis.py')
stat=importlib.util.module_from_spec(spec)
spec.loader.exec_module(stat)

def scores(inputs, rows):
    expected={'new-QO':'new','paired-SP':'paired','paired-QP':'paired','main-QM':'main','main-QS':'main'}
    assert len(rows)==2100 and {r['test'] for r in rows}==set(expected)
    main=[q for q in inputs if q['wave'] in ['new','paired']]
    cells={q['id']:int(q['cell']) for q in main}
    assert len(main)==len(cells)==600
    tests={}
    for key,kind in expected.items():
        ids={q['id'] for q in main if kind=='main' or q['wave']==kind}
        subset=[r for r in rows if r['test']==key]
        assert len(ids)==len(subset)==(600 if kind=='main' else 300)
        assert ids=={r['id'] for r in subset}
        for r in subset:
            assert cells[r['id']]==r['cell'] and r['result']==stat.result(r)
        tests[key]=stat.summarize(subset)
    extra=tests.pop('main-QS')
    stat.holm(tests)
    return {'primary':tests,'descriptive':{'main-QS':extra}}

def confirmation(inputs,rows):
    holdout=[q for q in inputs if q['wave']=='reserve']
    cases={q['id']:int(q['cell']) for q in holdout}
    assert len(holdout)==len(cases)==300
    assert sorted(cases.values())==[j for j in range(26,51) for _ in range(12)]
    expected=('reserve-QB','reserve-QO','reserve-QM','reserve-QS','reserve-SU','reserve-BO')
    assert len(rows)==1800 and {r['test'] for r in rows}==set(expected)
    tests={}
    for name in expected:
        part=[r for r in rows if r['test']==name]
        assert len(part)==300 and {r['id'] for r in part}==set(cases)
        for r in part:
            assert r['cell']==cases[r['id']] and name.split('-')[1]==r['pair']
            assert stat.result(r)==r['result']
        tests[name]=stat.summarize(part)
    desc={name:tests.pop(name) for name in expected[3:]}
    stat.holm(tests)
    return {'primary':tests,'descriptive':desc}
