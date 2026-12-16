"""8.2B: requested composition and producer evidence, no real data or acceptance."""
from collections import Counter
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from pydantic import ValidationError
from sqlalchemy import select, func

from app.domains.planning.contracts import PlanningPreferences, context_fingerprint
from app.domains.planning.session_planning import _frequency, FrequencyIntentError
from app.domains.planning.season_structure import SeasonPhase
from app.domains.planning.intent_workouts import IntentWorkoutBuild
from app.domains.planning.weekly_intent import build_session_plan_with_intent
from app.domains.planning.preview import build_preview_artifact
from app.domains.planning.workout_builder import WorkoutBuilderConfig, build_structured_workout
from app.application.preview_evaluation import capture_preview_evidence, observe_preview
from tests.test_structural_weekly_intent import inputs
from tests.test_weekly_intent_shadow import profile_context
from tests.test_unified_evaluation import sample
from tests.test_planning_preferences import athlete_env, add_user, add_athlete

CUSTOM = {"swimming":2,"cycling":2,"running":3,"strength":2}


def custom_context(**updates):
    ctx = profile_context()
    values = {**ctx.preferences.model_dump(),"target_sessions_per_week":9,
              "max_sessions_per_week":10,"preferred_long_run_day":5,"preferred_long_bike_day":6,
              "discipline_sessions_per_week":CUSTOM,**updates}
    prefs = PlanningPreferences.model_validate(values)
    ctx = ctx.model_copy(update={"preferences":prefs,"request":ctx.request.model_copy(update={"preferences":prefs})})
    return ctx.model_copy(update={"fingerprint":context_fingerprint(ctx.model_dump(exclude={"fingerprint"}))})


def produce(ctx):
    season,budgets,cfg=inputs(ctx)
    content=IntentWorkoutBuild(ctx,WorkoutBuilderConfig(version="test",algorithm_version="test"))
    plan,shadow,structure=build_session_plan_with_intent(ctx,season,budgets,cfg,workout_observer=content.prepare,coherent_volume=True)
    drafts=content.finish(plan,structure) if structure else tuple(build_structured_workout(ctx,p,content.config) for w in plan.weeks for p in w.sessions)
    if structure:structure=content.annotate(structure)
    artifact=build_preview_artifact(athlete_id=ctx.request.athlete_id,timezone_name=ctx.request.timezone_name,
        context_fingerprint_value=ctx.fingerprint,season=season,budgets=budgets,session_plan=plan,goals=(),
        workout_drafts=drafts,algorithm_version="test",configuration_version="test",structural_planning=structure)
    return artifact,shadow,content.drafts if structure else None


@pytest.fixture(scope="module")
def custom_plan():
    return produce(custom_context())


def test_reference_custom_week_total_doubles_rest_and_longs(custom_plan):
    artifact,_,_=custom_plan
    week=artifact.session_plan.weeks[0]
    assert Counter(s.discipline for s in week.sessions)==CUSTOM
    assert len(week.sessions)==9
    assert all(s.date.weekday()!=0 for s in week.sessions)
    assert max(Counter(s.date for s in week.sessions).values())==2
    assert next(s.date.weekday() for s in week.sessions if s.session_type.value=="RUN_LONG")==5
    assert next(s.date.weekday() for s in week.sessions if s.session_type.value=="BIKE_LONG")==6
    assert all(s.session_type.value!="BRICK" for s in week.sessions)


def test_custom_determinism(custom_plan):
    assert produce(custom_context())[0].model_dump_json()==custom_plan[0].model_dump_json()


@pytest.mark.parametrize("change",[
    {"target_sessions_per_week":8},
    {"strength_sessions_per_week":1},
    {"max_sessions_per_week":8},
    {"discipline_sessions_per_week":{**CUSTOM,"running":-1}},
    {"discipline_sessions_per_week":{**CUSTOM,"running":3.5}},
    {"discipline_sessions_per_week":{**CUSTOM,"rowing":1}},
])
def test_incoherent_custom_contract_rejected(change):
    with pytest.raises(ValidationError):custom_context(**change)


def test_absent_optional_composition_keeps_canonical_identity():
    p=profile_context().preferences
    assert context_fingerprint(p)==context_fingerprint(p.model_dump(exclude={"discipline_sessions_per_week"}))


def test_partial_horizon_prorates_habitual_counts():
    ctx=custom_context();_,budgets,cfg=inputs(ctx)
    budget=budgets.budgets[0].model_copy(update={"available_days_in_horizon":3})
    counts=_frequency(ctx,budget,cfg,constrain_capacity=False)
    assert sum(counts.values())==4 and counts["strength"]==1


def test_existing_taper_strength_rule_is_explained():
    ctx=custom_context();_,budgets,cfg=inputs(ctx);trace={}
    counts=_frequency(ctx,budgets.budgets[0].model_copy(update={"dominant_phase":SeasonPhase.TAPER}),cfg,trace,constrain_capacity=False)
    assert counts["strength"]==1 and sum(counts.values())==9
    assert "TAPER_STRENGTH_LIMIT" in {r.code for r in trace["reasons"]}


def test_daily_one_keeps_intent_and_reports_unplaced():
    a,_,_=produce(custom_context(max_sessions_per_day=1))
    first=a.structural_planning.weeks[0]
    assert first.intended_sessions==9 and first.unplaced
    assert max(Counter(s.date for s in a.session_plan.weeks[0].sessions).values())==1


def test_incompatible_goal_sport_is_explicit():
    ctx=custom_context();_,budgets,cfg=inputs(ctx)
    budget=budgets.budgets[0].model_copy(update={"disciplines":tuple(d for d in budgets.budgets[0].disciplines if d.discipline!="swimming")})
    with pytest.raises(FrequencyIntentError,match="disciplinas"):_frequency(ctx,budget,cfg,constrain_capacity=False)


def test_producer_capture_recovers_duplicate_roles_and_preserves_artifact(custom_plan):
    a,shadow,drafts=custom_plan;before=a.model_dump_json()
    evidence=capture_preview_evidence(a,shadow,drafts)
    result=observe_preview(a,a.plan_start,evidence=evidence)
    assert result["week"]["planned"]==result["week"]["constructed"]==result["week"]["assigned"]==9
    assert result["week"]["unassigned"]==0
    assert a.model_dump_json()==before
    assert all("workout" not in r for r in evidence["weeks"][a.plan_start.isoformat()]["records"])


def test_new_null_capture_recovers_intention_without_backfilling_history():
    a,shadow,drafts=produce(custom_context(target_sessions_per_week=None,discipline_sessions_per_week=None))
    assert a.structural_planning is None
    old=observe_preview(a,a.plan_start)
    new=observe_preview(a,a.plan_start,evidence=capture_preview_evidence(a,shadow,drafts))
    assert old["week"]["planned"] is None and old["week"]["unassigned"] is None
    assert new["week"]["planned"]==shadow.weeks[0].intent.resolved_sessions
    assert new["week"]["unassigned"]==0
    assert new["week"]["constructed"]==new["week"]["assigned"]


@pytest.mark.parametrize("key",["athlete_id","artifact_fingerprint","context_fingerprint","plan_fingerprint"])
def test_wrong_evidence_scope_rejected_even_with_recomputed_hash(custom_plan,key):
    a,shadow,drafts=custom_plan;e=capture_preview_evidence(a,shadow,drafts);e[key]="wrong"
    e["snapshot"]=context_fingerprint({k:v for k,v in e.items() if k!="snapshot"})
    with pytest.raises(ValueError,match="SCOPE"):observe_preview(a,a.plan_start,evidence=e)


def test_wrong_workout_reference_rejected(custom_plan):
    a,shadow,drafts=custom_plan;e=capture_preview_evidence(a,shadow,drafts)
    e["weeks"][a.plan_start.isoformat()]["records"][0]["artifact_index"]=-1
    e["snapshot"]=context_fingerprint({k:v for k,v in e.items() if k!="snapshot"})
    with pytest.raises(ValueError,match="INDEX"):observe_preview(a,a.plan_start,evidence=e)


def test_low_quality_load_explains_budget_conflict_not_physiological_overload(custom_plan):
    a,_,_=custom_plan;result=observe_preview(a,a.plan_start)
    assert result["week"]["load"]["quality"]=="LOW"
    assert "no certifica" in result["week"]["load_note"]
    assert result["week"]["load"]["unit"]=="puntos de carga"


def test_personalized_preferences_versioned_idempotent_and_reversible(athlete_env):
    from app.application.planning_preferences import PlanningPreferencesApplication,preferences_from_row
    from app.db.models import PlanningPreferenceFrequencies
    session,_,_=athlete_env;user=add_user(session,"frequency-custom",account_plan="athlete")
    athlete=add_athlete(session,user,"Synthetic",role="athlete",default=True)
    app=PlanningPreferencesApplication(session);prefs=custom_context().preferences
    first=app.replace(athlete.id,user.id,prefs);same=app.replace(athlete.id,user.id,prefs)
    assert first.id==same.id and preferences_from_row(first)==prefs
    auto=app.replace(athlete.id,user.id,prefs.model_copy(update={"discipline_sessions_per_week":None}))
    assert auto.version_number==first.version_number+1
    assert preferences_from_row(auto).discipline_sessions_per_week is None
    assert session.scalar(select(func.count()).select_from(PlanningPreferenceFrequencies))==1


def test_missing_migration_rejects_custom_save_without_partial_write(athlete_env):
    from app.application.planning_preferences import PlanningPreferencesApplication,PlanningFrequencyStorageUnavailable
    session,_,_=athlete_env
    with patch("app.application.planning_preferences.table_available",return_value=False):
        with pytest.raises(PlanningFrequencyStorageUnavailable):
            PlanningPreferencesApplication(session).replace(None,None,custom_context().preferences)


def test_generation_captures_sidecar_and_failure_does_not_block(sample):
    from tests.test_planning_preview_application import seeded
    from sqlalchemy.orm import Session
    from app.application.planning_preview import PlanningPreviewApplication
    from app.db.models import PlanningPreviewEvidence,TrainingPlan
    ctx,_,a,*_=sample
    engine,_,_,uid,_=seeded(a)
    with Session(engine) as session:
        with patch("app.application.planning_preview.PlanningContextAssembler.assemble",return_value=ctx):
            app=PlanningPreviewApplication(session);row=app.generate(request=ctx.request,user_id=uid)
            assert session.get(PlanningPreviewEvidence,row.id) is not None
            before=row.artifact_fingerprint
            with patch("app.application.preview_evaluation.capture_preview_evidence",side_effect=ValueError("synthetic")):
                second=app.generate(request=ctx.request,user_id=uid)
                assert session.get(PlanningPreviewEvidence,second.id) is None
            assert row.artifact_fingerprint==before
            assert session.scalar(select(func.count()).select_from(TrainingPlan))==0


@pytest.mark.parametrize("css",[None,Decimal(110),Decimal(180)])
@pytest.mark.parametrize("minutes",[15,20,25])
@pytest.mark.parametrize("role",["SWIM_TECHNIQUE","SWIM_AEROBIC","SWIM_THRESHOLD","SWIM_INTERVAL"])
def test_short_swim_catalog_fits_without_negative_leaves_or_time_inflation(css,minutes,role):
    from app.domains.planning.session_planning import SessionType
    from app.domains.planning.workout_builder import workout_duration_seconds
    from tests.test_workout_builder import source,prescription,CONFIG,leaves
    ctx,base=source()
    ctx=ctx.model_copy(update={"performance":ctx.performance.model_copy(update={"swimming_css_seconds_per_100m":css})})
    session=prescription(base,SessionType(role),"swimming",minutes).model_copy(update={"phase":SeasonPhase.SPECIFIC})
    draft=build_structured_workout(ctx,session,CONFIG)
    assert draft.buildable and workout_duration_seconds(draft.definition)==minutes*60
    assert all((n.duration.seconds if n.duration.mode=="time" else n.duration.estimated_seconds)>0 for n in leaves(draft.definition))
    assert draft==build_structured_workout(ctx,session,CONFIG)


def test_missing_css_does_not_convert_rpe_to_pace_or_label_a_css_set():
    from app.domains.planning.session_planning import SessionType
    from tests.test_workout_builder import source,prescription,CONFIG,leaves
    ctx,base=source()
    ctx=ctx.model_copy(update={"performance":ctx.performance.model_copy(update={"swimming_css_seconds_per_100m":None})})
    session=prescription(base,SessionType.SWIM_AEROBIC,"swimming",60).model_copy(update={"phase":SeasonPhase.SPECIFIC})
    draft=build_structured_workout(ctx,session,CONFIG)
    assert all(n.title!="Series a ritmo CSS" for n in leaves(draft.definition))
    assert all(n.target.mode!="percent_reference" for n in leaves(draft.definition))


def test_legacy_unknown_load_roundtrips_omitted_nulls_without_becoming_zero():
    from app.domains.planning.preview import TrainingPlanPreviewArtifact
    ctx=custom_context(target_sessions_per_week=None,discipline_sessions_per_week=None)
    ctx=ctx.model_copy(update={"training":ctx.training.model_copy(update={"windows":()})})
    ctx=ctx.model_copy(update={"fingerprint":context_fingerprint(ctx.model_dump(exclude={"fingerprint"}))})
    artifact,_,_=produce(ctx)
    assert artifact.structural_planning is None
    restored=TrainingPlanPreviewArtifact.model_validate(artifact.model_dump(mode="json",exclude_none=True))
    assert restored.fingerprint==artifact.fingerprint
    assert restored.load_reconciliation.weeks[0].weekly_load_budget is None
    assert restored.load_reconciliation.weeks[0].allocated_total is None
    assert all(s.allocated_load is None for s in restored.load_reconciliation.weeks[0].sessions)


def test_legacy_final_warning_normalization_removes_stale_claims_not_sessions():
    from app.application.planning_preview import refresh_generated_preview_warnings
    from app.domains.planning.contracts import PlanningWarning
    ctx=custom_context(target_sessions_per_week=None,discipline_sessions_per_week=None,preferred_long_run_day=4)
    a,_,_=produce(ctx);plan=a.session_plan;week=plan.weeks[0]
    assert {s.date.weekday() for s in week.sessions if s.key_session}=={4,6}
    stale=(PlanningWarning(code="KEY_SESSION_SPACING_CONSTRAINT",context={"date":(week.week_start+timedelta(days=5)).isoformat()}),
           PlanningWarning(code="PREFERRED_LONG_DAY_UNAVAILABLE",context={"discipline":"running","preferred_weekday":4}),
           PlanningWarning(code="SESSION_LOAD_TARGET_UNAVAILABLE"))
    plan=plan.model_copy(update={"weeks":(week.model_copy(update={"warnings":stale}),*plan.weeks[1:])})
    result=refresh_generated_preview_warnings(plan,ctx,inputs(ctx)[2])
    codes={w.code for w in result.weeks[0].warnings}
    assert "KEY_SESSION_SPACING_CONSTRAINT" not in codes and "PREFERRED_LONG_DAY_UNAVAILABLE" not in codes
    assert "SESSION_LOAD_TARGET_UNAVAILABLE" in codes
    assert result.fingerprint==plan.fingerprint
    assert tuple(w.sessions for w in result.weeks)==tuple(w.sessions for w in plan.weeks)


def test_real_adjacent_key_warning_is_kept_and_explicit_route_unchanged(custom_plan):
    from app.application.planning_preview import refresh_generated_preview_warnings
    ctx=custom_context();plan=custom_plan[0].session_plan;cfg=inputs(ctx)[2]
    assert refresh_generated_preview_warnings(plan,ctx,cfg) is plan
    ctx=custom_context(target_sessions_per_week=None,discipline_sessions_per_week=None)
    legacy,_,_=produce(ctx);result=refresh_generated_preview_warnings(legacy.session_plan,ctx,inputs(ctx)[2])
    assert {s.date.weekday() for s in result.weeks[0].sessions if s.key_session}=={5,6}
    assert "KEY_SESSION_SPACING_CONSTRAINT" in {w.code for w in result.weeks[0].warnings}
