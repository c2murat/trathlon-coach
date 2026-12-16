from datetime import timedelta
import json
from uuid import UUID
from unittest.mock import patch

import pytest
from sqlalchemy import func,select

from app.core.settings import Settings,get_settings
from app.application.preview_evaluation import observe_preview
from app.application.planning_preview import PlanningPreviewApplication
from app.db.models import TrainingPlan
from tests.test_planning_preview_api import client_fixture
from tests.test_unified_evaluation import sample


def configured(enabled=True):
    client,session,preview_id,source=client_fixture()
    client.app.dependency_overrides[get_settings]=lambda:Settings(planning_evaluation_enabled=enabled)
    return client,session,preview_id,source


def test_default_disabled_and_read_does_not_invoke_evaluator():
    assert not Settings(_env_file=None).planning_evaluation_enabled
    client,session,pid,_=configured(False)
    try:
        with patch('app.api.v1.routes.planning_previews.observe_preview',side_effect=AssertionError('must not evaluate')):
            assert client.get(f'/planning/previews/{pid}/evaluation').json()['status']=='DISABLED'
    finally:session.close()


def test_enabled_discovery_is_cheap_and_summary_is_on_demand():
    client,session,pid,_=configured()
    try:
        with patch.object(PlanningPreviewApplication,'artifact',side_effect=AssertionError('discovery must not parse')):
            data=client.get(f'/planning/previews/{pid}/evaluation?availability_only=true').json()
            assert data['status']=='AVAILABLE' and data['summary'] is None
        data=client.get(f'/planning/previews/{pid}/evaluation').json()
        assert data['summary']['weeks']>0 and data['week'] is None
    finally:session.close()


def test_weekly_resource_is_partial_and_preserves_preview_and_acceptance():
    client,session,pid,source=configured()
    try:
        before=client.get(f'/planning/previews/{pid}').json()
        week=source.session_plan.weeks[0]
        response=client.get(f'/planning/previews/{pid}/evaluation',params={'week_start':week.week_start.isoformat()})
        assert response.status_code==200
        data=response.json();assert data['status']=='PARTIAL' and data['week']['assigned'] is not None
        assert data['fingerprint']==source.fingerprint
        assert client.get(f'/planning/previews/{pid}').json()==before
        assert session.scalar(select(func.count()).select_from(TrainingPlan))==0
        result=client.post(f'/planning/previews/{pid}/accept',json={'expected_fingerprint':source.fingerprint})
        assert result.status_code==200  # Isolated fixture only, never a real plan.
    finally:session.close()


def test_missing_preview_stays_404_even_disabled():
    client,session,_,_=configured(False)
    try:assert client.get(f'/planning/previews/{UUID(int=99)}/evaluation').status_code==404
    finally:session.close()


def test_foreign_preview_does_not_leak_evaluation():
    from app.api.v1.routes import planning_previews as routes
    from app.api.dependencies.current_athlete import CurrentAthleteContext
    client,session,pid,source=configured()
    previous=client.app.dependency_overrides[routes.read]()
    client.app.dependency_overrides[routes.read]=lambda:CurrentAthleteContext(user_id=previous.user_id,athlete_id=UUID(int=88),role='coach',athlete_profile=previous.athlete_profile,membership=None)
    try:assert client.get(f'/planning/previews/{pid}/evaluation').status_code==403
    finally:session.close()


def test_evaluator_failure_is_explicit_not_a_preview_or_acceptance_failure(caplog):
    client,session,pid,source=configured()
    try:
        with patch('app.api.v1.routes.planning_previews.observe_preview',side_effect=RuntimeError('private detail')):
            data=client.get(f'/planning/previews/{pid}/evaluation').json()
            assert data['status']=='ERROR' and 'private detail' not in str(data)
        assert 'preview_observation_failed type=RuntimeError' in caplog.text and 'private detail' not in caplog.text
        assert client.get(f'/planning/previews/{pid}').status_code==200
        assert client.post(f'/planning/previews/{pid}/accept',json={'expected_fingerprint':source.fingerprint}).status_code==200
    finally:session.close()


def test_flag_reversal_without_mutations():
    client,session,pid,_=configured()
    try:
        assert client.get(f'/planning/previews/{pid}/evaluation').json()['summary']
        client.app.dependency_overrides[get_settings]=lambda:Settings(planning_evaluation_enabled=False)
        assert client.get(f'/planning/previews/{pid}/evaluation').json()['status']=='DISABLED'
        assert session.scalar(select(func.count()).select_from(TrainingPlan))==0
    finally:session.close()


def test_unknown_week_is_unavailable():
    client,session,pid,source=configured()
    try:
        data=client.get(f'/planning/previews/{pid}/evaluation',params={'week_start':(source.plan_end+timedelta(days=99)).isoformat()}).json()
        assert data['status']=='UNAVAILABLE'
    finally:session.close()


def test_adapter_reuses_sources_without_builders_estimators_or_calendar(sample,monkeypatch):
    source=sample[2];before=source.model_dump_json()
    def forbidden(*a,**k):raise AssertionError('no generation or estimation in adapter')
    monkeypatch.setattr('app.domains.planning.prescribed_load.estimate_prescribed_load',forbidden)
    monkeypatch.setattr('app.domains.planning.workout_builder.build_structured_workout',forbidden)
    monkeypatch.setattr('app.domains.planning.weekly_distribution.distribute_week',forbidden)
    first=observe_preview(source,source.plan_start);second=observe_preview(source,source.plan_start)
    assert first==second and source.model_dump_json()==before
    # Existing fixture has a numeric subtotal but partial coverage, never a total.
    assert source.load_reconciliation.weeks[0].coverage=='PARTIAL'
    assert first['week']['load']['estimated'] is None
    assert all(n['code']!='STRENGTH_TIMING_COVERAGE' for n in first['week']['notices'])


def test_only_the_observational_consumer_is_authorized():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]/'app'
    for p in (root/'application').glob('*.py'):
        if p.name!='preview_evaluation.py':
            assert all(name not in p.read_text(encoding='utf-8') for name in ('unified_evaluation','intent_outcome','load_outcome','unified_diagnostics'))


@pytest.mark.parametrize('role',['athlete','coach'])
def test_real_session_membership_authorizes_read_and_rejects_foreign_selection(role):
    from app.api.v1.routes import planning_previews as routes
    from app.db.models import User,UserAthleteMembership
    from app.security.passwords import hash_password
    client,session,pid,source=configured()
    try:
        client.app.dependency_overrides.pop(routes.read)
        client.app.dependency_overrides[get_settings]=lambda:Settings(auth_mode='session',environment='test',planning_evaluation_enabled=True)
        user=session.scalar(select(User));user.password_hash=hash_password('isolated test password')
        session.add(UserAthleteMembership(user_id=user.id,athlete_profile_id=source.athlete_id,role=role,is_active=True,is_default=True));session.commit()
        assert client.get(f'/planning/previews/{pid}/evaluation').status_code==401
        assert client.post('/auth/login',json={'email':user.email,'password':'isolated test password'}).status_code==200
        assert client.get(f'/planning/previews/{pid}/evaluation').status_code==200
        assert client.get(f'/planning/previews/{pid}/evaluation',headers={'X-TriCoach-Athlete-Id':str(UUID(int=999))}).status_code==403
    finally:session.close()


def test_other_account_cannot_read_preview_even_with_its_own_valid_athlete():
    from app.api.v1.routes import planning_previews as routes
    from app.db.models import User,UserAthleteMembership,AthleteProfile
    from app.security.passwords import hash_password
    client,session,pid,_=configured()
    try:
        client.app.dependency_overrides.pop(routes.read)
        client.app.dependency_overrides[get_settings]=lambda:Settings(auth_mode='session',environment='test',planning_evaluation_enabled=True)
        user=User(email='other@example.test',normalized_email='other@example.test',auth_subject='other',password_hash=hash_password('isolated test password'),account_plan='athlete')
        athlete=AthleteProfile(display_name='Isolated B',timezone='UTC',unit_system='metric');session.add_all([user,athlete]);session.flush()
        session.add(UserAthleteMembership(user_id=user.id,athlete_profile_id=athlete.id,role='athlete',is_active=True,is_default=True));session.commit()
        assert client.post('/auth/login',json={'email':user.email,'password':'isolated test password'}).status_code==200
        assert client.get(f'/planning/previews/{pid}/evaluation').status_code==403
    finally:session.close()


def test_artifact_athlete_must_match_authorized_preview():
    client,session,pid,source=configured()
    try:
        with patch.object(PlanningPreviewApplication,'artifact',return_value=source.model_copy(update={'athlete_id':UUID(int=321)})):
            assert client.get(f'/planning/previews/{pid}/evaluation').status_code==403
    finally:session.close()
