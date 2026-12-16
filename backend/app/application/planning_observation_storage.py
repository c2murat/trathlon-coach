"""Optional storage detection supports installations before migration 0029."""
from sqlalchemy import inspect
from app.db.models import PlanningPreviewEvidence


def table_available(session, model):
    return inspect(session.connection()).has_table(model.__tablename__)


def preview_evidence(session, preview_id):
    if not table_available(session, PlanningPreviewEvidence):
        return None
    row = session.get(PlanningPreviewEvidence, preview_id)
    return row.payload if row else None
