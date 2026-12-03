"""Frozen replay, eight-proposal audit and read-only handoff validation."""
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
WORK=OUT/'block6-5-replay'
SCENARIOS=('current-null','current-target6','reference-target6','reference-race-cap','double-target6')


def worker(name):
    from scripts import audit_calendar_coordination as previous
    from app.domains.planning import calendar_candidate_validation as validation
    from app.domains.planning.calendar_candidate_validation import capture_calendar_candidate_validation
    from app.domains.planning.calendar_coordination import session_references
    from app.domains.planning.workout_builder import build_structured_workout,WorkoutBuilderConfig
    previous.WORK=WORK;WORK.mkdir(exist_ok=True)
    original=validation.observe_candidate_horizon;details=[]
    def audit(reference,proposals,retained,ctx,cfg,trace):
        start=time.perf_counter();original(reference,proposals,retained,ctx,cfg,trace)
        validation_seconds.append(time.perf_counter()-start)
        config=WorkoutBuilderConfig(version='0.8F.9',algorithm_version='0.8F.9')
        for i,(before,after,row) in enumerate(zip(reference,proposals,trace.weeks,strict=True)):
            if row.input_dates==row.proposed_dates:continue
            old=dict(zip(session_references(before,ctx),before.sessions));new=dict(zip(session_references(after,ctx),after.sessions))
            rows=[]
            for ref in row.session_references:
                a,b=old[ref],new[ref]
                wa=build_structured_workout(ctx,a,config);wb=build_structured_workout(ctx,b,config)
                assert wa.model_dump(exclude={'fingerprint'})==wb.model_dump(exclude={'fingerprint'}),'Candidate content changed'
                rows.append({'reference':ref,'discipline':a.discipline,'role':a.session_type.value,'key':a.key_session,'fixed':not a.flexible or a.discipline=='competition',
                    'before':a.date.isoformat(),'after':b.date.isoformat(),'minutes':a.target_duration_minutes,'assigned_load':str(a.target_load) if a.target_load is not None else None,
                    'workout_content_equal':True})
            details.append({'week_ordinal':i+1,'week_start':before.week_start.isoformat(),'coordination_status':row.status,'coordination_accepted':row.repair_accepted,
                'calendar':rows,'old_score':[x.model_dump() for x in row.before_scoped_score],
                'new_score':[x.model_dump() for x in row.search.score_terms] if row.search else [],
                'input_conflicts':row.before_conflicts,'candidate_conflicts':row.after_conflicts,
                'coverage':[{'start':b.start.isoformat(),'end':b.end.isoformat(),'coverage':b.coverage,'source':b.source} for b in row.boundaries],
                'not_evaluable':row.not_evaluable,'nodes':row.search.states_visited if row.search else 0,'cutoffs':row.search.limit_cutoffs if row.search else 0})
    validation_seconds=[];validation.observe_candidate_horizon=audit
    start=time.perf_counter()
    with capture_calendar_candidate_validation() as records:previous.worker(name)
    whole=time.perf_counter()-start
    (WORK/f'{name}-validation.json').write_text(json.dumps([r.model_dump(mode='json') for r in records],indent=2),encoding='utf-8')
    for detail in details:
        row=next(r for report in records for r in report.weeks if r.week_start.isoformat()==detail['week_start'])
        detail['validation_6_5']=row.model_dump(mode='json')
        detail['comparison_frame_note']='6.4 attempt frame versus 6.5 full proposed horizon frame; numeric scores across frames are not directly ranked.'
    (WORK/f'{name}-eight-detail.json').write_text(json.dumps(details,indent=2),encoding='utf-8')
    (WORK/f'{name}-validation-timing.json').write_text(json.dumps({'validation_seconds':sum(validation_seconds),'whole_worker_seconds':whole}),encoding='utf-8')


def main():
    p=argparse.ArgumentParser();p.add_argument('--worker',choices=SCENARIOS);args=p.parse_args()
    if args.worker:worker(args.worker);return
    for name in SCENARIOS:subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker',name],cwd=ROOT/'backend',check=True)
    checks={};comparison=Counter();reasons=Counter();totals=Counter();timing=Counter();eight=[]
    for name in SCENARIOS:
        for suffix in ('evolution','coordination'):
            assert (OUT/'block6-4-replay'/f'{name}-{suffix}.json').read_bytes()==(WORK/f'{name}-{suffix}.json').read_bytes()
        for before,after in [(OUT/f'block4b5-{name}-artifact.json',WORK/f'block6-2-{name}-on.json'),(OUT/f'block4b5-{name}-policy.json',WORK/f'block6-2-{name}-on-policy.json'),
            (OUT/f'block4b5-{name}-eligibility.json',WORK/f'{name}-eligibility.json'),(OUT/'block6-3-replay'/f'block6-2-{name}-on-diagnostics.json',WORK/f'block6-2-{name}-on-diagnostics.json')]:assert before.read_bytes()==after.read_bytes()
        reports=json.loads((WORK/f'{name}-validation.json').read_text(encoding='utf-8'))
        for report in reports:
            totals['horizons']+=1;totals['ready_calendar_horizons']+=report['candidate_calendar_ready_for_reconciliation_review']
            assert not report['activation_authorized']
            for row in report['weeks']:
                totals['weeks']+=1;totals['ready_weeks_for_review']+=row['ready_for_reconciliation_review'];comparison[row['comparison']]+=1;reasons.update(row['reasons'])
                totals['integrity_failures']+=bool(row['integrity_issues']);totals['hard_conflicts']+=len(row['hard_conflicts'])
        for detail in json.loads((WORK/f'{name}-eight-detail.json').read_text(encoding='utf-8')):eight.append({'scenario':name,**detail})
        for k,v in json.loads((WORK/f'{name}-validation-timing.json').read_text()).items():timing[k]+=v
        for row in json.loads((WORK/f'{name}-eligibility.json').read_text()):
            totals['strength_partial']+=row['estimate']['coverage']=='partial';assert not row['temporally_eligible'] and not row['activation_authorized']
        checks[name]={'artifact_policy_eligibility_and_previous_diagnostics_byte_equal':True,'horizon_reports':len(reports)}
    assert len(eight)==8 and totals['strength_partial']==468
    (OUT/'block6-5-eight-proposals.json').write_text(json.dumps(eight,indent=2),encoding='utf-8')
    result={'scenarios':checks,'totals':dict(totals),'comparison':dict(comparison),'reasons':dict(reasons),'elapsed_seconds':dict(timing),'eight_proposals':len(eight),
        'conditions':'One frozen replay per scenario; validation does not search. Timings external, concurrent tests possible; full proposed horizon frame used for 6.5.',
        'activations':0,'strength_eligible':0,'legacy_duration_changes':0,'database_reads':0,'real_data_writes':0,'acceptances':0}
    (OUT/'block6-5-validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
