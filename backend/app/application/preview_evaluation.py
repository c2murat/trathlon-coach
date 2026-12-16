"""Request-scoped observation of a verified effective preview, never a decision.

No cache, builder, new estimate, context reconstruction or persistence. Only
stored evidence is expanded; missing build inventories remain unknown.
"""
from datetime import date

from app.domains.planning.unified_evaluation import assemble_week_evaluation
from app.domains.planning.intent_outcome import reconcile_intent_outcome
from app.domains.planning.load_outcome import reconcile_load
from app.domains.planning.unified_diagnostics import generate_unified_diagnostics


def observe_preview(artifact, week_start: date | None = None):
    weeks=artifact.session_plan.weeks
    structural={r.intent.week_start:r for r in artifact.structural_planning.weeks} if artifact.structural_planning else {}
    assigned=sum(s.discipline!="competition" for w in weeks for s in w.sessions)
    unassigned=sum(len(r.unplaced) for r in structural.values()) if len(structural)==len(weeks) else None
    summary={"weeks":len(weeks),"phases":sorted({s.phase.value for w in weeks for s in w.sessions}),
        "planned":sum(r.intended_sessions for r in structural.values()) if len(structural)==len(weeks) else None,
        "assigned":assigned,"unassigned":unassigned,
        "constructed":sum(r.generated_workout_count for r in structural.values()) if len(structural)==len(weeks) and all(r.generated_workout_count is not None for r in structural.values()) else None,
        "week_starts":[w.week_start.isoformat() for w in weeks]}
    result={"status":"PARTIAL" if weeks else "UNAVAILABLE","fingerprint":artifact.fingerprint,"summary":summary,"week":None,
        "message":"Evaluación informativa de la planificación. Los datos no disponibles no implican cumplimiento."}
    if week_start is None:return result
    week=next((w for w in weeks if w.week_start==week_start),None)
    if week is None:return {**result,"status":"UNAVAILABLE","message":"Esta semana no pertenece a la vista previa."}
    intent=structural[week_start].intent if week_start in structural else None
    evaluation=assemble_week_evaluation(artifact,week_start,route="preview_observation/effective")
    outcome=reconcile_intent_outcome(evaluation,intent=intent,week=week,artifact=artifact)
    loads=reconcile_load(evaluation,outcome,artifact=artifact,intent=intent,week=week)
    diagnostics=generate_unified_diagnostics(evaluation,outcome,loads,artifact=artifact,week=week)
    def quantity(name):return next((q.value for q in evaluation.quantities if q.name==name and q.state=="KNOWN"),None)
    disciplines=[]
    for sport in ("running","cycling","swimming","strength"):
        def fact(name):return next((f for f in outcome.comparisons if f.subject==sport and f.name==name),None)
        frequency=fact("assigned_frequency");built=fact("built_frequency");volume=fact("nominal_duration")
        disciplines.append({"sport":sport,"expected":frequency.target if frequency else None,"assigned":frequency.result if frequency else None,
            "constructed":built.result if built and built.coverage=="COMPLETE" else None,
            "comparable_volume_minutes":volume.result if volume and volume.coverage=="COMPLETE" else None})
    names={"budget":"budget","assigned":"assigned","estimated":"estimated_assigned"}
    load_values={key:next((m.value for m in loads.measures if m.subject=="week" and m.name==name),None) for key,name in names.items()}
    differences=[{"name":c.fact.name,"value":c.fact.difference,"coverage":c.fact.coverage} for c in loads.comparisons if c.fact.subject=="week" and c.fact.name in {"budget_vs_assigned","assigned_vs_estimated","budget_vs_estimated"}]
    copy={"SESSION_UNASSIGNED":"Hay una sesión prevista que no se ha podido asignar a esta semana.",
        "SESSION_NOT_BUILT":"Falta construir una sesión prevista.","FREQUENCY_DIFFERENCE":"La frecuencia asignada difiere de la intención prevista.",
        "PREFERRED_FREE_DAY_UNMET":"No se ha podido conservar un día preferido sin sesión."}
    notices=[]
    for n in diagnostics.notices:
        # Existing public warnings remain in their current location, once.
        if n.code in copy and n.audience=="REVIEW_CANDIDATE" and not n.policy_origins:
            text=copy[n.code];category="planning_difference"
            if n.code=="SESSION_UNASSIGNED":
                count=len({r.subject for r in diagnostics.notices if r.code==n.code})
                if count>1:text=f"Hay {count} sesiones previstas que no se han podido asignar a esta semana."
                if outcome.unassigned and all(r.reason_kind=="HARD_CAP_PROVEN" for r in outcome.unassigned):
                    text+=" Se alcanzó el límite de sesiones de esta semana.";category="backed_constraint"
            notices.append({"code":n.code,"text":text,"category":category,"severity":n.severity})
    notices=list({(n["code"],n["text"]):n for n in notices}.values())
    partial=any(q.state=="UNKNOWN" for q in evaluation.quantities if q.semantic!="OBSERVED") or any(f.coverage in {"UNAVAILABLE","PARTIAL"} for f in outcome.comparisons)
    result.update(status="PARTIAL" if partial else "AVAILABLE",week={"start":week.week_start.isoformat(),"end":week.week_end.isoformat(),
        "planned":quantity("intended_frequency"),"constructed":quantity("built_frequency"),"assigned":quantity("assigned_frequency"),
        "unassigned":quantity("unassigned_frequency"),"duration_minutes":quantity("assigned_duration"),"disciplines":disciplines,
        "load":load_values,"differences":differences,"notices":notices,
        "limitations":["Algunas correspondencias u objetivos no están disponibles."] if partial else [],
        "load_note":"La estimación procede del entrenamiento prescrito, no de actividad realizada. Conserva la incertidumbre del método."})
    return result
