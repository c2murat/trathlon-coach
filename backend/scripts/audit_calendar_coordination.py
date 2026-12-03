"""Offline fixed/boundary comparison. Frozen evidence stays local and untouched."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'backend'))
OUT=ROOT/'informe'
WORK=OUT/'block6-4-replay'
SCENARIOS=('current-null','current-target6','reference-target6','reference-race-cap','double-target6')


def worker(name):
    from scripts import audit_calendar_search_diagnostics as replay
    from app.domains.planning import weekly_distribution as wd, strength_timing_policy as policy
    from app.domains.planning.calendar_search_diagnostics import capture_calendar_search_evolution
    from app.domains.planning.calendar_coordination import capture_calendar_coordination
    from app.domains.planning.strength_timing_inputs import compile_strength_timing_inputs
    from app.domains.planning.strength_timing_eligibility import evaluate_strength_timing_eligibility
    WORK.mkdir(exist_ok=True)
    # Input baselines are read at OUT; generated files are exclusively at WORK.
    original_replay=replay.OUT
    source='block4b2-double-input.json' if name=='double-target6' else f'block4a-{name}-input.json'
    import shutil
    for path in (source,f'block4b5-{name}-policy.json'):shutil.copyfile(OUT/path,WORK/path)
    replay.OUT=WORK
    original=wd._distribute_week;timing=Counter()
    def timed(*args,**kwargs):
        start=time.perf_counter();result=original(*args,**kwargs)
        key='coordination' if kwargs.get('_coordination') is not None else 'search_6_3b' if kwargs.get('_evolution') is not None else 'baseline'
        timing[key]+=time.perf_counter()-start
        return result
    wd._distribute_week=timed
    original_policy=policy.build_strength_temporal_policy_shadow
    def protected(context,artifact,*args,**kwargs):
        result=original_policy(context,artifact,*args,**kwargs);eligibility=[]
        for item in artifact.sessions:
            if item.prescription.discipline!='strength':continue
            prescribed=policy.prescribe_strength_temporal_inputs(context,item.prescription,item.workout)
            snapshot=compile_strength_timing_inputs(context,item.workout,prescribed.inputs).snapshot
            eligibility.append(evaluate_strength_timing_eligibility(context,item.workout,snapshot).model_dump(mode='json'))
        path=WORK/f'{name}-eligibility.json';path.write_text(json.dumps(eligibility,indent=2),encoding='utf-8')
        assert path.read_bytes()==(original_replay/f'block4b5-{name}-eligibility.json').read_bytes()
        return result
    policy.build_strength_temporal_policy_shadow=protected
    start=time.perf_counter()
    with capture_calendar_search_evolution() as evolution:
        with capture_calendar_coordination() as coordination:replay.worker(name,True)
    timing['whole_worker']=time.perf_counter()-start
    for suffix,rows in (('evolution',evolution),('coordination',coordination)):
        (WORK/f'{name}-{suffix}.json').write_text(json.dumps([r.model_dump(mode='json') for r in rows],indent=2),encoding='utf-8')
    (WORK/f'{name}-timing.json').write_text(json.dumps(dict(timing),indent=2),encoding='utf-8')


def main():
    p=argparse.ArgumentParser();p.add_argument('--worker',choices=SCENARIOS);args=p.parse_args()
    if args.worker:worker(args.worker);return
    for name in SCENARIOS:subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker',name],cwd=ROOT/'backend',check=True)
    scenarios={};status=Counter();totals=Counter();timing=Counter();coverage=Counter();prunes=Counter()
    for name in SCENARIOS:
        comparisons=[(OUT/f'block4b5-{name}-artifact.json',WORK/f'block6-2-{name}-on.json'),
            (OUT/f'block4b5-{name}-policy.json',WORK/f'block6-2-{name}-on-policy.json'),
            (OUT/f'block4b5-{name}-eligibility.json',WORK/f'{name}-eligibility.json'),
            (OUT/'block6-3-replay'/f'block6-2-{name}-on-diagnostics.json',WORK/f'block6-2-{name}-on-diagnostics.json'),
            (OUT/'block6-3b-replay'/f'{name}-evolution.json',WORK/f'{name}-evolution.json')]
        for before,after in comparisons:assert before.read_bytes()==after.read_bytes(),str(before)
        reports=json.loads((WORK/f'{name}-coordination.json').read_text(encoding='utf-8'))
        for report in reports:
            totals['horizon_reports']+=1;totals['input_conflicts']+=len(report['input_conflicts']);totals['final_candidate_conflicts']+=len(report['final_conflicts'])
            totals['accepted_complete_horizons']+=report['candidate_horizon_accepted']
            for row in report['weeks']:
                status[row['status']]+=1;totals['week_attempts']+=1;totals['fixed_sessions']+=len(row['fixed'])
                totals['valid_scoped_repairs']+=row['repair_accepted'];totals['proposed_date_changes']+=row['input_dates']!=row['proposed_dates']
                for boundary in row['boundaries']:coverage[boundary['coverage']]+=1
                if row['search']:
                    totals['nodes']+=row['search']['states_visited'];totals['cutoffs']+=row['search']['limit_cutoffs']
                    before=tuple(t['value'] for t in row['before_scoped_score']);after=tuple(t['value'] for t in row['search']['score_terms'])
                    if before and after:totals['preference_better' if after<before else 'preference_equal' if after==before else 'preference_worse']+=1
                for prune in row['safe_prunes']:prunes[prune['reason']]+=prune['count']
        for key,value in json.loads((WORK/f'{name}-timing.json').read_text()).items():timing[key]+=value
        for row in json.loads((WORK/f'{name}-eligibility.json').read_text()):
            totals['strength_partial']+=row['estimate']['coverage']=='partial';assert not row['temporally_eligible'] and not row['activation_authorized']
        scenarios[name]={'five_protected_outputs_byte_identical':True,'horizon_reports':len(reports)}
    assert totals['strength_partial']==468
    result={'scenarios':scenarios,'status':dict(status),'totals':dict(totals),'boundary_coverage':dict(coverage),'safe_prunes':dict(prunes),'elapsed_seconds':dict(timing),
        'conditions':'Same generated inputs; normal 6.3B and 6.4 captures enabled. One run, baseline first; may run concurrently with tests. Kernel time excludes snapshot/report overhead, whole_worker includes generation. No isolated benchmark claim.',
        'eligible':0,'activations':0,'legacy_duration_changes':0,'database_reads':0,'real_data_writes':0,'acceptances':0}
    (OUT/'block6-4-validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
