"""Additive migration tested only with the verified disposable PostgreSQL harness."""
from uuid import uuid4
from alembic import command
from sqlalchemy import inspect, text
from tests.test_athlete_onboarding_migration import migrated_database


def test_0029_additive_upgrade_downgrade_preserves_prior_rows(monkeypatch):
    with migrated_database(monkeypatch) as (engine,cfg):
        command.upgrade(cfg,"0028_frequency_intent")
        aid,pid,vid=uuid4(),uuid4(),uuid4()
        with engine.begin() as c:
            c.execute(text("INSERT INTO athlete_profiles(id,display_name,timezone,unit_system,created_at,updated_at) VALUES(:a,'Isolated migration','UTC','metric',now(),now())"),{"a":aid})
            c.execute(text("INSERT INTO athlete_planning_preference_versions(id,athlete_profile_id,version_number,max_sessions_per_day,max_sessions_per_week,preferred_rest_days,strength_sessions_per_week,created_at) VALUES(:v,:a,1,2,10,'[]',2,now())"),{"v":vid,"a":aid})
            c.execute(text("INSERT INTO training_plan_previews(id,athlete_profile_id,status,artifact,artifact_fingerprint,algorithm_version,configuration_version,created_at,updated_at) VALUES(:p,:a,'pending',CAST(:body AS JSONB),:f,'fixture','fixture',now(),now())"),{"p":pid,"a":aid,"f":"a"*64,"body":'{"sentinel":true}'})
        def snapshots():
            with engine.connect() as c:
                return [c.scalar(text(f"SELECT row_to_json(t)::text FROM {table} t WHERE id=:i"),{"i":identifier}) for table,identifier in [("athlete_profiles",aid),("athlete_planning_preference_versions",vid),("training_plan_previews",pid)]]
        before=snapshots();tables=set(inspect(engine).get_table_names())
        command.upgrade(cfg,"0029_planning_observation")
        added={"planning_preference_frequencies","planning_preview_evidence"}
        assert set(inspect(engine).get_table_names())==tables|added
        assert snapshots()==before
        with engine.begin() as c:
            c.execute(text("INSERT INTO planning_preference_frequencies(preference_version_id,frequencies) VALUES(:v,CAST(:body AS JSONB))"),{"v":vid,"body":'{"strength":2}'})
            c.execute(text("INSERT INTO planning_preview_evidence(preview_id,payload) VALUES(:p,CAST(:body AS JSONB))"),{"p":pid,"body":'{"version":1}'})
        assert snapshots()==before
        command.downgrade(cfg,"0028_frequency_intent")
        assert set(inspect(engine).get_table_names())==tables and snapshots()==before
        engine.dispose()
