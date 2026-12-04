# Bloque 7.1 — Unified Planning Evaluation: auditoría y contrato mínimo shadow

## 1. Alcance original

La sección M de `coherent-weekly-planning-engine-design.md` define el 7 como **Evaluación única**: intent vs final, warnings derivados, trade-offs y conciliación de carga con incertidumbre. Exige avisos vigentes y no presentar review/unknown como cumplimiento certificado. El 8 reserva la comparación del horizonte y la activación por versión/flag tras revisión. Se contrastan `block7-planning-preparation.md`, `block6-final-summary.md`, `block6-implementation-design.md`, `block6-5-delivery.md` y `block4b-final-summary.md`; sus límites siguen vigentes.

Este primer incremento audita fuentes y añade un contrato interno con ensamblador puro opt-in. No sustituye evaluadores, genera nuevos warnings, ajusta carga o decide calendarios. No hay integración con la aplicación productiva. La ejecución de auditoría local es el primer consumidor shadow.

## 2. Auditoría de fuentes

Rutas de dominio relativas a `backend/app/domains/planning/`, salvo indicación. **A** identifica autoridad para la semántica indicada; **D**, representación derivada; ninguna fuente de planificación es actividad observada. Las unidades de carga conservan la escala de los calculadores existentes, sin equivalencia nueva entre deportes, minutos o shares.

| Archivo y contrato | Responsabilidad / semántica | Unidad | Procedencia | Cobertura | Momento | Duplicidades | Contradicciones posibles | Limitación |
|---|---|---|---|---|---|---|---|---|
| `contracts.py`: PlanningContext, PlanningGoal, preferencias | A: objetivos, atleta, horizonte, disponibilidad e input congelado | fecha, m, min, sesiones | ensamblador de contexto; fingerprint | snapshot declarado; actividad exterior incompleta | antes de temporada | request/preferencias y goals en artefacto | input/request pueden diferir en copias adaptadas | no es verdad completa del mundo real |
| `season_structure.py`: SeasonStructure, fases y metas | D: fase, prioridad, competición y exposición | días, fechas, proporción | reglas existentes y goals | horizonte generado | antes del presupuesto | fase en intent, presupuesto y prescripción | semana puede contener fases distintas | fase dominante no representa todos los días |
| `weekly_budget.py`: LoadBaseline | D: referencia histórica de carga/minutos | carga, min, carga/min | ventanas, muestras, mediana y política actual | ventanas/muestras declaradas | antes del presupuesto | historical_* en intents | known_zero y unknown son distintos | BudgetConfidence no es confianza estadística calibrada |
| `weekly_budget.py`: WeeklyTrainingBudget / DisciplineBudget | A: presupuesto, rango, shares y capacidad previos a generar | carga, min disponibles, sesiones | baseline y ajustes de fase/capacidad/competición | semana, a veces parcial | antes de composición | intent.weekly_load_budget; week.budget_target_load | suma asignada puede diferir del target | share de carga no es volumen; capacidad agregada no prueba colocación |
| `weekly_intent.py`: WeeklyPlanningIntent | A explícita de frecuencia/composición; D observacional para NULL | sesiones, carga, min opcionales | `_explicit_frequency`, necesidades y trazas existentes | semana/contexto | antes de construir | StructuralWeekResult e informes shadow | requested/adjusted/resolved tienen significados distintos | target TOTAL incluye fuerza; competición aparte |
| Mismo archivo: SportCompositionIntent, GoalIntentContext | A de composición explícita; vínculo a metas | sesiones, share, carga, min opcionales | Weekly Intent y objetivos/segmentos | por deporte/meta | antes de construir | DisciplineBudget y Volume Intent | share != minutos; categoría != siempre deporte único | no inventar distancia objetivo por sesión ni brick |
| Mismo archivo: SessionIntent / DurationTrace | A de lista prevista; D de asignación/progresión previa | minutos, carga, ordinal | reglas `_needs`/`_duration`, historia y caps capturados | sesiones previstas de la semana | antes de receta/distribución | campos de SessionPrescription y RoleVolumeIntent | minutos propuestos, capped y finales no intercambiables | intent_id no se persiste en cada workout final |
| `intent_workouts.py`: IntentWorkoutBuild | A: inventario de drafts efectivamente intentados por intent_id | draft, conteo | `prepare`; builder existente | explícita; inventario local efímero | antes de distribución; finish después | generated_workout_count agregado | intento de build != buildable; ausencia final != no construido | diccionario no sobrevive al artefacto; no se reconstruye por suposición |
| `workout_builder.py`: StructuredWorkoutDraft; `models.py`: definición | A: contenido prescrito construido, buildable y avisos | segundos, m, reps, series, targets | catálogos, capacidades, ancla y configuración | receta, no ejecución observada | prepare o builder legacy; binding en finish | PreviewSessionArtifact referencia prescripción + draft | duración de pasos y duración nominal pueden diferir | no inferir tempo, transición o duración independiente de allocated_seconds |
| `session_planning.py`: SessionPrescription | A: sesión planificada con carga/duración asignadas | min, carga | necesidad/intent, rango, fase y placement | prescripción colocada o seed explícito | antes/después de distribución | SessionIntent y artefacto | fecha movida no debe cambiar receta/progresión | sin ID persistente de intent; competición sin carga/tiempo estimados |
| Mismo archivo: WeeklySessionPlan / SessionPlan | A: resultado efectivo; D: sumas, delta y warnings | sesiones, fechas, min, carga | construcción/finalización y distribución | horizonte colocado | después de colocar | calendario del artefacto y reports | planned_load vs budget_target_load no es error de estimador | no contiene inventario completo de workouts no colocados |
| `weekly_intent.py`: StructuralWeekResult / UnplacedSessionIntent | D: partición de intenciones colocadas/no colocadas y motivos | sesiones, IDs, días | comparación/matching y resultados del adaptador | explícita; no siempre NULL | finalización | generación/frecuencia en comparison y warnings | generated, generated_workout_count y placed son distintos | conteo agregado de build no prueba vínculo individual |
| Mismo archivo: WeeklyIntentComparison / PlanningIntentShadowReport | D: intención vs calendario final; estado, discrepancias y matching | sesiones, min, carga y códigos | `compare_weekly_intent` | plan_fingerprint + atleta/contexto/semana | después de colocar | frecuencia/duración/preferencias evaluadas en otras capas | actual_* significa planificado, no observado | matching por atributos/orden, no prueba de identidad física |
| `volume_intent.py`: WeeklyVolumeIntent / RoleVolumeIntent | D; A de duración endurance en 4A mediante activación existente | minutos | suma bottom-up de políticas previas | roles precolocación | antes de construir | Weekly Intent proyectado | proyección añade razones; no es siempre el mismo objeto | objetivo independiente top-down no existe; fuerza legacy |
| Mismo archivo: WeeklyVolumeComparison / VolumeShadowReport | D: volumen prescrito y conocido, capacidad, pérdidas | min, carga estimada referenciada | `VolumeShadowBuild.finish`, drafts y reconciliación | roles y semana del contexto | después de construir/colocar | carga/duración de otras proyecciones | total numérico puede existir pese a sesiones unplaced | no lleva fingerprint del resultado; requiere binding explícito del productor para reutilizarse |
| `prescribed_load.py`: PrescribedLoadEstimate | D: estimación del workout | carga e intervalo; segundos cubiertos | calculadores existentes, extremos y midpoint existentes | COMPLETE/PARTIAL/UNAVAILABLE; MEDIUM/LOW | dentro de reconciliación | VolumeComparison copia carga; diagnósticos por sesión | target RPE != esfuerzo observado; fallback duration-only | value puede existir con cobertura PARTIAL; no certifica total |
| Mismo archivo: Weekly/PlannedLoadReconciliation | D: asignada, estimada y comparación estimada vs presupuesto | carga, porcentaje, tolerancia | `reconcile_plan_load` | entrenamientos colocados, excluye competición | artefacto y reconstrucción al aceptar | week.load_delta y warnings hablan de otras magnitudes | variance aquí es estimada menos presupuesto, no estimada menos asignada | no estima workouts unplaced sin drafts; no confianza bloqueante actual |
| `weekly_distribution.py`, `session_compatibility.py` | A de colocación efectiva actual; hard/soft y parejas existentes | fecha, min, plazas, vector score | buscador acotado y política vigente | semana y vecinos suministrados | tras prescripción | validador/volumen revisan capacidad de nuevo | preferencia soft no es bloqueo hard | sin horario intradía ni brick combinado; límite no prueba imposibilidad |
| `calendar_search_diagnostics.py`, `calendar_search_context.py` | D: búsqueda, restricciones, dominios y cobertura | nodos, ramas, min/plazas, términos score | capturas de la llamada, sin segunda búsqueda | intento/input específico; no necesariamente calendario final | durante distribución | intentos completos y retenidos | input_week_fingerprint != necesariamente resultado final | report referencia plan; intento es evidencia histórica, no certificación del resultado |
| `calendar_coordination.py`, `calendar_candidate_validation.py` | D experimental: fijos, fronteras, propuesta, validez, fallback | fechas, minutos/plazas, score y códigos | capturas opt-in y evaluación 6.5 | reglas/ventanas conocidas; exterior partial/unknown | después de prescribir/generar | propuesta local y marco global de score | mejora local puede empeorar al cambiar vecinos | ready != aceptación; binding al hash JSON de referencia/candidato |
| `strength_intent.py`, `strength_timing*.py` | D shadow: estructura, inputs, intervalos disjuntos, cobertura y elegibilidad | reps/series, segundos min/max | snapshot ligado a workout/atleta y política 4B | temporal independiente partial en cohorte | después de workout inmutable | allocated_seconds legacy y minutos efectivos | subtotal independiente no es duración total ni evidencia de que cabe | 468 partial, cero elegibles/activaciones; no cambiar legacy |
| `preview.py`: TrainingPlanPreviewArtifact | A del snapshot construido; D de reports anexos | contratos anteriores | `build_preview_artifact` | plan/sesiones públicas y diagnósticos anexos | al finalizar | calendario, presupuesto, load y structural | fingerprint público excluye ciertos diagnósticos | el identificador shadow debe incluir snapshot completo |
| `application/planning_preview.py` | A de flujo/gate vigente; D de sidecars | contratos/códigos | último pase tras adaptación, reconstrucción y guard | preview verificado | generar, leer/aceptar | recompone reconciliación para no fiarse del cliente | primer pase puede quedar obsoleto tras adaptación | no usar report del primer pase con artefacto final; 7.1 no modifica servicio |

## 3. Mapa de evaluaciones existentes

| Evaluación | Mecanismo que se conserva | Reutilización 7.1 |
|---|---|---|
| Objetivo vs asignación | `WeeklySessionPlan.load_delta`, warnings/finalización en session_planning | referencia al resultado y sus campos; no nueva fórmula |
| Asignada vs estimada | ambas magnitudes en WeeklyLoadReconciliation; no comparación directa normalizada única | DEFERRED: no confundir variance existente con esta diferencia |
| Estimada vs presupuesto | `reconcile_plan_load`, reconciliation_state y tolerancia existente | referencia exacta; no recalcular ni cambiar gate |
| Frecuencia | `_explicit_frequency`, `compare_weekly_intent`, StructuralWeekResult y warnings | referencias y cantidades distintas requested/intended/assigned/built |
| Disponibilidad | presupuesto, `_place`, búsqueda, `validate_session_plan`, VolumeComparison | fuente y ámbito conservados; no segundo motor de reglas |
| No asignadas | StructuralWeekResult.unplaced y razones del adaptador | UNASSIGNED solo con evidencia explícita; sin report, UNKNOWN |
| Warnings | temporada, presupuesto, sesiones, `refresh_explicit_date_warnings`, drafts y comparaciones | referencias al snapshot vigente; no generador unificado nuevo |
| Distribución/contexto | capturas 6.2–6.4 y CalendarSearchReport | referencia a intentos del plan; no tratarlos como actividad observada |
| Candidatos | `validate_calendar_candidate`, cobertura, comparison_scope y fallback_required | binding a ambos hashes exactos; ninguna selección |
| Aceptación | `_reconstruct_artifact` y `PlanningPreviewLoadNotReconciledError` en aplicación | sin integración ni cambios de comportamiento |

## 4. Fuentes de verdad

El contexto es input; presupuesto, intención explícita, prescripción y workout gobiernan magnitudes diferentes. El calendario efectivo es SessionPlan dentro del artefacto. Los reports son evidencia derivada, no autoridades nuevas. El contrato 7.1 no se almacena en DB, no se añade a schemas públicos y no se consume desde generación/preview/aceptación. Los IDs nuevos son únicamente hashes diagnósticos privados.

## 5. Duplicidades y diferencias semánticas

La misma frecuencia aparece en preferencias, decisiones, intents, resultados y warnings. requested/adjusted/resolved/placed no se sustituyen. Reconciliación usa estimada menos presupuesto; `load_delta` usa asignada menos presupuesto. Unificar sus nombres sin distinguir semántica daría una comparación falsa. VolumeComparison replica valores de reconciliación y vuelve a comprobar duración/capacidad. La evaluación futura debe referenciar estas conclusiones sin sumarlas como pruebas independientes.

`WeeklyVolumeIntent.planning_intent` es una proyección con razones de volumen añadidas: exigir igualdad del objeto completo con el intent de origen rechazaría una derivación válida. 7.1 comprueba identidad/semana/contexto y la lista íntegra de SessionIntents, y exige un hash del resultado declarado por el productor. No afirma autenticidad externa de ese binding. Los hashes 6.5 proceden de `model_dump(mode="json")`; se usa esa convención exacta para su binding, sin cambiar el fingerprint público ni reinterpretar un hash de otra representación.

## 6. Contrato mínimo implementado

`unified_evaluation.py`: UnifiedWeekEvaluation contiene EvaluationIdentity, referencias SourceReference, cantidades EvaluationDatum, vínculos EvaluatedSession, referencias ExistingEvaluation, missing/limitations y fingerprint privado. Los valores conservan unidad, semántica, estado y cobertura. Los contratos opcionales IntentBuildSnapshot/BuiltIntentWorkout permiten aportar el inventario real de `IntentWorkoutBuild`; no lo fabrican a partir del conteo final.

`assemble_week_evaluation` recibe artefacto y fuentes ya calculadas. No llama estimadores, builders, comparadores deportivos ni búsqueda. Solo valida binding, construye referencias y cuenta/suma prescripciones disjuntas con datos conocidos. No devuelve modelos originales con diccionarios mutables: la salida es exclusivamente tuplas, modelos frozen y escalares. No hay caché global ni captura persistente; la memoización local de hashes no entra en identidad.

## 7. Identidad y vinculación

Atleta, context_fingerprint, semana completa, ruta explícita del productor, rol de calendario, fingerprint público del artefacto y hash del snapshot íntegro, hash de semana y hash de intent. Cada fuente tiene nombre/hash/ruta; cada asociación de sesión, referencia determinista por ámbito y intent_id o índice del resultado. El fingerprint privado incluye fuentes y conclusiones. No usa reloj, UUID aleatorio ni ID de memoria.

Se rechazan atleta/contexto/semana ajenos, IDs repetidos, partición estructural contradictoria, inventario de build extranjero, contenido de build/final distinto, workout ajeno, comparación obsoleta y reconciliación con filas de otra prescripción. La revisión de diagnóstico altera identidad privada aunque el fingerprint público permanezca igual. Una ruta declarada identifica el productor; no autentica por sí sola la procedencia externa.

## 8. Semántica

TARGET, PRESCRIPTION, ESTIMATE, PLANNING_RESULT, OBSERVED y DERIVED son categorías explícitas. Ningún entrenamiento únicamente planificado se llama realizado. `actual_*` de contratos anteriores se referencia como resultado planificado. La carga observada es UNKNOWN sin actividad observada. La duración de competición es NOT_APPLICABLE al estimador actual, no cero. Las duraciones efectivas referidas son prescripciones legacy, no tiempos medidos.

## 9. Información desconocida

KNOWN exige valor y referencia; UNKNOWN/NOT_APPLICABLE exigen valor None y razón. Un cero explícito es conocido. Una suma de duración nominal solo existe si todos sus entrenamientos tienen minutos. No se convierte una cobertura de carga parcial en total: workout_estimated_load se deja UNKNOWN salvo COMPLETE, conservando el subtotal existente con su cobertura y referencia a intervalo/calidad originales. No se crea un midpoint nuevo.

## 10. Conservación de sesiones

Una fila de linaje por intent y filas de resultado sin vínculo inequívoco; son vistas de asociación, no cantidades para sumar. ASSIGNED/UNASSIGNED/UNKNOWN se separa de BUILT/NOT_BUILT/UNKNOWN/NOT_APPLICABLE. Una no colocada puede estar construida; solo un inventario completo permite interpretar ausencia como NOT_BUILT. No hay estado excluida justificada porque los contratos inspeccionados no lo aportan como estado general inequívoco.

Se reutilizan observaciones ya calculadas para vincular fechas cuando existen, declarando que su matching sigue siendo por atributos. Si roles repetidos siguen siendo indistinguibles, se mantienen vínculos UNKNOWN y el conteo construido total UNKNOWN; assigned_frequency cuenta exclusivamente las prescripciones efectivas una vez. No se inventa ID persistente ni se obliga a un emparejamiento para cerrar números.

## 11. Carga e incertidumbre

Se referencian presupuesto, asignación, estimación, subtotal, cobertura y métodos existentes. Reconciliación conserva sus intervalos, calidad y warnings mediante referencias al snapshot. Los métodos actuales incluyen potencia/pace/CSS por extremos soportados, RPE de fuerza prescrito y fallback de duración. Su midpoint existente es evidencia de aquel estimador; 7.1 no lo recalcula ni lo trata como medida o confianza estadística. La carga estimada de unplaced es UNKNOWN sin evidencia ya calculada y vinculada; no se añaden estimadores o compensaciones.

## 12. Calendario global

EFFECTIVE, EXPERIMENTAL_REFERENCE y EXPERIMENTAL_CANDIDATE son ámbitos distintos. Los experimentales exigen CalendarCandidateValidation ligado a atleta/contexto/semana y hashes JSON de referencia/candidato. El candidato conserva su distribución, integridad, cobertura y fallback por referencia. No consume load/volume/search/working workouts del resultado efectivo como si fueran suyos; esas fuentes permanecen ausentes hasta aportar sus propios resultados vinculados en un incremento posterior. Sus intenciones comunes se conservan, sin afirmar satisfacción global.

## 13. Strength Timing

El informe temporal 4B.3 se referencia únicamente si coincide artefacto, workout, atleta y fecha. No se incorporan subtotales independientes a los minutos efectivos. La duración sigue legacy; el ensamblador no consume elegibilidad para decidir. Los replays comprueban además los reports de elegibilidad 4B.5 y las 468 partial, cero elegibles y cero activaciones previas. Una estimación de carga con coverage COMPLETE puede seguir usando duración legacy y calidad LOW: no implica estimación temporal independiente complete ni esfuerzo observado.

## 14. Ejemplos shadow

- Calendario explícito con todas las fuentes aportadas: intención de seis, seis asignadas y seis construidas cuando hay inventario completo y vínculo no ambiguo; carga estimada total UNKNOWN si solo es partial, con subtotal referenciado.
- Sesión no colocada con draft capturado: BUILT + UNASSIGNED. Sin inventario de build: UNKNOWN + UNASSIGNED. Inventario completo que no la contiene: NOT_BUILT + UNASSIGNED.
- Ruta NULL sin informe estructural: se pueden referenciar los intents observacionales capturados, pero no se infiere un inventario preconstruido ni una partición unplaced. Sin esos informes, intención/unplaced son UNKNOWN.
- Candidato de frontera con mejor score: referencia a su validación/fallback; no hereda carga reconciliada ni workout final del calendario efectivo y no se activa.

Los ejemplos son semánticos; las capturas detalladas por atleta/fecha permanecen privadas.

## 15. Cinco escenarios

Auditor `backend/scripts/audit_unified_evaluation.py`: reutiliza los workers 6.5, captura el último pase calculado y el inventario existente, ensambla evaluaciones separadas y compara bytes con baselines privados. No se conecta a servicios ni DB. VolumeShadowBuild no se capturaba en ese worker: su comparación queda ausente en lugar de recalcularla para fabricar completitud.

| Escenario congelado | Semanas | Previstas | Construidas | Asignadas | No asignadas | Candidatos separados |
|---|---:|---:|---:|---:|---|---:|
| current-null | 47 | 238 observacionales | 238 | 238 | UNKNOWN en las 47 semanas | 2 |
| current-target6 | 47 | 282 | 282 | 282 | 0 | 2 |
| reference-target6 | 49 | 294 | 294 | 294 | 0 | 1 |
| reference-race-cap | 49 | 294 | 294 | 293 | 1, construida | 1 |
| double-target6 | 47 | 282 | 282 | 282 | 0 | 2 |

239 evaluaciones efectivas y ocho de candidatos, separadas por identidad/ámbito. Los conteos de entrenamiento excluyen competición. Son escenarios solapados, no deportistas o semanas independientes para una inferencia estadística. En las 239 semanas hay presupuesto/carga asignada conocidos y una estimación existente de carga con cobertura COMPLETE; se conserva su calidad/método y no se extrapola a duración independiente de fuerza. Las magnitudes exactas por semana se mantienen en el JSON privado, no en documentación publicable.

Fuentes disponibles: artefacto, prescripciones/workouts finales, intención/comparación capturadas, reconciliación, búsqueda y política temporal; inventario por intent para las rutas estructurales. Ausentes: VolumeComparison capturada, actividad observada y fuentes construidas específicas del candidato. La ruta NULL carece además de partición estructural unplaced. Los ocho candidatos conservan el diagnóstico de cobertura insuficiente/fallback; sus cargas/workouts finales no se copian del efectivo. No se fabrica una evaluación completa.

## 16. Pruebas

36 pruebas nuevas: fuentes completas/parciales, unknown/cero/no aplicable, unidades/semánticas, construcción/colocación, identidad de atleta/semana/sesión, inventarios, duplicidad, ambigüedad, snapshots obsoletos, carga parcial, candidatos/fallback, legado de fuerza, determinismo, inmutabilidad y ausencia de consumidores productivos.

Validación final sobre copia aislada de HEAD más las tres fuentes Python nuevas, comprobadas byte a byte contra el working tree:

- Backend completo: **2.223 passed, 8 warnings, 366,38 s**; referencia 2.187 + 36 nuevas. Sin fallos, skips ni pruebas desactivadas. Los warnings son los existentes de dependencias, serialización y fixtures.
- Selección dirigida final: **229 passed**, un warning, 33,62 s: 153 existentes del bloque 6 + 36 nuevas + 40 de carga/reconciliación/guard/baseline. Incluye los oráculos exhaustivos pequeños existentes.
- Cuatro comparaciones sintéticas reproducibles correctas con el auditor consolidado 6.4.
- Cinco replays finales correctos: 239 evaluaciones efectivas y ocho de candidatos; **468 partial, cero elegibles, cero activaciones y cero cambios legacy**. Los ocho candidatos conservan la evidencia/fallback 6.5, con cinco mejores y tres peores sobre el marco común protegido.
- Compileall de aplicación/scripts de la copia y de las tres fuentes nuevas; `git diff --check`, whitespace/UTF-8 de archivos nuevos e identidad de fuentes probadas correctos. Configuración privada temporal de pruebas retirada.

El ajuste final hace NOT_EVALUABLE las comparaciones cuyo delta/resultado existente falta, aunque su fuente esté presente. Se repitieron suite completa, selección y replays después del ajuste; la primera ejecución correcta se conserva como evidencia previa, no como prueba de los bytes finales. Frontend/build no se repiten en 7.1: no hay contratos públicos, dependencias o interfaz afectados; sus cuatro cambios ajenos permanecen intactos.

## 17. Identidad protegida

Los cinco escenarios pasan la comparación de bytes completos de artefactos —incluidos workouts, calendario y fingerprints—, política temporal/elegibilidad, diagnósticos 6.3A, evolución 6.3B/6.4 y validaciones/detalles 6.5. Los resultados 7.1 tienen prefijo propio y nunca se insertan en esos informes. No se sobrescriben las evidencias originales; se trabaja en copia aislada. El manifiesto de cierre está en `backups/block7-1-validation/final-validation.json`; los datos detallados, en su `candidate2/informe/block7-1-*`, todos privados y excluidos de publicación.

## 18. Archivos

Únicamente nuevos: `backend/app/domains/planning/unified_evaluation.py`, `backend/tests/test_unified_evaluation.py`, `backend/scripts/audit_unified_evaluation.py` y este documento. Runners, configuración temporal y resultados detallados en `backups/block7-1-validation/` y su copia aislada, excluidos de publicación. Ningún archivo productivo anterior modificado.

## 19. Repositorio y preservación

Partida y HEAD final `cdacd28a6b887cae69a4edfbf70c2ecda6ee6519`, rama `sprint-0.8a-authentication`, índice vacío. **1.457 archivos originales verificados byte a byte**, incluidos los cuatro cambios frontend, los 36 históricos y evidencias privadas. Solo cuatro archivos nuevos de esta entrega; sin staging, commit o push. No datos reales, planes aceptados, migraciones, schemas/API públicos o preferencias modificadas. El entorno de pruebas usa únicamente PostgreSQL local verificado y bases desechables de fixtures. No se activa calendario experimental ni Strength Timing.

## 20. Limitaciones

No unifica warnings ni compara automáticamente todas las magnitudes; no aporta nuevo score, certificado global, forecast o medición de actividad. Los snapshots declarados requieren un productor confiable. No existe vínculo persistente intent/workout en todas las rutas; los casos ambiguos siguen desconocidos. Las referencias requieren conservar el snapshot fuente para expandir el detalle; no son un almacén persistente nuevo. Un candidato sin sus propias fuentes construidas no adquiere la evidencia del calendario base.

El fixture sintético simplificado tri sin historial adecuado produjo una receta de natación inválida durante el montaje inicial de las nuevas pruebas; se sustituyó por el fixture consolidado profile_context. No se cambió el builder ni se omitió la prueba. Se mantiene fuera de alcance corregir políticas de generación no relacionadas con este contrato. También se corrigieron en el ensamblador las convenciones de hash y binding de proyecciones detectadas por las pruebas.

## 21. Subdivisión definitiva propuesta

Se mantiene la numeración original del bloque 7; los incrementos siguientes son una propuesta técnica, no fases normativas adicionales:

1. Este 7.1: fuentes, identidad, contrato mínimo y ensamblador puro shadow.
2. Adaptador de comparaciones intención/final sobre fuentes vinculadas; completar conservación y tratamiento de unknown/unplaced sin decisiones nuevas.
3. Derivación única de warnings y trade-offs a partir de resultados vigentes, con scopes/procedencia y regresión de avisos obsoletos.
4. Agregación de evaluación del horizonte y handoff al bloque 8, sin selección/activación implícita.

## 22. Siguiente incremento exacto

Proponer el **adaptador de comparaciones intención/final vinculado al resultado**, inicialmente shadow: consumir el contrato y las evaluaciones existentes, definir comparaciones aún DEFERRED, completar los bindings del productor y explicar unplaced/unknown sin cálculos deportivos alternativos ni compensación. Auditar antes qué evidencia de candidato existe realmente. No implementado en 7.1; la selección y activación quedan en el 8.
