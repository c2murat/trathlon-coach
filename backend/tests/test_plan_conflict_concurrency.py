from threading import Barrier,Thread
import pytest
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from app.db.models import User,AthleteProfile,CompetitionGoal,TrainingPlanPreview,TrainingPlan
from app.application.planning_preview import PlanningPreviewApplication,PlanningConflictReviewChangedError
from tests.test_planning_preview_application import seeded
from tests.test_athlete_creation_concurrency import temporary_postgres

@pytest.mark.parametrize('same_preview',[True,False])
def test_concurrent_atomic_replacement_is_idempotent_or_rejects_stale_review(monkeypatch,same_preview):
 with temporary_postgres(monkeypatch) as engine:
  memory,pid,aid,uid,source=seeded()
  with Session(memory) as original,Session(engine) as db:
   for model in (User,AthleteProfile,CompetitionGoal,TrainingPlanPreview):
    for row in original.scalars(select(model)):
     db.add(model(**{column.key:getattr(row,column.key) for column in model.__table__.columns}))
    db.flush()
   other=TrainingPlanPreview(athlete_profile_id=aid,created_by_user_id=uid,status='pending',artifact=source.model_dump(mode='json',exclude_none=True),artifact_fingerprint=source.fingerprint,algorithm_version=source.algorithm_version,configuration_version=source.configuration_version)
   if not same_preview:db.add(other);db.flush()
   old=TrainingPlan(athlete_profile_id=aid,title='Concurrent previous',status='draft',origin='human',start_date=source.plan_start,end_date=source.plan_end)
   db.add(old);db.commit();pids=[pid,pid if same_preview else other.id];old_id=old.id
  memory.dispose();barrier=Barrier(2);results=[];errors=[]
  def run(preview_id):
   try:
    with Session(engine) as db:
     app=PlanningPreviewApplication(db);review=app.conflicts(preview_id=preview_id,athlete_id=aid)
     confirmations=[dict(plan_id=c['plan_id'],review_token=c['review_token'],acknowledge_full_archive=True,acknowledge_outside_horizon=True) for c in review['conflicts']]
     barrier.wait(timeout=10)
     results.append(app.accept(preview_id=preview_id,athlete_id=aid,user_id=uid,role='athlete',expected_fingerprint=source.fingerprint,archive_conflicts=confirmations).id)
   except Exception as error:errors.append(error)
  threads=[Thread(target=run,args=(p,)) for p in pids]
  for thread in threads:thread.start()
  for thread in threads:thread.join(timeout=20)
  assert not any(t.is_alive() for t in threads)
  if same_preview:assert not errors and len(results)==2 and len(set(results))==1
  else:assert len(results)==1 and len(errors)==1 and isinstance(errors[0],PlanningConflictReviewChangedError)
  with Session(engine) as db:
   assert db.get(TrainingPlan,old_id).status=='archived'
   assert db.scalar(select(func.count()).select_from(TrainingPlan))==2
   assert db.scalar(select(func.count()).select_from(TrainingPlan).where(TrainingPlan.status=='draft'))==1
