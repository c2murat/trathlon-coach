"""Synthetic legacy/coordination comparison; no private input or database access."""
from pathlib import Path
import json,sys,time
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R/'backend'))
from tests.test_weekly_distribution import sample,fixture_week
from tests.test_compatible_double_sessions import pair_week
from tests.test_calendar_coordination import known
from app.domains.planning.calendar_coordination import coordinate_week,checked_conflicts,validate_candidate_identity
from app.domains.planning.weekly_distribution import _distribute_week


def main():
    base=sample.__wrapped__();cases=[]
    ctx,w,cfg=pair_week(('swimming','strength'),'triathlon',('swim','bike','run'),days=(1,))
    w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'date':w.week_start}),w.sessions[1].model_copy(update={'flexible':False}))})
    cases.append(('compatible_fixed_day',ctx,w,cfg))
    ctx,w,cfg=fixture_week(base,['RUN_EASY','BIKE_LONG'],[0,1,3])
    w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'flexible':False,'key_session':True}),w.sessions[1].model_copy(update={'key_session':True}))})
    cases.append(('fixed_key_soft_spacing',ctx,w,cfg))
    ctx,w,cfg=fixture_week(base,['RUN_EASY']*2,[0,2,4]);cases.append(('all_flexible',ctx,w,cfg))
    ctx,w,cfg=fixture_week(base,['RUN_EASY']*3,[0,2]);cases.append(('insufficient_capacity',ctx,w,cfg))
    rows=[]
    for name,ctx,w,cfg in cases:
        boundaries=known(w,ctx);neighbors=tuple(s for b in boundaries for s in b.sessions)
        legacy_d=[];start=time.perf_counter();legacy=_distribute_week(w,ctx,cfg,neighbors,diagnostics_observer=legacy_d.append);legacy_seconds=time.perf_counter()-start
        start=time.perf_counter();proposed,report=coordinate_week(w,ctx,cfg,boundaries=boundaries);new_seconds=time.perf_counter()-start
        validate_candidate_identity(w,legacy);validate_candidate_identity(w,proposed)
        def key_conflicts(week):
            keys=[s for s in week.sessions if s.key_session]
            return sum(abs((s.date-t.date).days)<cfg.minimum_gap_between_key_sessions_days for i,s in enumerate(keys) for t in keys[:i])
        row={'scenario':name,'same_exact_week_context_and_neighbor_rows':True,'legacy_outcome':legacy_d[0].outcome,'coordinated_status':report.status,
            'legacy_hard_conflicts':checked_conflicts(legacy,ctx,cfg,boundaries),'coordinated_hard_conflicts':report.after_conflicts,
            'legacy_key_gap_uses':key_conflicts(legacy),'coordinated_key_gap_uses':key_conflicts(proposed),
            'fixed_and_content_preserved':True,'legacy_nodes':legacy_d[0].states_visited,'coordinated_nodes':report.search.states_visited if report.search else 0,
            'legacy_seconds':legacy_seconds,'coordinated_seconds':new_seconds}
        if name=='compatible_fixed_day':assert row['legacy_hard_conflicts'] and not row['coordinated_hard_conflicts'] and report.repair_accepted
        if name=='fixed_key_soft_spacing':assert row['legacy_key_gap_uses']==1 and row['coordinated_key_gap_uses']==0
        if name=='all_flexible':assert not row['legacy_hard_conflicts'] and not row['coordinated_hard_conflicts']
        if name=='insufficient_capacity':assert not report.repair_accepted
        rows.append(row)
    result={'cases':rows,'timing_conditions':'One synthetic call per mode, legacy then coordination, concurrent with regression; no benchmark or confidence claim.'}
    (R/'informe').mkdir(exist_ok=True)
    (R/'informe/block6-4-synthetic-comparison.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
