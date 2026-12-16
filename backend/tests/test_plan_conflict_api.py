from uuid import UUID
from sqlalchemy import select
from app.api.dependencies.current_athlete import CurrentAthleteContext
from app.api.v1.routes import planning_previews as routes
from app.db.models import TrainingPlan,AthleteProfile,TrainingPlanPreview
from tests.test_planning_preview_api import client_fixture

def previous(session,source):
 plan=TrainingPlan(athlete_profile_id=source.athlete_id,title='Synthetic blocker',start_date=source.plan_start,end_date=source.plan_end,status='draft',origin='human')
 session.add(plan);session.commit();return plan

def payload(review):
 return {'expected_fingerprint':review['fingerprint'],'archive_conflicts':[{'plan_id':p['plan_id'],'review_token':p['review_token'],'acknowledge_full_archive':True,'acknowledge_outside_horizon':True} for p in review['conflicts']]}

def test_review_replace_and_calendar_show_exact_new_plan_not_archived_sessions():
 client,db,pid,source=client_fixture()
 try:
  old=previous(db,source)
  review=client.get(f'/planning/previews/{pid}/conflicts');assert review.status_code==200
  assert review.json()['conflicts'][0]['title']=='Synthetic blocker'
  response=client.post(f'/planning/previews/{pid}/accept',json=payload(review.json()));assert response.status_code==200
  assert response.json()['status']=='draft' and db.get(TrainingPlan,old.id).status=='archived'
  plan=client.get('/training-plans/'+response.json()['training_plan_id']).json()
  calendar=client.get(f'/training-plans/sessions?start_date={source.plan_start}&end_date={source.plan_end}').json()
  assert {s['id'] for s in calendar}=={s['id'] for s in plan['sessions']}
  assert len(calendar)==len([s for s in source.sessions if s.prescription.session_type.value!='COMPETITION'])
 finally:db.close()

def test_review_endpoint_and_forged_resolution_cannot_disclose_other_athlete():
 client,db,pid,source=client_fixture()
 try:
  old=previous(db,source);other=AthleteProfile(display_name='Other synthetic',timezone='UTC',unit_system='metric');db.add(other);db.commit()
  current=client.app.dependency_overrides[routes.generate]()
  client.app.dependency_overrides[routes.generate]=lambda:CurrentAthleteContext(user_id=current.user_id,athlete_id=other.id,role='athlete',athlete_profile=other,membership=None)
  assert client.get(f'/planning/previews/{pid}/conflicts').status_code==403
  assert client.post(f'/planning/previews/{pid}/accept',json={'expected_fingerprint':source.fingerprint}).status_code==403
  assert db.get(TrainingPlan,old.id).status=='draft'
 finally:db.close()

def test_conflict_review_is_available_after_409_and_stale_request_remains_pending():
 client,db,pid,source=client_fixture()
 try:
  old=previous(db,source);review=client.get(f'/planning/previews/{pid}/conflicts').json()
  ordinary=client.post(f'/planning/previews/{pid}/accept',json={'expected_fingerprint':source.fingerprint})
  assert ordinary.status_code==409 and ordinary.json()['detail']['conflicts'][0]['plan_id']==str(old.id)
  old.status='active';db.commit()
  result=client.post(f'/planning/previews/{pid}/accept',json=payload(review))
  assert result.status_code==409 and result.json()['detail']['code']=='planning_conflict_review_changed'
  assert db.get(TrainingPlanPreview,pid).status=='pending' and db.get(TrainingPlan,old.id).status=='active'
 finally:db.close()

def test_restore_endpoint_does_not_replace_another_plan_without_authorization():
 client,db,pid,source=client_fixture()
 try:
  old=previous(db,source);review=client.get(f'/planning/previews/{pid}/conflicts').json()
  new=client.post(f'/planning/previews/{pid}/accept',json=payload(review)).json()['training_plan_id']
  assert client.post(f'/training-plans/{old.id}/restore').status_code==409
  assert client.post(f'/training-plans/{new}/archive').status_code==200
  restored=client.post(f'/training-plans/{old.id}/restore');assert restored.status_code==200 and restored.json()['status']=='draft'
 finally:db.close()
