"""Synthetic conflict review, atomic replacement and reversible lifecycle."""
from collections import Counter
from datetime import datetime,timedelta,timezone
from uuid import uuid4
import json
import pytest
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from app.application.planning_preview import (PlanningPreviewApplication,PlanningConflictReviewChangedError,
    PlanningPreviewFingerprintMismatchError,PlanningPreviewAthleteMismatchError,TrainingPlanOverlapError)
from app.application.training_plan_lifecycle import TrainingPlanLifecycleApplication,TrainingPlanActiveConflictError
from app.db.models import (TrainingPlan,TrainingPlanPreview,PlannedTrainingSession,StructuredWorkout,
    CompletedActivity,PlannedSessionActivityLink,AthleteProfile,PlannedSessionScheduleChange)
from app.domains.planning.models import StructuredWorkoutDefinition
from tests.test_planning_preview_application import seeded

@pytest.fixture
def conflict():
 engine,pid,aid,uid,source=seeded()
 with Session(engine) as db:
  old=TrainingPlan(athlete_profile_id=aid,title="Previous synthetic plan",status="draft",origin="human",
      start_date=source.plan_start-timedelta(days=7),end_date=source.plan_end+timedelta(days=7))
  db.add(old);db.flush()
  for index,day in enumerate((old.start_date,source.plan_start,old.end_date)):
   db.add(PlannedTrainingSession(athlete_profile_id=aid,training_plan_id=old.id,scheduled_date=day,
       timezone="UTC",sport="running",title=f"Protected {index}",status="completed" if index==0 else "planned",origin="human",planned_duration_seconds=1500))
  db.commit();old_id=old.id
 yield engine,pid,aid,uid,source,old_id
 engine.dispose()

def reviewed(app,pid,aid):
 return [dict(plan_id=c['plan_id'],review_token=c['review_token'],acknowledge_full_archive=True,acknowledge_outside_horizon=True)
         for c in app.conflicts(preview_id=pid,athlete_id=aid)['conflicts']]

def accept(app,fixture,**kwargs):
 _,pid,aid,uid,source,_=fixture
 return app.accept(preview_id=pid,athlete_id=aid,user_id=uid,role="athlete",expected_fingerprint=source.fingerprint,**kwargs)

@pytest.mark.parametrize('status',['draft','active'])
def test_review_and_plain_accept_keep_overlap_protection(conflict,status):
 engine,pid,aid,_,_,old_id=conflict
 with Session(engine) as db:
  db.get(TrainingPlan,old_id).status=status;db.commit();app=PlanningPreviewApplication(db)
  review=app.conflicts(preview_id=pid,athlete_id=aid);c=review['conflicts'][0]
  assert not review['partial_replacement_supported']
  assert c['status']==status and c['total_sessions']==3 and c['affected_sessions']==1
  assert c['sessions_before']==c['sessions_after']==1 and c['linked_sessions']==0
  with pytest.raises(TrainingPlanOverlapError) as error:accept(app,conflict)
  assert error.value.conflicts[0]['plan_id']==str(old_id)
  assert db.get(TrainingPlan,old_id).status==status

@pytest.mark.parametrize('status',['draft','active'])
def test_archive_accept_and_retry_are_atomic_and_preserve_every_session(conflict,status):
 engine,pid,aid,_,source,old_id=conflict
 with Session(engine) as db:
  db.get(TrainingPlan,old_id).status=status;db.commit();app=PlanningPreviewApplication(db)
  prior=[(r.id,r.scheduled_date,r.status,r.planned_duration_seconds) for r in db.scalars(select(PlannedTrainingSession))]
  confirmations=reviewed(app,pid,aid)
  plan=accept(app,conflict,archive_conflicts=confirmations)
  assert plan.status=='draft' and db.get(TrainingPlan,old_id).status=='archived'
  assert accept(app,conflict,archive_conflicts=confirmations).id==plan.id
  assert db.scalar(select(func.count()).select_from(TrainingPlan))==2
  assert [(r.id,r.scheduled_date,r.status,r.planned_duration_seconds) for r in db.scalars(select(PlannedTrainingSession).where(PlannedTrainingSession.training_plan_id==old_id))]==prior
  expected=[s for s in source.sessions if s.prescription.session_type.value!='COMPETITION']
  rows=db.scalars(select(PlannedTrainingSession).where(PlannedTrainingSession.training_plan_id==plan.id)).all()
  assert Counter((r.scheduled_date,r.title,r.sport,r.planned_duration_seconds) for r in rows)==Counter((s.prescription.date,s.prescription.session_type.value,s.prescription.discipline,s.prescription.target_duration_minutes*60) for s in expected)
  expected_workouts=Counter(json.dumps(s.workout.definition.model_dump(mode='json'),sort_keys=True) for s in expected if s.workout.buildable)
  actual_workouts=Counter(json.dumps(w.definition,sort_keys=True) for w in db.scalars(select(StructuredWorkout).where(StructuredWorkout.planned_training_session_id.in_([r.id for r in rows]))))
  assert actual_workouts==expected_workouts
  assert db.get(TrainingPlanPreview,pid).artifact_fingerprint==source.fingerprint

def test_injected_failure_rolls_back_archive_and_all_new_rows(conflict):
 engine,pid,aid,_,_,old_id=conflict
 with Session(engine) as db:
  app=PlanningPreviewApplication(db);confirmations=reviewed(app,pid,aid)
  with pytest.raises(RuntimeError):accept(app,conflict,archive_conflicts=confirmations,fail_after_sessions=1)
  assert db.get(TrainingPlan,old_id).status=='draft' and db.get(TrainingPlanPreview,pid).status=='pending'
  assert db.scalar(select(func.count()).select_from(TrainingPlan))==1
  assert db.scalar(select(func.count()).select_from(PlannedTrainingSession))==3
  assert db.scalar(select(func.count()).select_from(StructuredWorkout))==0

@pytest.mark.parametrize('change',['plan','session','new_conflict','missing_ack','outside_ack','foreign_id','duplicate','no_fingerprint'])
def test_stale_or_incomplete_confirmation_fails_without_archive(conflict,change):
 engine,pid,aid,uid,source,old_id=conflict
 with Session(engine) as db:
  app=PlanningPreviewApplication(db);confirmations=reviewed(app,pid,aid)
  if change=='plan':db.get(TrainingPlan,old_id).status='active'
  if change=='session':db.scalar(select(PlannedTrainingSession)).planned_duration_seconds=1800
  if change=='new_conflict':db.add(TrainingPlan(athlete_profile_id=aid,title='New concurrent plan',status='draft',origin='human',start_date=source.plan_start,end_date=source.plan_end))
  if change=='missing_ack':confirmations[0]['acknowledge_full_archive']=False
  if change=='outside_ack':confirmations[0]['acknowledge_outside_horizon']=False
  if change=='foreign_id':confirmations[0]['plan_id']=str(uuid4())
  if change=='duplicate':confirmations*=2
  db.commit()
  with pytest.raises(PlanningConflictReviewChangedError):
   if change=='no_fingerprint':app.accept(preview_id=pid,athlete_id=aid,user_id=uid,role='athlete',archive_conflicts=confirmations)
   else:accept(app,conflict,archive_conflicts=confirmations)
  assert db.get(TrainingPlan,old_id).status!='archived' and db.get(TrainingPlanPreview,pid).status=='pending'

def test_wrong_fingerprint_and_foreign_preview_never_archive(conflict):
 engine,pid,aid,uid,_,old_id=conflict
 with Session(engine) as db:
  app=PlanningPreviewApplication(db);confirmations=reviewed(app,pid,aid)
  with pytest.raises(PlanningPreviewFingerprintMismatchError):app.accept(preview_id=pid,athlete_id=aid,user_id=uid,role='athlete',expected_fingerprint='0'*64,archive_conflicts=confirmations)
  other=AthleteProfile(display_name='Synthetic other athlete',timezone='UTC',unit_system='metric');db.add(other);db.commit()
  with pytest.raises(PlanningPreviewAthleteMismatchError):app.conflicts(preview_id=pid,athlete_id=other.id)
  with pytest.raises(PlanningPreviewAthleteMismatchError):app.accept(preview_id=pid,athlete_id=other.id,user_id=uid,role='athlete',archive_conflicts=confirmations)
  assert db.get(TrainingPlan,old_id).status=='draft'

def test_strava_linked_history_and_modification_log_survive(conflict):
 engine,pid,aid,uid,source,old_id=conflict
 with Session(engine) as db:
  row=db.scalar(select(PlannedTrainingSession).order_by(PlannedTrainingSession.scheduled_date))
  activity=CompletedActivity(athlete_id=aid,source_summary='strava',sport='running',name='Synthetic Strava',start_at=datetime(2026,1,1,tzinfo=timezone.utc),timezone='UTC',elapsed_time_s=1500)
  db.add(activity);db.flush()
  link=PlannedSessionActivityLink(athlete_profile_id=aid,planned_training_session_id=row.id,completed_activity_id=activity.id,match_source='manual',match_confidence='high')
  change=PlannedSessionScheduleChange(athlete_profile_id=aid,planned_training_session_id=row.id,training_plan_id=old_id,previous_scheduled_date=row.scheduled_date-timedelta(days=1),new_scheduled_date=row.scheduled_date,changed_by_user_id=uid)
  db.add_all([link,change]);db.commit();ids=(row.id,activity.id,link.id,change.id)
  app=PlanningPreviewApplication(db);review=app.conflicts(preview_id=pid,athlete_id=aid)
  assert review['conflicts'][0]['linked_sessions']==1
  accept(app,conflict,archive_conflicts=reviewed(app,pid,aid))
  for model,key in zip((PlannedTrainingSession,CompletedActivity,PlannedSessionActivityLink,PlannedSessionScheduleChange),ids):assert db.get(model,key) is not None
  assert db.get(PlannedTrainingSession,ids[0]).status=='completed'
  assert db.get(CompletedActivity,ids[1]).source_summary=='strava'

def test_archive_is_reversible_with_explicit_restore_and_overlap_guard(conflict):
 engine,pid,aid,_,_,old_id=conflict
 with Session(engine) as db:
  app=PlanningPreviewApplication(db);new=accept(app,conflict,archive_conflicts=reviewed(app,pid,aid));new_id=new.id
  lifecycle=TrainingPlanLifecycleApplication(db)
  with pytest.raises(TrainingPlanActiveConflictError):lifecycle.transition(plan_id=old_id,athlete_id=aid,action='restore')
  assert db.get(TrainingPlan,old_id).status=='archived'
  lifecycle.transition(plan_id=new_id,athlete_id=aid,action='archive')
  assert lifecycle.transition(plan_id=old_id,athlete_id=aid,action='restore').status=='draft'
  assert lifecycle.transition(plan_id=old_id,athlete_id=aid,action='restore').status=='draft'

def test_conflict_review_and_cancel_do_not_write(conflict):
 engine,pid,aid,_,_,old_id=conflict
 with Session(engine) as db:
  app=PlanningPreviewApplication(db);app.conflicts(preview_id=pid,athlete_id=aid)
  assert not db.new and not db.dirty
  db.rollback();assert db.get(TrainingPlanPreview,pid).status=='pending' and db.get(TrainingPlan,old_id).status=='draft'
