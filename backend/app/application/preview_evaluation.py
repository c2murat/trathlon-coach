"""Request-scoped observation of a verified effective preview, never a decision.

No cache, builder, new estimate, context reconstruction or persistence. Only
stored evidence is expanded; missing build inventories remain unknown.
"""
from datetime import date
from app.domains.planning.contracts import context_fingerprint
from app.domains.planning.weekly_intent import PlanningIntentShadowReport
from app.domains.planning.unified_evaluation import IntentBuildSnapshot, BuiltIntentWorkout

from app.domains.planning.unified_evaluation import assemble_week_evaluation
from app.domains.planning.intent_outcome import reconcile_intent_outcome
from app.domains.planning.load_outcome import reconcile_load
from app.domains.planning.unified_diagnostics import generate_unified_diagnostics


def configured_policy(settings):
    if not settings.hybrid_volume_enabled:
        return "LEGACY"
    return {"recent":"HYBRID_VOLUME_V1", "multi":"HYBRID_VOLUME_V2",
            "continuity":"HYBRID_VOLUME_V3", "progressive":"HYBRID_VOLUME_V4", "recovery":"HYBRID_VOLUME_V5"}[settings.hybrid_volume_policy]


def stored_policy(row, evidence):
    if (evidence and evidence.get("artifact_fingerprint") == row.artifact_fingerprint
            and evidence.get("athlete_id") == str(row.athlete_profile_id)
            and "policy" in evidence
            and context_fingerprint({k:v for k,v in evidence.items() if k != "snapshot"}) == evidence.get("snapshot")):
        return evidence["policy"]
    structure = row.artifact.get("structural_planning")
    if structure:
        for week in structure.get("weeks", ()):
            for session in week.get("intent", {}).get("session_intents", ()):
                for decision in session.get("progression", {}).get("decisions", ()):
                    if decision["code"].startswith("HYBRID_VOLUME_"):
                        return decision["code"]
    return None


def capture_preview_evidence(artifact, shadow, drafts=None, *, policy=None, automatic=False):
    """Called by the generating producer only; never backfills an old preview."""
    if (shadow.athlete_id, shadow.context_fingerprint, shadow.plan_fingerprint) != (artifact.athlete_id, artifact.context_fingerprint, artifact.session_plan.fingerprint):
        raise ValueError("CAPTURE_SCOPE_MISMATCH")
    captures = {}
    for row, week in zip(shadow.weeks, artifact.session_plan.weeks, strict=True):
        records = []
        for observation in row.comparison.actual_placement:
            if observation.intent_id is None:
                continue
            matches = [i for i, pair in enumerate(artifact.sessions) if pair.prescription.date == observation.date
                and pair.prescription.discipline == observation.sport and pair.prescription.session_type.value == observation.role
                and pair.prescription.target_duration_minutes == observation.target_duration_minutes
                and pair.prescription.target_load == observation.allocated_load]
            if len(matches) != 1:
                raise ValueError("CAPTURE_WORKOUT_REFERENCE_AMBIGUOUS")
            index = matches[0]
            records.append({"intent_id":observation.intent_id, "artifact_index":index,
                            "fingerprint":artifact.sessions[index].workout.fingerprint})
        linked = {r["intent_id"] for r in records}
        for intended in row.intent.session_intents:
            if intended.intent_id not in linked and drafts and intended.intent_id in drafts:
                records.append({"intent_id":intended.intent_id,"workout":drafts[intended.intent_id].model_dump(mode="json")})
        captures[week.week_start.isoformat()] = {"records":records,
            "unassigned":sum(d.code == "MISSING_ROLE" for d in row.comparison.discrepancies)}
    data = {"version":1,"athlete_id":str(artifact.athlete_id),"artifact_fingerprint":artifact.fingerprint,
        "context_fingerprint":artifact.context_fingerprint,"plan_fingerprint":artifact.session_plan.fingerprint,
        "intent_report":shadow.model_dump(mode="json"),"weeks":captures}
    if policy:
        data["policy"] = policy
        data["automatic_frequency"] = automatic
    return {**data,"snapshot":context_fingerprint(data)}


def capture_distribution(artifact, context, config, shadow, payload, *, candidates=None):
    """Bind both calendars to the same intent. Never transfer effective workout receipts."""
    from app.domains.planning.distribution_review import review

    def evaluate(candidate, validation):
        if candidates is not None:
            candidates.append(candidate)
        def read(role, week):
            return assemble_week_evaluation(artifact, candidate.week_start, route="distribution_v1",
                intent_shadow=shadow, calendar=role, candidate=week, calendar_validation=validation)

        baseline = read("EXPERIMENTAL_REFERENCE", None)
        proposed = read("EXPERIMENTAL_CANDIDATE", candidate)
        def quantities(report):
            return {q.name:(q.state,q.value) for q in report.quantities if q.name in {
                "intended_frequency","assigned_frequency","assigned_duration","assigned_load"}}
        if quantities(baseline) != quantities(proposed):
            raise ValueError("DISTRIBUTION_EVALUATION_MISMATCH")
        return {"reference":baseline.fingerprint, "candidate":proposed.fingerprint,
                "missing":list(proposed.missing), "activation_authorized":False}

    data = {k:v for k,v in payload.items() if k != "snapshot"}
    data["distribution"] = review(artifact, context, config, evaluate=evaluate)
    return {**data, "snapshot":context_fingerprint(data)}


def decode_preview_evidence(artifact, payload):
    if payload is None:
        return None, {}
    data = {k:v for k,v in payload.items() if k != "snapshot"}
    if (payload.get("snapshot") != context_fingerprint(data) or payload.get("version") != 1
            or (payload.get("athlete_id"),payload.get("artifact_fingerprint"),payload.get("context_fingerprint"),payload.get("plan_fingerprint")) !=
               (str(artifact.athlete_id),artifact.fingerprint,artifact.context_fingerprint,artifact.session_plan.fingerprint)):
        raise ValueError("OBSERVATION_EVIDENCE_SCOPE_MISMATCH")
    shadow = PlanningIntentShadowReport.model_validate(payload["intent_report"])
    if (shadow.athlete_id,shadow.context_fingerprint,shadow.plan_fingerprint) != (artifact.athlete_id,artifact.context_fingerprint,artifact.session_plan.fingerprint):
        raise ValueError("OBSERVATION_INTENT_SCOPE_MISMATCH")
    if tuple(r.intent.week_start for r in shadow.weeks) != tuple(w.week_start for w in artifact.session_plan.weeks):
        raise ValueError("OBSERVATION_HORIZON_MISMATCH")
    inventories = {}
    for row in shadow.weeks:
        structural = next((r.intent for r in artifact.structural_planning.weeks if r.intent.week_start == row.intent.week_start),None) if artifact.structural_planning else None
        if structural is not None and row.intent != structural:
            raise ValueError("OBSERVATION_STRUCTURAL_INTENT_MISMATCH")
        records = []
        capture = payload["weeks"][row.intent.week_start.isoformat()]
        for record in capture["records"]:
            if "artifact_index" in record:
                index = record["artifact_index"]
                if not isinstance(index,int) or index < 0 or index >= len(artifact.sessions):
                    raise ValueError("OBSERVATION_WORKOUT_INDEX")
                pair = artifact.sessions[index]
                observation = next((o for o in row.comparison.actual_placement if o.intent_id == record["intent_id"]),None)
                if (pair.workout.fingerprint != record["fingerprint"] or observation is None or
                        (pair.prescription.date,pair.prescription.discipline,pair.prescription.session_type.value,pair.prescription.target_duration_minutes,pair.prescription.target_load) !=
                        (observation.date,observation.sport,observation.role,observation.target_duration_minutes,observation.allocated_load)):
                    raise ValueError("OBSERVATION_WORKOUT_BINDING_MISMATCH")
                workout = pair.workout
            else:
                workout = record["workout"]
            records.append(BuiltIntentWorkout.model_validate({"intent_id":record["intent_id"],"workout":workout}))
        ids = [r.intent_id for r in records]
        if len(set(ids)) != len(ids) or not set(ids) <= {s.intent_id for s in row.intent.session_intents}:
            raise ValueError("OBSERVATION_BUILD_PARTITION")
        for record in records:
            desired = next(s for s in row.intent.session_intents if s.intent_id == record.intent_id)
            if (record.workout.context_fingerprint != artifact.context_fingerprint
                    or record.workout.session_type.value != desired.role
                    or (record.workout.buildable and record.workout.sport != desired.sport)):
                raise ValueError("OBSERVATION_BUILD_SCOPE_MISMATCH")
        if capture["unassigned"] != sum(d.code == "MISSING_ROLE" for d in row.comparison.discrepancies):
            raise ValueError("OBSERVATION_UNASSIGNED_COUNT")
        inventories[row.intent.week_start] = IntentBuildSnapshot(athlete_id=artifact.athlete_id,
            context_fingerprint=artifact.context_fingerprint,week_start=row.intent.week_start,
            intent_snapshot=context_fingerprint(row.intent),complete=True,records=tuple(records))
    return shadow, inventories


def _multi_explanation(data, first):
    parts = []
    if first:
        recent = (f"{data['weekly']} min semanales, {data['frequency']} sesiones y largo de {data['long']} min"
                  if data["weekly"] is not None else "sin semanas observadas")
        parts.append(f"28 días · {data['active']}/4 semanas con actividad. Medianas por separado: {recent}.")
        parts.append(f"Semanas con al menos {data['requested']} sesiones: {data['matches90']} en 90 días, "
                     f"{data['matches180']} en el tramo anterior hasta 180 y {data['matches365']} hasta 365.")
        if data["medium"] is not None:
            parts.append(f"En las comparables de 90 días, mediana de {data['medium']} min.")
        if data["actual_count"] < data["requested"]:
            parts.append("Se reserva el tiempo de las sesiones omitidas por fase o calendario.")
        if not data["reliable"]:
            parts.append("Sin continuidad reciente suficiente. Se usa la duración clásica. La experiencia anterior no acredita capacidad actual.")
        else:
            parts.append(f"Bloque {data['block']} · referencia semanal de {data['allowance']} min.")
            if data["conflict"]:
                parts.append(f"Conflicto: la frecuencia habitual de {data['requested']} sesiones de al menos {data['minimum']} min supera esa referencia.")
            elif data["supported"] is None:
                parts.append("Faltan semanas comparables para progresar entre bloques.")
            elif data["allowance"] > data["weekly"]:
                parts.append(f"Progresión limitada por la referencia de {data['supported']} min. No implica adaptación comprobada.")
            else:
                parts.append("Se mantiene el punto de partida sin añadir minutos por frecuencia.")
    if first:
        if data["deload"]:
            parts.append("Descarga. Se conserva la reducción del largo sin transferir sus minutos.")
        elif data["protected"]:
            parts.append("Semana con restricciones de fase, disponibilidad o recuperación.")
    previous = data["previous"]
    if previous is not None:
        action = "Progresa" if data["minutes"] > previous else "Disminuye" if data["minutes"] < previous else "Se mantiene"
        parts.append(f"{action} respecto al largo anterior de {previous} min.")
        if data["reliable"]:
            parts.append(f"Límite histórico del largo de {data['long_limit']} min antes de reservar los complementos.")
    if data["minutes"] < data["reference"]:
        parts.append("Reducción por reparto del volumen observado.")
    elif data["minutes"] > data["reference"]:
        parts.append("Ampliación respaldada por duración y frecuencia recientes.")
    else:
        parts.append("Se conserva la duración del rol.")
    return f"{data['reference']} → {data['minutes']} min. " + " ".join(parts)


def continuity_explanation(d, first):
    messages = {
        "UNKNOWN":"Sin registros utilizables en un año. Solo se reserva el mínimo del plan.",
        "STALE":"Más de cuatro semanas sin registros. Capacidad actual incierta, se reserva el mínimo.",
        "SPARSE":"Pocas semanas observadas. Se limita el volumen a lo observado recientemente.",
        "RETURN":"Registros tras una pausa de más de cuatro semanas. Se limita el regreso a la última semana y la mediana.",
        "GAP":"Faltan registros esta semana. Se conserva la referencia anterior sin añadir progresión.",
        "DIVERGENT":"El volumen reciente supera las semanas comparables. Se suspende el aumento.",
        "STABLE":"Hay continuidad reciente. Solo se progresa entre bloques con semanas comparables.",
    }
    parts = []
    if first:
        counts = " / ".join(str(d[f"days{n}"]) for n in (7,28,90,180,365))
        parts.extend([messages[d["state"]], f"Actividades en 7, 28, 90, 180 y 365 días respectivamente · {counts}."])
        if d["last"]:
            parts.append(f"Último registro hace {d['last']} días. {d['anchored_active']} de las cuatro semanas cerradas hace {d['anchor']} días con actividad.")
        if d["anchored_active"] == 1 and d["state"] != "STALE":
            parts.append("Una única semana no establece una duración habitual. Solo se reserva el mínimo.")
        if d["anchor"] != d["last"]:
            parts.append("La actividad más reciente sin distancia confirma continuidad. Su semana aún está abierta y no modifica la mediana.")
        if d["time_only"]:
            parts.append(f"{d['time_only']} registros sin distancia solo aportan tiempo.")
        parts.append(f"Referencia semanal de {d['allowance']} min. Se reservan {d['minimum']} min por sesión habitual.")
        if d["conflict"]:
            parts.append("Conflicto entre frecuencia y volumen observado. Los mínimos superan la referencia.")
        if d["deload"] or d["protected"]:
            parts.append("Se mantienen los límites de descarga, fase y calendario.")
        elif d["supported"] is not None:
            parts.append(f"Referencia de semanas comparables para progresar · {d['supported']} min.")
        else:
            parts.append("No hay suficientes semanas comparables para aumentar el volumen.")
    if d["previous"]:
        verb = "Sube" if d["minutes"] > d["previous"] else "Baja" if d["minutes"] < d["previous"] else "Se mantiene"
        parts.append(f"{verb} respecto al largo anterior de {d['previous']} min.")
    if d["minutes"] < d["reference"]:
        parts.append("Limita el reparto del tiempo observado entre las sesiones.")
    elif d["minutes"] > d["reference"]:
        parts.append("La frecuencia y la duración observadas permiten ampliar el rol.")
    else:
        parts.append("Se conserva la propuesta del rol dentro de los límites semanales.")
    return f"{d['reference']} → {d['minutes']} min. " + " ".join(parts)


def _work_summary(workout):
    if not workout.definition:
        return None
    parts = []
    for node in workout.definition.steps:
        repeated = node.kind == "repeat"
        for leaf in node.steps if repeated else (node,):
            if leaf.phase not in {"work", "drill", "recovery"} or not leaf.duration:
                continue
            duration = leaf.duration
            amount = f"{duration.meters} m" if duration.mode == "distance" else f"{duration.seconds} s"
            label = {"work":"trabajo", "drill":"técnica", "recovery":"recuperación"}[leaf.phase]
            factor = f"{node.repetitions} × " if repeated else ""
            parts.append(f"{label} {factor}{amount}")
    return ", ".join(parts)


def _projected_explanation(d, first, session, artifact, start):
    phases = {"BASE":"Construir resistencia y regularidad.",
              "BUILD":"Consolidar el trabajo de calidad.",
              "SPECIFIC":"Practicar esfuerzos de competición dentro de los límites actuales.",
              "MAINTENANCE":"Mantener lo trabajado sin otro incremento.",
              "TAPER":"Reducir fatiga antes de competir.",
              "RECOVERY":"Facilitar la recuperación."}
    parts = [f"Objetivo de {d['minutes']} min."]
    if first:
        parts.append(phases.get(d["phase"], "Respetar la fase y el calendario."))
        counts = " / ".join(str(d[f"days{n}"]) for n in (7,28,90,180,365))
        parts.append(f"Registros en 7, 28, 90, 180 y 365 días · {counts}.")
        parts.append(f"Referencia inicial de {d['anchored_weekly']} min por semana. "
                     f"Proyección de {d['allowance']} min con límite de {d['projected_ceiling']} min.")
        if d["deload"]:
            parts.append("Descarga. Se reduce el largo sin trasladar minutos a otra sesión.")
        elif d["hold"]:
            parts.append("El calendario o la fase restringen el aumento.")
        elif not d["has_goal"]:
            parts.append("Sin tramo objetivo aplicable. Se conserva el punto de partida.")
        elif d["state"] in {"UNKNOWN", "STALE", "RETURN", "SPARSE", "DIVERGENT"}:
            parts.append("Historial insuficiente, antiguo o contradictorio. Sin crecimiento adicional.")
        elif d["state"] == "GAP":
            parts.append("Faltan registros recientes. Se aplaza el crecimiento un bloque.")
        if d["margin"]:
            parts.append(f"Se reparten {d['margin']} min adicionales entre roles según semanas comparables.")
        elif not d["supported"]:
            parts.append("No hay suficientes semanas con la frecuencia solicitada para progresar.")
        if d["time_only"]:
            parts.append("Los registros sin distancia solo acreditan tiempo.")
        if d["conflict"]:
            parts.append("Los mínimos por sesión superan el volumen observado.")
        parts.append("El aumento previsto depende de completar y tolerar el trabajo. Revisa la evolución antes de avanzar.")
    if session.role.endswith("_LONG"):
        if d["steady_long"]:
            parts.append("Largo aeróbico por descarga o por tener otra sesión de calidad en la disciplina.")
        parts.append(f"El reparto reserva hasta {d['long_limit']} min para el largo, sujeto al paso previo y al objetivo.")
    elif d["minutes"] == d["minimum"]:
        parts.append("Se alcanza el mínimo al repartir el tiempo entre las sesiones.")
    elif d["minutes"] == d["reference"]:
        parts.append("Se mantiene el límite del rol y del tiempo disponible.")
    else:
        parts.append("La frecuencia y el reparto semanal limitan los minutos disponibles.")
    if artifact:
        same = [p for p in artifact.sessions if p.prescription.session_type.value == session.role]
        current = [p for p in same if p.prescription.weekly_budget_start == start
                   and p.prescription.target_duration_minutes == d["minutes"]]
        earlier = [p for p in same if p.prescription.weekly_budget_start < start]
        if len(current) == 1:
            work = _work_summary(current[0].workout)
            if work:
                parts.append(f"Ahora, {work}.")
                if earlier:
                    previous = max(earlier, key=lambda p:p.prescription.date)
                    before = _work_summary(previous.workout)
                    if before == work:
                        parts.append("Se mantiene la estructura de la última sesión de este tipo.")
                    elif before:
                        parts.append(f"En la anterior, {before}.")
        if session.role.endswith("_TEMPO") and d["minutes"] == 20:
            parts.append("Tempo breve. No cabe la serie completa del catálogo.")
    return " ".join(parts)


def duration_decisions(intent, artifact=None):
    """Render captured decisions only. Never infer history from the final workout."""
    messages = {
        "SPARSE": "Sin continuidad reciente suficiente. Se conserva la regla anterior.",
        "PROTECTED": "Semana parcial, fase protegida o moderación de carga. Se conserva la regla de fase.",
        "ROLE": "Se conserva la duración del trabajo de calidad, técnica o recuperación.",
        "DELOAD": "En descarga se conserva la duración habitual más corta.",
        "FREQUENCY": "La frecuencia supera la habitual. No se amplía la sesión ni se fuerza un recorte para encajarla.",
        "CONTINUITY": "El historial es inferior al largo anterior. Se conserva la propuesta previa para revisión.",
        "HISTORY_GAP": "El margen disponible no respalda más minutos. Revisa la diferencia con el historial.",
        "LONG": "Limitan el largo habitual, la fase, la progresión previa y el máximo de seguridad.",
        "ORDINARY": "Se reparte el volumen disponible tras reservar los demás roles.",
        "BOUND": "El reparto semanal o la disponibilidad limitan la duración.",
        "BUDGET": "El presupuesto no permite ampliar la duración. También se respeta el tiempo disponible.",
        "CONFLICT": "No hay margen suficiente para el mínimo. Se mantiene la propuesta previa para revisión.",
    }
    seen = set()
    for session in intent.session_intents:
        for decision in session.progression.decisions:
            if decision.code in {"HYBRID_VOLUME_V4", "HYBRID_VOLUME_V5"}:
                data = {v.name:v.value for v in decision.inputs}
                yield {"role":session.role, "explanation":_projected_explanation(
                    data, session.sport not in seen, session, artifact, intent.week_start)}
                seen.add(session.sport)
                continue
            if decision.code == "HYBRID_VOLUME_V3":
                data = {v.name: v.value for v in decision.inputs}
                yield {"role": session.role, "explanation": continuity_explanation(data, session.sport not in seen)}
                seen.add(session.sport)
                continue
            if decision.code == "HYBRID_VOLUME_V2":
                data = {v.name: v.value for v in decision.inputs}
                yield {"role": session.role, "explanation": _multi_explanation(data, session.sport not in seen)}
                seen.add(session.sport)
                continue
            if decision.code != "HYBRID_VOLUME_V1":
                continue
            data = {v.name: v.value for v in decision.inputs}
            text = (f"Referencia de esta semana {data['reference']} min → objetivo {data['minutes']} min. "
                    f"{messages[data['basis']]} Historial de 28 días, {data['active']} semanas con actividad.")
            if data["basis"] != "SPARSE":
                text += (f" Mediana semanal inferior de {data['weekly']} min en {data['frequency']} sesiones. "
                         f"Largo habitual de {data['long']} min.")
                if data["regular"] is not None:
                    text += f" Sesiones complementarias de {data['regular']} min."
            if data["conflict"]:
                text += " La frecuencia o los mínimos superan lo observado."
            yield {"role": session.role, "explanation": text}


def _season_notes(artifact, week, intent):
    """Explain stored seasonal evidence, including cross-week recovery."""
    season = artifact.season_structure
    if intent:
        for reason in intent.frequency_reasons:
            values = {v.name:v.value for v in reason.inputs}
            if reason.code == "V5_CALENDAR":
                if any(s.role.endswith("_RECOVERY") for s in intent.session_intents):
                    yield "Los roles de recuperación se limitan al mínimo de duración y trabajo suave continuo, incluso en taper."
                if intent.competition_sessions:
                    yield "La separación mínima entre sesiones clave también protege la víspera de la competición."
            if reason.code == "V5_PROTECTION":
                option = "Solo bicicleta de recuperación suave si encaja." if values["active"] else "Descanso reservado."
                basis = {"observed_day":"carga diaria observada", "projected":"proyección sin carga real",
                         "unconfirmed":"participación sin confirmar", "completed_unknown_load":"carga incompleta"}[values["basis"]]
                demand = {"unknown":"sin referencia", "within_history":"distancias dentro del historial",
                          "above_history":"por encima del historial", "negative_form":"forma negativa"}[values["demand"]]
                yield (f"Recuperación poscompetición {values['day']} tras {values['event']} ({values['priority']}). "
                       f"{option} {basis} · {demand}.")
            if reason.code == "V5_KEEP_MIX":
                yield "Se conserva el reparto anterior. Un punto de reparto puede invertir el cambio y el historial no favorece la alternativa."
            if reason.code == "V5_CHANGE_MIX":
                yield f"Cambio de {values['loser']} a {values['winner']} por peso objetivo o frecuencia histórica."
            if reason.code == "V5_RECOVERY_ROLE":
                yield "La bicicleta de resistencia pasa a recuperación suave, sin activaciones y con duración mínima."
            if reason.code == "V5_NO_REFILL":
                yield "Se reduce la fuerza en taper sin sustituirla por otro deporte."
    if len(season.goals) < 2:
        return
    if intent:
        reasons = {r.code for r in intent.frequency_reasons}
        if "CUSTOM_HABITUAL_FREQUENCIES" in reasons:
            yield ("Reparto personalizado por disciplina. Las semanas parciales y el límite "
                   "de fuerza en taper pueden modificar el reparto habitual.")
        elif "ACTIVE_SPORT_SEED" in reasons and ("V5_CALENDAR" not in reasons or intent.frequency_source != "legacy"):
            yield (f"Total elegido de {intent.requested_sessions} sesiones. El reparto por deporte es automático. "
                   "Se reserva fuerza y se priorizan los deportes según su peso entre los objetivos "
                   "pendientes y las sesiones ya previstas. Al pasar una prueba puede cambiar el reparto.")
        elif intent.frequency_source == "legacy":
            yield "Frecuencia y reparto automáticos. La composición puede variar entre objetivos."
    if any(s.discipline == "competition" for s in week.sessions):
        yield ("La competición ocupa una plaza. La estimación de los entrenamientos no incluye "
               "su esfuerzo real, que sigue sin conocerse.")
    recovery = [block for block in season.blocks if block.phase.value == "RECOVERY"
                and block.start_date <= week.week_end and block.end_date >= week.week_start]
    for block in recovery:
        yield (f"Recuperación poscompetición del {block.start_date:%d/%m} al {block.end_date:%d/%m}. "
               "La fase semanal puede diferir de la del día.")
        for pair in artifact.sessions:
            session = pair.prescription
            if (session.weekly_budget_start != week.week_start or session.discipline == "competition"
                    or not block.start_date <= session.date <= block.end_date):
                continue
            definition = pair.workout.definition
            repeats = definition and any(node.kind == "repeat" for node in definition.steps)
            detail = " Incluye repeticiones." if repeats else ""
            yield (f"Revisa la sesión del {session.date:%d/%m} de {session.target_duration_minutes} min "
                   f"en recuperación.{detail} La tolerancia tras la prueba aún no se ha observado.")
    if (intent and intent.phase == "BASE"
            and any(g.date < week.week_start for g in season.goals)
            and any(g.date > week.week_end for g in season.goals)):
        yield ("La fase de base responde al tiempo hasta el objetivo siguiente. "
               "El plan previo no demuestra entrenamientos completados ni una mejora de capacidad.")


def unplaced_receipt(evaluation, outcome, built):
    from app.domains.planning.load_outcome import SuppliedWorkoutLoad, UnassignedLoadEvidence
    from app.domains.planning.prescribed_load import estimate_prescribed_load

    if built is None:
        return None
    drafts = {r.intent_id: r.workout for r in built.records}
    records = []
    for row in outcome.sessions:
        if row.placement == "UNASSIGNED" and row.construction == "BUILT":
            draft = drafts.get(row.intent_id)
            if draft and draft.buildable:
                records.append(SuppliedWorkoutLoad(intent_id=row.intent_id, workout_fingerprint=draft.fingerprint,
                    workout_snapshot=context_fingerprint(draft), estimate=estimate_prescribed_load(draft.definition)))
    if records:
        return UnassignedLoadEvidence(identity=evaluation.identity, evaluation_fingerprint=evaluation.fingerprint,
            outcome_fingerprint=outcome.fingerprint, build_snapshot=context_fingerprint(built), records=tuple(records))
    return None


def observe_preview(artifact, week_start: date | None = None, *, evidence=None, calibration_history=None):
    shadow, inventories = decode_preview_evidence(artifact,evidence)
    weeks=artifact.session_plan.weeks
    structural={r.intent.week_start:r for r in artifact.structural_planning.weeks} if artifact.structural_planning else {}
    assigned=sum(s.discipline!="competition" for w in weeks for s in w.sessions)
    unassigned=sum(len(r.unplaced) for r in structural.values()) if len(structural)==len(weeks) else None
    summary={"weeks":len(weeks),"phases":sorted({s.phase.value for w in weeks for s in w.sessions}),
        "planned":sum(r.intended_sessions for r in structural.values()) if len(structural)==len(weeks) else None,
        "assigned":assigned,"unassigned":unassigned,
        "constructed":sum(r.generated_workout_count for r in structural.values()) if len(structural)==len(weeks) and all(r.generated_workout_count is not None for r in structural.values()) else None,
        "week_starts":[w.week_start.isoformat() for w in weeks]}
    if shadow is not None:
        summary.update(planned=sum(r.intent.resolved_sessions for r in shadow.weeks),
            constructed=sum(r.workout.buildable for inventory in inventories.values() for r in inventory.records),
            unassigned=sum(r["unassigned"] for r in evidence["weeks"].values()))
    result={"status":"PARTIAL" if weeks else "UNAVAILABLE","fingerprint":artifact.fingerprint,"summary":summary,"week":None,
        "message":"Evaluación informativa de la planificación. Los datos no disponibles no implican cumplimiento."}
    if week_start is None:return result
    week=next((w for w in weeks if w.week_start==week_start),None)
    if week is None:return {**result,"status":"UNAVAILABLE","message":"Esta semana no pertenece a la vista previa."}
    intent=structural[week_start].intent if week_start in structural else None
    if shadow is not None:
        intent=next(r.intent for r in shadow.weeks if r.intent.week_start == week_start)
    evaluation=assemble_week_evaluation(artifact,week_start,route="preview_observation/effective",
        intent_shadow=shadow,built=inventories.get(week_start))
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
    legacy_load=next((w for w in artifact.load_reconciliation.weeks if w.week_start == week_start),None) if artifact.load_reconciliation else None
    load_values.update(quality=legacy_load.quality if legacy_load else None,
        coverage=legacy_load.coverage if legacy_load else None,
        methods=sorted({m for s in legacy_load.sessions for m in s.prescribed_load_estimate.methods}) if legacy_load else [],
        unit="puntos de carga")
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
        "phase":intent.phase if intent else None,"habitual_sessions":intent.requested_sessions if intent else None,
        "horizon_days":sum(e.value for e in intent.phase_exposure) if intent else None,
        "planned":quantity("intended_frequency"),"constructed":quantity("built_frequency"),"assigned":quantity("assigned_frequency"),
        "unassigned":quantity("unassigned_frequency"),"duration_minutes":quantity("assigned_duration"),"disciplines":disciplines,
        "load":load_values,"differences":differences,"notices":notices,
        "limitations":["Algunas correspondencias u objetivos no están disponibles."] if partial else [],
        "load_note":"La estimación procede del entrenamiento prescrito, no de actividad realizada. Conserva la incertidumbre del método."})
    if intent and (decisions := list(duration_decisions(intent, artifact))):
        result["week"]["duration_decisions"] = decisions
    if legacy_load:
        for entry in legacy_load.sessions:
            if entry.prescribed_load_estimate.coverage == "PARTIAL":
                result["week"]["limitations"].append(
                    "Estimación parcial. Hay tramos sin referencia completa de intensidad.")
    for pair in artifact.sessions:
        if pair.prescription.weekly_budget_start != week_start:
            continue
        if (pair.prescription.session_type.value in {"BIKE_TEMPO", "BIKE_THRESHOLD", "BIKE_INTERVAL",
                "RUN_TEMPO", "RUN_THRESHOLD", "RUN_INTERVAL"} and pair.workout.definition
                and any(node.kind != "repeat" and node.phase == "warmup" and node.target
                        and node.target.metric == "none" for node in pair.workout.definition.steps)):
            result["week"]["limitations"].append(
                "El tiempo disponible exige una versión corta del trabajo de calidad. "
                "La plantilla completa no cabe y algunos tramos solo indican duración.")
        if any(
                w.code.value == "WORKOUT_TEMPLATE_MINIMUM_CONSTRAINT" for w in pair.workout.warnings):
            result["week"]["limitations"].append(
                "La plantilla completa no cabe en el tiempo disponible.")
    if legacy_load and legacy_load.quality != "MEDIUM":
        result["week"]["load_note"] += " Calidad baja o insuficiente: la tolerancia del 15 % no certifica equivalencia ni sobrecarga fisiológica."
    if calibration_history is not None and legacy_load:
        if calibration_history.athlete_id != artifact.athlete_id or calibration_history.cutoff > artifact.plan_start:
            raise ValueError("CALIBRATION_SCOPE_MISMATCH")
        from app.domains.planning.load_calibration import review
        inventory = inventories.get(week_start)
        receipt = unplaced_receipt(evaluation, outcome, inventory)
        detail = reconcile_load(evaluation, outcome, artifact=artifact, intent=intent, week=week,
            built=inventory, unassigned_estimates=receipt) if receipt else loads
        measures = {(m.subject, m.name): m.value for m in detail.measures}
        partial = {m.name: m.known_subtotal for m in detail.measures
                   if m.subject == "week" and m.coverage == "PARTIAL"}
        result["week"]["calibration"] = review(calibration_history, legacy_load, measures, partial).model_dump(mode="json")
    if legacy_load and legacy_load.within_tolerance is False:
        result["week"]["limitations"].append("El volumen prescrito y el presupuesto histórico no coinciden según la estimación vigente. Las duraciones siguen las políticas de volumen e historial; la asignación de puntos no ajusta automáticamente esos minutos.")
    if intent and any(r.code.startswith("V5_") for r in intent.frequency_reasons) and week_start in structural:
        omissions = {
            "NO_FEASIBLE_DAY_WITH_RECOVERY_AND_AVAILABILITY": "sin hueco compatible con recuperación, separación y disponibilidad",
            "NO_FEASIBLE_DAY_FOR_DURATION_COMPATIBILITY_AND_AVAILABILITY": "sin hueco compatible con duración, separación y disponibilidad",
            "WEEKLY_LIMIT_INCLUDING_COMPETITION": "la competición ocupa una plaza del máximo semanal",
            "MAX_WEEKLY_SESSIONS": "máximo semanal alcanzado",
        }
        result["week"]["limitations"].extend(
            f"Sin asignar {u.session.role} · {omissions.get(u.reason, u.reason)}" for u in structural[week_start].unplaced)
    result["week"]["limitations"].extend(_season_notes(artifact, week, intent))
    result["week"]["limitations"] = list(dict.fromkeys(result["week"]["limitations"]))
    if shadow is not None:
        result["week"]["unassigned"]=evidence["weeks"][week_start.isoformat()]["unassigned"]
        result["week"]["constructed"]=sum(r.workout.buildable for r in inventories[week_start].records)
    return result
