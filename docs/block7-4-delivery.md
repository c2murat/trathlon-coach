# Bloque 7.4 — Unified Warnings and Diagnostics

## 1. Alcance original recuperado

La hoja de ruta de `block7-planning-preparation.md` exige reconciliación verificable de intención y resultado, avisos derivados de evidencia vigente y explicación de concesiones, desconocidos y fallback. Los incrementos 7.1–7.3 ya proporcionan el contrato, las comparaciones y la carga; 7.4 añade su consumidor puro de diagnósticos. No introduce otro evaluador global. La validación y el handoff siguientes permanecen pendientes; la eventual activación corresponde al bloque 8 mediante un encargo separado.

## 2. Auditoría de avisos existentes

Las siguientes familias conservan sus códigos originales en las fuentes. “Sin nivel” significa ausencia de gravedad definida, no gravedad cero. Los resultados son planificación prescrita, nunca actividad realizada.

| Fuente y códigos | Semántica, ámbito y evidencia | Generación y consumidores actuales | Gravedad, duplicidades y límites |
|---|---|---|---|
| Season/preview: `MISSING_PERFORMANCE_PROFILE`, `NO_TRAINING_HISTORY`, `TRAINING_LOAD_INCOMPLETE`, `TRAINING_STATUS_UNAVAILABLE` | Contexto/perfil e historial del horizonte; requiere snapshot original | Construcción del contexto/preview; artefacto y presentación existentes | PlanningWarning conserva nivel y blocking originales; ausencia de información no prueba incumplimiento |
| Season: `MULTIPLE_PRIMARY_GOALS_CLOSE`, `SHORT_PREPARATION_HORIZON`, `GOAL_DURING_TAPER`, `GOALS_OVERLAP` | Objetivos y fases, horizonte | Estructura de temporada; preview | No proyectar un aviso del horizonte como nueva incidencia en cada semana |
| Disponibilidad: `LOW_WEEKLY_AVAILABILITY`, `MULTISPORT_AVAILABILITY_CONSTRAINT`, `NO_TRAINING_AVAILABILITY` | Capacidad disponible declarada | Season/planificación/preview; guard existente | WARNING por defecto; la emisión existente de NO_TRAINING_AVAILABILITY es ERROR y blocking. El generador no ejecuta el guard |
| Presupuesto: `INSUFFICIENT_LOAD_HISTORY`, `LOW_LOAD_COVERAGE`, `WEEKLY_LOAD_BASELINE_UNAVAILABLE`, `AVAILABILITY_CAP_UNKNOWN`, `STRENGTH_LOAD_BASELINE_UNAVAILABLE` | Historia, cobertura o baseline ausentes; alcance declarado por fuente | Presupuesto/preview | Nivel original. Cobertura no equivale a carga cero ni a confianza estadística |
| Distribución: `SESSION_PLACEMENT_CONSTRAINT`, `WEEKLY_SESSION_LIMIT_REACHED`, `KEY_SESSION_SPACING_CONSTRAINT`, `DISCIPLINE_UNDERREPRESENTED` | Restricciones/motivos emitidos durante colocación, semana | Session planning; artefacto/preview | No reinterpretar todos los códigos como hard demostrado ni como inviabilidad global |
| Sesiones/carga: `LONG_SESSION_HISTORY_INSUFFICIENT`, `SESSION_LOAD_TARGET_UNAVAILABLE`, `WEEKLY_LOAD_BUDGET_UNDERSHOT`, `WEEKLY_LOAD_BUDGET_OVERSHOT` | Historia, objetivo ausente o diferencia con presupuesto | Session planning/reconciliación existentes | Nivel original; diferencia numérica no es sobrecarga fisiológica |
| Preferencias: `PREFERRED_REST_DAY_UNAVAILABLE`, `PREFERRED_LONG_DAY_UNAVAILABLE`, `FREQUENCY_TARGET_CONSTRAINED` | Preferencia/frecuencia del resultado y contexto original | Distribución semanal; warnings públicos actuales | Preferencias blandas. Solo fusionar con comparaciones si coinciden target, resultado y ámbito |
| Workout builder: `PERFORMANCE_REFERENCE_UNAVAILABLE`, `WORKOUT_TARGET_FALLBACK_TO_RPE`, `WORKOUT_DURATION_ADAPTED`, `WORKOUT_TEMPLATE_MINIMUM_CONSTRAINT`, `STRUCTURED_WORKOUT_NOT_APPLICABLE` | Construcción concreta y contexto del workout | Builder; workout/preview | WorkoutWarning no define severity/blocking. NOT_APPLICABLE queda inventariado sin promoverse a incidencia |
| Weekly/Session Intent: `SESSION_COUNT_MISMATCH`, `RESOLVED_SESSION_COUNT_MISMATCH`, `SESSION_INTENT_COUNT_MISMATCH`, `SPORT_COMPOSITION_MISMATCH`, `MISSING_ROLE`, `UNEXPECTED_ROLE`, `KEY_ROLE_MISMATCH`, `UNEXPLAINED_DURATION`, `ALLOCATED_LOAD_MISMATCH` | Comparación shadow de intención y resultado; identidades/roles y unidades | compare_weekly_intent y auditorías; 7.1/7.2 | Sin nivel. Se referencian los originales y se consumen las comparaciones ya calculadas; no se vuelve a hacer matching |
| Intent: `CAP_REACHED`, `HISTORICAL_STRENGTH_DURATION`, `DEFAULT_STRENGTH_DURATION` | Observaciones de capacidad/procedencia | Shadow de intención | No son incumplimientos deportivos |
| Intent: `PREFERRED_DAY_MISS`, `PREFERRED_FREE_DAY_MISS` | Preferencias blandas y resultado observado por el comparador | Shadow de intención | Sin nivel, aunque kind sea MISMATCH. Día libre solo se fusiona con warning si weekdays coincide exactamente |
| Intent: `WEEKLY_MINUTES_INTENT_UNKNOWN`, `SPORT_VOLUME_INTENT_UNKNOWN`, `WEEKLY_LOAD_INTENT_UNKNOWN`, `WEEKLY_MINUTES_MISMATCH` | Objetivos desconocidos o comparación factual | Shadow de intención/volumen | Unknown no se transforma en target incumplido |
| Volume: `MINUTES_UNKNOWN`, `MINUTES_RECONCILED`, `MINUTES_OVER_TARGET`, `MINUTES_UNDER_TARGET`, `CAPACITY_CONSTRAINED`, `PLACEMENT_CONSTRAINED`, `CAP_REACHED`, `PROGRESSION_LIMITED`, `VOLUME_CONSTRAINED_BY_CAP` | Trazas de volumen/capacidad/progresión y unidades | Volume shadow/autoridad existente de resistencia | Sin nivel. No se regeneran trazas adicionales para producir avisos; se consumen los ámbitos comparables de 7.2/7.3 |
| Strength Intent | missing_data, fallback y procedencia estructural | Construcción/shadow existentes | Sin nivel global. Tiempo independiente desconocido no invalida duración legacy conocida |
| Calendario 6.2–6.4: outcomes/termination, limit_cutoffs, input_quality, contexto y fronteras | Intento complete_intent/retained_week, modelo y límite concretos | Búsqueda experimental/auditoría; fallback conservado | Sin nivel. Corte y NO_WITNESS no prueban inviabilidad universal; frontera desconocida no es descanso |
| Calendario 6.5: reasons, hard_conflicts, integrity_issues, not_evaluable, comparison, fallback_required | Candidato, scope y reglas comprobadas | Validador y auditoría experimental | Sin nivel. Mejor score no certifica contexto, aptitud o activación. Integridad y hard no son categorías intercambiables |
| 7.2: comparaciones, satisfacción, unassigned/reason_kind | Frecuencia global/deporte, sesión y duración; enlaces exactos o ambiguos | Adaptador shadow | Sin nivel. Match global puede coexistir con diferencia por deporte; construido puede quedar sin asignar |
| Carga existente/7.3: coverage, quality, methods, comparisons, relations | Presupuesto, asignación, estimación y residuo con unidades y fuentes | Estimador/reconciliación existentes, preview y auditoría | LOW no es probabilidad calibrada. Los residuos cero no son prueba de éxito deportivo; los intervalos no se recalculan |
| Strength Timing: coverage partial/unavailable, missing components y elegibilidad | Workout y atleta vinculados; estimación independiente incompleta | Política shadow/auditoría | Sin nivel. No convertir 468 partial en 468 avisos al atleta ni en duración efectiva |
| Aceptación: warning.blocking, reconciliación/guard actuales | Políticas productivas sobre artefacto verificado | planning_preview/planning_outputs y aceptación existentes | Se mantienen literalmente. Nueva salida no es consumida por aceptación, API o interfaz |

PlanningWarning contiene nivel y blocking originales, normalmente WARNING/false; se conserva la emisión concreta, sin derivar gravedad del nombre del código. Los avisos del horizonte se conservan como referencias originales y se contabilizan como no proyectados. La matriz privada incluye esas referencias repetidas por vista semanal: no representan incidencias físicas nuevas. Las trazas no capturadas por los contratos congelados no se reconstruyen.

## 3. Contratos reutilizados

Se reutilizan FrozenModel, canonical_json, context_fingerprint, EvaluationIdentity, SourceReference, Coverage y los resultados inmutables de 7.1–7.3. Identidad incluye atleta, semana, calendario, ruta y candidato. Las fuentes opcionales deben coincidir con el hash ya vinculado por 7.1. El encadenamiento de fingerprints y versiones de los tres resultados se verifica antes de consumirlos.

## 4. Arquitectura implementada

`generate_unified_diagnostics` consume resultados calculados; no llama a evaluadores, builders, estimadores, DB o red. Los contratos privados mínimos son OriginalDiagnostic, UnifiedNotice, DiagnosticConflict y UnifiedDiagnostics. Conservan hecho JSON canónico, sujeto/ruta, fuentes y paths, cobertura, nivel opcional, originales, limitaciones e identidad determinista. acceptance_effect y activation_authorized son literalmente false. Sin timestamps, aleatoriedad, políticas nuevas o score.

El auditor offline intercepta resultados durante el replay anterior y devuelve los resultados originales sin modificación. El cálculo normal protegido se reproduce para comparar bytes; el generador no lo ejecuta. Para la natación reutiliza el recibo 7.3 por contenido exacto del workout, verificando hashes del snapshot y definición.

## 5. Clasificación de avisos

Nueve categorías privadas: HARD_CONSTRAINT (regla comprobada existente), FACTUAL_DIFFERENCE, SOFT_PREFERENCE, SEARCH_LIMITATION, INFORMATION_INSUFFICIENT, NOT_EVALUABLE, ESTIMATION_UNCERTAINTY, TECHNICAL e INFORMATIONAL. Match, no aplicable, actividad observada fuera de ámbito y residuos cero se contabilizan como motivos de no emisión; no se fuerza un aviso por evaluación.

## 6. Tratamiento de gravedad

Una gravedad requiere un OriginalDiagnostic con la misma pareja severity/blocking. No se inventan niveles para hechos de frecuencia, hard del candidato o incertidumbre. Si políticas equivalentes discrepan, se conserva el conflicto sin elegir la más severa. existing_blocking es metadato de origen, nunca un nuevo bloqueo. Los warnings públicos y el guard no consumen estos modelos.

## 7. Reglas de deduplicación

Clave: identidad completa, código normalizado, categoría, scope, sujeto, hecho canónico y cobertura. No se comparan textos ni se fusionan sesiones/semanas/atletas/rutas/candidatos diferentes. La gravedad y las fuentes no entran en la identidad del hecho: se conservan todas las evidencias y procedencias. Equivalencias implementadas: construido no asignado en 7.1–7.3; comparaciones de duración reenviadas por 7.3; frecuencia constrained con target/resultado idénticos; día libre con weekdays idénticos. Otras semejanzas se mantienen separadas.

## 8. Procedencia conservada

Cada aviso conserva snapshot/path y los fingerprints de los tres resultados base. Los originales mantienen código, contexto, nivel y ámbito. Las referencias permiten expandir los snapshots privados; un hash vincula contenido, no certifica la autenticidad empírica del productor. Evidencias adicionales no cambian la identidad semántica del aviso.

## 9. Tratamiento de contradicciones

SOURCE_CONFLICT conserva afirmaciones conocidas incompatibles, discrepancias de frecuencia con mismo target y niveles originales incompatibles. No decide precedencia; los sujetos afectados pasan a auditoría. APPARENT_DIMENSIONS representa frecuencia global frente a disciplina, construido frente a asignado, score frente a cobertura, asignación frente a estimación y duración prescrita frente a tiempo independiente. Unknown/no aplicable no son afirmaciones contrarias. Ningún conflicto cambia el plan.

## 10. Avisos de intención y frecuencia

Se consumen las comparaciones 7.2, incluidos adicionales, campos diferentes, enlaces ambiguos, no construidos y no asignados. Prioridad y motivo raw/reason_kind se conservan cuando existen. Un motivo desconocido permanece desconocido. Una coincidencia total no oculta diferencias por disciplina; no se generan nuevos objetivos ni sesiones.

## 11. Avisos de carga e incertidumbre

Se consumen comparaciones 7.3 de presupuesto/asignación/estimación y duración. COMPLETE DIFFERENT es diferencia factual sin gravedad deportiva; partial/unavailable queda no evaluable/incertidumbre. Se conservan métodos, unidades y fuentes. Residuos cero no generan incidencia; no cero se etiqueta como residuo técnico no causal. No hay porcentajes, umbrales, compensación, intensidad nueva ni recomendación fisiológica.

## 12. Caso de natación no asignada

El hecho principal SESSION_UNASSIGNED fusiona las tres fuentes y conserva prioridad, motivo, linaje y referencia al recibo de estimación previo. El workout construido sigue distinto de su colocación. La estimación existente no se pierde ni se vuelve a calcular para el generador. Las comparaciones semanales de frecuencia/carga conservan sus dimensiones independientes: no se atribuye toda la diferencia semanal a esta sesión ni se afirma inviabilidad global. No se publican identidades personales, fechas o contextos privados del escenario.

Resultado: **un aviso principal**, una referencia de sesión afectada y cero recálculos del generador. Se reutiliza un recibo previo; durante el replay hay dos coincidencias exactas de definición que reutilizan ese recibo. Son reutilizaciones de contenido, no dos sesiones no asignadas ni dos estimaciones nuevas. Los bytes del recibo y de la reconciliación 7.3 permanecen idénticos.

## 13. Tratamiento de Strength Timing

La cobertura se agrega por semana y workouts de fuerza vinculados al atleta: AUDIT_ONLY, sin gravedad. No se generan avisos por cada componente parcial. Tiempo independiente incompleto y duración legacy conocida son dimensiones distintas. No se utilizan subtotales como duración efectiva ni se modifican elegibilidad, recetas o políticas temporales.

Resultado: **468 partial agregados en 239 diagnósticos semanales internos**, cero elegibles, cero activaciones y cero cambios de duración legacy. Los 239 contrastes entre duración prescrita conocida y tiempo independiente incompleto se registran como dimensiones aparentes, sin contradicción real.

## 14. Matriz de las 239 evaluaciones efectivas

La matriz detallada privada se genera por escenario y evaluación en `backups/block7-4-validation/candidate2/informe/block7-4-*-diagnostics.json`; contiene identidad/ruta, originales, avisos/categorías, nivel respaldado, evidencias, duplicados, conflictos, desconocidos, limitaciones y motivos de no emisión. El resumen agregado está en `block7-4-validation.json`.

| Escenario | Evaluaciones | Referencias originales | Diagnósticos unificados | Duplicados fusionados | Referencias de sesión afectada | Partial fuerza |
|---|---:|---:|---:|---:|---:|---:|
| current-null | 47 | 2.921 | 985 | 282 | 0 | 92 |
| current-target6 | 47 | 475 | 658 | 47 | 0 | 92 |
| reference-target6 | 49 | 419 | 686 | 49 | 0 | 96 |
| reference-race-cap | 49 | 474 | 708 | 54 | 1 | 96 |
| double-target6 | 47 | 475 | 614 | 47 | 0 | 92 |
| Total de vistas | **239** | **4.764** | **3.651** | **479** | **1** | **468** |

Categorías: 2.402 diferencias factuales, 531 no evaluables, 478 de incertidumbre, 144 limitaciones de búsqueda, 91 preferencias blandas y cinco diagnósticos técnicos. No hay hard nuevo ni conflictos reales. Hay 240 contrastes de dimensiones: 239 duración/fuerza y uno construcción/colocación.

Los 3.651 son registros diagnósticos, **no 3.651 advertencias al atleta ni sesiones**. Hay 3.555 AUDIT_ONLY y 96 REVIEW_CANDIDATE. La gravedad permanece ausente en 3.555 y se conserva WARNING de fuentes originales en 96; los dos repartos no establecen correspondencia automática por aviso. Entre los códigos: 2.395 diferencias de carga, 239 de calidad LOW, 239 de cobertura temporal, una natación no asignada, cuatro diferencias de frecuencia y dos de volumen/duración.

Motivos de no emisión: 23.637 matches, 5.975 identidades aritméticas, 2.689 referencias del horizonte no proyectadas a semanas, 1.495 discrepancias legacy conservadas por referencia, 239 magnitudes observadas fuera de ámbito y cinco workouts no aplicables. Los escenarios se solapan: estos son recuentos de vistas, no sesiones únicas del deportista. El número de sujetos SESSION afectados cuenta únicamente avisos con ese scope, sin atribuir los avisos semanales a sesiones arbitrarias.

## 15. Matriz de los ocho candidatos

Los mismos archivos separan effective y candidates. No se transfieren warnings públicos ni fuerza temporal del efectivo a candidatos. Los 44 linajes UNKNOWN siguen desconocidos y se agrupan como información ausente, sin fabricar workouts. Mejor score, menos avisos o ausencia de avisos no significan aptitud ni activación; se preservan fallback y contexto insuficiente.

| Escenario | Candidatos | Referencias originales | Diagnósticos | Duplicados fusionados | Dimensiones aparentes |
|---|---:|---:|---:|---:|---:|
| current-null | 2 | 2 | 76 | 12 | 4 |
| current-target6 | 2 | 4 | 64 | 2 | 3 |
| reference-target6 | 1 | 2 | 32 | 1 | 2 |
| reference-race-cap | 1 | 2 | 32 | 1 | 2 |
| double-target6 | 2 | 5 | 64 | 2 | 2 |
| Total | **8** | **15** | **268** | **18** | **13** |

Todos los 268 son AUDIT_ONLY y sin gravedad inventada. Incluyen 220 comparaciones no evaluables, ocho resultados informativos de score, ocho fallback, 16 estimaciones incompletas, ocho agregados de construcción desconocida y ocho de contexto insuficiente. Categorías: 220 NOT_EVALUABLE, 16 ESTIMATION_UNCERTAINTY, 16 INFORMATION_INSUFFICIENT, ocho INFORMATIONAL y ocho TECHNICAL. Cero referencias de sesión afectada, sin convertir los 44 linajes desconocidos en incidencias deportivas.

Las 13 dimensiones aparentes son ocho asignación/estimación y cinco score/cobertura. No hay contradicciones reales ni herencia de estimaciones o warnings efectivos. Se suprimen 642 matches, 80 residuos cero y 120 relaciones desconocidas; además se registra por candidato la no transferencia de avisos públicos, de comparaciones de intención no vinculadas y de actividad observada fuera de ámbito. Las cinco mejoras y tres empeoramientos de score conservan contexto insuficiente y fallback, sin selección automática.

## 16. Limitaciones

No hay certificación global, evaluación fisiológica ni confianza estadística. Los snapshots previos delimitan los hechos disponibles; los desconocidos y reglas no evaluables siguen explícitos. Las fuentes opcionales no vinculadas se ignoran con diagnóstico de no consumo. El resumen no sustituye los snapshots originales. Los cinco escenarios se solapan y no son una muestra estadística independiente.

AUDIT_ONLY reserva carga técnica, cobertura, conflictos e incertidumbre para auditoría. REVIEW_CANDIDATE señala únicamente hechos/preferencias que podrían revisarse antes de una futura presentación al atleta; no es autorización de publicación. Esa fase deberá seleccionar utilidad, contexto y explicación breve. No se implementan textos públicos, traducciones, frontend ni respuestas API.

## 17. Resultados de pruebas

41 pruebas nuevas cubren los casos exigidos: ausencia de incidencia, hard demostrado, preferencias, frecuencia/deportes, construcción/colocación, adicionales, motivos desconocidos, búsqueda limitada sin inviabilidad, carga/cobertura/métodos, incertidumbre, cero/unknown/no aplicable, equivalencia y diferencia semántica, scopes separados, múltiples fuentes, conflictos, candidatos/fallback, fuerza legacy, gravedad respaldada, determinismo/inmutabilidad, ausencia de recálculo y aislamiento productivo.

- Backend completo: **2.339 passed, 8 warnings, 444,18 s**: 2.298 anteriores + 41 nuevas. Sin fallos, skips o casos desactivados.
- Dirigidas: **345 passed, 1 warning, 75,59 s**: 153 bloque 6 + 36 del 7.1 + 32 del 7.2 + 43 del 7.3 + 40 previas de carga + 41 nuevas.
- Selección conjunta 7.1–7.4: **152 passed, 1 warning, 34,58 s**.
- Cuatro casos sintéticos y oráculos pequeños existentes correctos; compileall de app/scripts y fuentes nuevas/modificadas correcto.
- Cinco replays correctos: 239 evaluaciones efectivas y ocho candidatas. Cero llamadas a evaluadores/estimadores desde el generador, cero accesos de este a DB/red, cero aceptaciones o escrituras reales.
- `git diff --check`, whitespace/UTF-8 de archivos nuevos, privacidad, aislamiento y preservación correctos. Las advertencias de conversión LF/CRLF de archivos frontend ajenos no son errores de diff-check.

Los warnings son los existentes de dependencias, serialización y fixtures. La configuración privada temporal de pruebas se retiró al terminar. No se repiten frontend/build: no cambian API pública, dependencias o interfaz; los cambios ajenos permanecen intactos. Tiempos medidos con validaciones concurrentes, sin afirmación de benchmark aislado.

## 18. Identidad de artefactos protegidos

El auditor compara bytes de los cinco escenarios: artefactos públicos (incluidos warnings, workouts, fechas y fingerprints), diagnósticos protegidos del calendario, informes temporales/elegibilidad, 7.1, 7.2 y 7.3. Un manifiesto previo protege 1.849 archivos; solo se autoriza el cambio exacto del test de aislamiento. La validación final registra hashes y comprobaciones privadas sin publicar datos personales.

Resultado: **todos los bytes protegidos coinciden** en los cinco escenarios NULL/target explícito, fases/competición y dobles. Se preservan los informes de elegibilidad, fallback, estrategia experimental desactivada y los recibos de carga de 7.3. **1.848 de los 1.849 archivos congelados siguen idénticos**, incluida la base anterior de 1.457; el diff exacto del único test autorizado queda registrado. Los cuatro archivos Python nuevos/modificados coinciden byte a byte con la copia validada. Evidencia final privada: `backups/block7-4-validation/final-validation.json` y `authorized-test-change.patch`.

## 19. Archivos modificados

Nuevos: `backend/app/domains/planning/unified_diagnostics.py`, `backend/tests/test_unified_diagnostics.py`, `backend/scripts/audit_unified_diagnostics.py` y este documento. Solo se actualiza el test de aislamiento en `backend/tests/test_unified_evaluation.py` para admitir el consumidor shadow 7.4, manteniendo prohibidos consumidores productivos. Los fuentes/auditores de 7.1–7.3 y schemas públicos permanecen intactos.

## 20. Estado del repositorio

Rama sprint-0.8a-authentication; HEAD cdacd28a6b887cae69a4edfbf70c2ecda6ee6519. Sin staging, commit o push. Se preservan los cuatro cambios frontend ajenos, históricos pendientes y bloques 7.1–7.3 sin consolidar. Las validaciones usan una copia aislada de HEAD con las fuentes pendientes y, para tests backend, PostgreSQL local verificado con bases desechables de fixtures. No se aceptan planes ni se modifican datos reales, migraciones, configuración productiva o decisiones activas.

HEAD/rama e índice vacío verificados al cierre. En las rutas de código/documentación quedan 52 archivos no rastreados: 36 históricos y los 16 de 7.1–7.4; solo el test de aislamiento previo cambia dentro de estos incrementos. Las evidencias privadas y copias de validación permanecen fuera del conjunto de entrega y no se incorporan a Git. No se elimina ni revierte trabajo existente.

## 21. Dictamen de cierre del 7.4

**7.4 cerrado técnicamente, exclusivamente shadow**, con todas las verificaciones superadas. Se conserva procedencia y desconocidos sin gravedad, causalidad o validez global inventadas. La planificación efectiva, avisos públicos, guard, fuerza legacy y artefactos anteriores permanecen intactos. No se exige cobertura completa ni reducción artificial de avisos. No se implementa ni activa 7.5 o bloque 8.

## 22. Funcionalidades realmente pendientes del bloque 7

Consolidar validación de horizonte, no duplicación y handoff; comprobar límites de certificación y contexto faltante, completar revisión del contrato y de trade-offs con las fuentes disponibles. No faltan nuevos calculadores de carga o tiempos para cerrar estos diagnósticos. Publicación de avisos, decisiones productivas y activación requieren diseño/encargo explícito posterior.

## 23. Propuesta mínima para validación y cierre del 7.5

Inventariar invariantes y límites de todos los incrementos; revisar estabilidad de identidades y deduplicación a lo largo del horizonte; consolidar la matriz efectiva/candidatos, unknown, unplaced y fallback sin sumar escenarios solapados como sesiones únicas. Ejecutar regresión protegida y fijar un handoff explícito al bloque 8 con requisitos de revisión y cuestiones abiertas. No modificar políticas ni conectar decisiones. Esta es una propuesta documental: no se implementa 7.5 o 8.
