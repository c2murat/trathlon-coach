"""Offline opt-in search comparison. Timing is external, never a decision."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'backend'))
OUT=ROOT/'informe'
WORK=OUT/'block6-3b-replay'


def worker(name):
    from scripts import audit_calendar_search_diagnostics as replay
    from app.domains.planning import weekly_distribution as wd
    from app.domains.planning.calendar_search_diagnostics import capture_calendar_search_evolution
    replay.OUT=WORK
    original=wd._distribute_week
    elapsed={'baseline':[],'candidate':[]}
    def timed(*args,**kwargs):
        start=time.perf_counter()
        result=original(*args,**kwargs)
        elapsed['candidate' if kwargs.get('_evolution') is not None else 'baseline'].append(time.perf_counter()-start)
        return result
    wd._distribute_week=timed
    with capture_calendar_search_evolution() as records:
        replay.worker(name,True)
    # Captures include all passes, deliberately distinct from the final pass
    # diagnostics of the protected artifact. Each comparison binds its input.
    (WORK/f'{name}-evolution.json').write_text(json.dumps([r.model_dump(mode='json') for r in records],indent=2),encoding='utf-8')
    (WORK/f'{name}-timing.json').write_text(json.dumps(elapsed,indent=2),encoding='utf-8')


def main():
    from scripts.audit_calendar_search_diagnostics import SCENARIOS
    p=argparse.ArgumentParser();p.add_argument('--worker',choices=SCENARIOS);args=p.parse_args()
    if args.worker:worker(args.worker);return
    WORK.mkdir(exist_ok=True)
    for name in SCENARIOS:
        source='block4b2-double-input.json' if name=='double-target6' else f'block4a-{name}-input.json'
        for item in (source,f'block4b5-{name}-policy.json'):shutil.copyfile(OUT/item,WORK/item)
        subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker',name],cwd=ROOT/'backend',check=True)
    scenarios={};quality=Counter();prunes=Counter();totals=Counter();timings=Counter()
    for name in SCENARIOS:
        assert (OUT/f'block4b5-{name}-artifact.json').read_bytes()==(WORK/f'block6-2-{name}-on.json').read_bytes()
        assert (OUT/f'block4b5-{name}-policy.json').read_bytes()==(WORK/f'block6-2-{name}-on-policy.json').read_bytes()
        assert (OUT/'block6-3-replay'/f'block6-2-{name}-on-diagnostics.json').read_bytes()==(WORK/f'block6-2-{name}-on-diagnostics.json').read_bytes()
        rows=json.loads((WORK/f'{name}-evolution.json').read_text(encoding='utf-8'))
        q=Counter()
        for row in rows:
            q[row['quality']]+=1;quality[row['quality']]+=1
            a,b=row['baseline'],row['candidate']
            if b is None:continue
            assert a['constraint_context']==b['constraint_context']
            totals['comparisons']+=1;totals['seeds_generated']+=len(row['seeds']);totals['unique_valid_seeds']+=row['unique_valid_seeds'];totals['seed_option_probes']+=row['seed_option_probes']
            for label,d in [('baseline',a),('candidate',b)]:
                totals[label+'_states']+=d['states_visited'];totals[label+'_leaves']+=d['complete_assignments_evaluated'];totals[label+'_cutoffs']+=d['limit_cutoffs'];totals[label+'_limited_calls']+=bool(d['limit_cutoffs'])
                totals[label+'_witnesses']+=d['outcome']=='WITNESS_IN_CHECKED_MODEL'
            for prune in row['safe_prunes']:prunes[prune['reason']]+=prune['count']
        for label,values in json.loads((WORK/f'{name}-timing.json').read_text()).items():timings[label]+=sum(values)
        scenarios[name]={'effective_artifact_bytes_identical':True,'strength_report_bytes_identical':True,'6_3a_diagnostic_bytes_identical':True,'all_pass_comparisons':len(rows),'quality':dict(q)}
    result={'scenarios':scenarios,'totals_all_passes':dict(totals),'quality':dict(quality),'safe_prunes':dict(prunes),'elapsed_seconds_all_passes':dict(timings),'timing_scope':'Same inputs per call, baseline then candidate, one run, both diagnostics enabled; not independent samples or statistical confidence. All passes, not just final artifact.','real_data_writes':0,'database_reads':0,'acceptances':0}
    (OUT/'block6-3b-validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
