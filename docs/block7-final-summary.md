# Cierre del bloque 7 — Evaluación única

## Responsabilidad original y estado

El diseño original, sección M de `coherent-weekly-planning-engine-design.md`, define evaluación intención/final, warnings derivados, trade-offs y conciliación de carga con incertidumbre. 7.1–7.5 realizan esa responsabilidad **exclusivamente en shadow**. No sustituyen warnings públicos ni conectan decisiones productivas. Un diagnóstico no certifica equivalencia fisiológica, actividad realizada o un horizonte exterior desconocido.

| Incremento | Capacidad implementada | Pruebas específicas |
|---|---|---:|
| 7.1 | Contrato privado mínimo, identidad completa, cantidades, linajes y referencias a fuentes existentes | 36 |
| 7.2 | Comparaciones de frecuencia/campos/duración; satisfacción, ambigüedad, adicionales y no asignación | 32 |
| 7.3 | Presupuesto/targets/asignación/estimación; componentes disjuntos, intervalos heredados, residuos y cobertura | 43 |
| 7.4 | Avisos desde resultados calculados; equivalencia semántica, procedencia, niveles originales y conflictos | 41 |
| 7.5 | Auditoría integrada, reproducibilidad, aislamiento, conservación y preparación del bloque 8 | Reutiliza las anteriores |
| Total | Sin evaluador paralelo o políticas deportivas nuevas | **152** |

## Arquitectura y fuentes de verdad

Flujo: Weekly Intent → Session Intent → IntentWorkoutBuild/WorkoutBuilder → distribución existente → UnifiedWeekEvaluation → IntentOutcomeReconciliation → UnifiedLoadReconciliation → UnifiedDiagnostics. Las cuatro últimas etapas observan el resultado; no alimentan las cuatro primeras. Cada paso conserva EvaluationIdentity completa y fingerprints de entradas, incluidas ruta y rol efectivo/candidato.

Weekly/Session Intent son autoridad de intención; presupuesto conserva su autoridad de carga objetivo; prescripciones/workouts son resultado construido/materializado; reconciliación vigente aporta estimaciones ya calculadas; calendario 6 aporta scopes, búsqueda y fallback. La actividad observada no existe como fuente de estas capturas y sigue desconocida. Tiempo independiente de fuerza no sustituye minutos legacy.

Los cuatro módulos forman un DAG: 7.2 consume 7.1, 7.3 consume 7.1/7.2 y 7.4 consume los tres. Ningún servicio productivo los importa. Los adaptadores son puros y deterministas, con salidas frozen y referencias inmutables; no retienen diccionarios mutables del workout. Los snapshots externos requieren productor confiable: los hashes vinculan contenido, sin certificar verdad empírica.

Los marcadores de competición se inventarían aparte de las sesiones de entrenamiento, consumen capacidad y no generan carga/tiempo inventados. Target representa total de entrenamientos incluida fuerza; dobles compatibles son dos sesiones distintas. No se crean bricks o sustituciones.

## Inventario de entrega

Dominio: `unified_evaluation.py`, `intent_outcome.py`, `load_outcome.py`, `unified_diagnostics.py` bajo `backend/app/domains/planning/`.

Tests: `test_unified_evaluation.py`, `test_intent_outcome.py`, `test_load_outcome.py`, `test_unified_diagnostics.py` bajo `backend/tests/`. El test de aislamiento evoluciona con los consumidores autorizados 7.2–7.4; 7.5 lo conserva intacto.

Auditores bajo `backend/scripts/`: `audit_unified_evaluation.py`, `audit_intent_outcome.py`, `audit_load_outcome.py`, `audit_unified_diagnostics.py`, `audit_unified_planning_closure.py`. Solo ejecución offline con inputs congelados en copia aislada. Los hooks de observación se restauran y no se publican sus snapshots privados.

Documentación: entregas `block7-1-delivery.md` a `block7-5-delivery.md`, este resumen y `block8-planning-preparation.md`. La preparación histórica del 7 permanece sin reescribir. Total pendiente del bloque 7: cuatro fuentes de dominio, cuatro tests, cinco auditores y siete documentos, **20 archivos**; cuatro nuevos en 7.5.

## Resultado conjunto de escenarios

Cinco escenarios NULL/target6, horizonte de referencia, competición/capacidad y dobles: **239 evaluaciones efectivas, ocho de candidatos, 1.390 construidas, 1.389 asignadas y una no asignación identificada**. Las capturas son vistas solapadas, no una muestra estadística o sesiones físicas para sumar entre escenarios. La ruta NULL mantiene desconocida su partición unplaced, sin convertirla en cero.

Carga: 7.170 comparaciones efectivas completas y 5.975 identidades aritméticas con residuo cero; cobertura semanal COMPLETE con calidad LOW. El residuo cero acredita una identidad aritmética, no el cumplimiento deportivo del presupuesto. No se introducen nuevos métodos, midpoint, tolerancias, confianza bloqueante o compensación. Unidad/método/scope incompatibles y subtotales parciales no producen un total ficticio.

Diagnósticos 7.4: 3.651 efectivos y 268 candidatos, 479 y 18 fusiones semánticas conservando referencias; no son advertencias públicas. Hay un único aviso principal de no asignación. Fuerza aporta 239 agregados semanales de cobertura interna para 468 evaluaciones partial; no 468 avisos al atleta. Ningún conflicto real entre fuentes en esta cohorte; se conservan 240 y 13 contrastes entre dimensiones.

## Ejemplo integrado: natación construida y no asignada

Un intent de natación tiene su draft válido antes de distribuir. El linaje conserva el mismo workout y no encuentra colocación efectiva: BUILT/UNASSIGNED, no NOT_BUILT. La semana ocupa el máximo permitido incluyendo competición. El código de límite original y la ocupación vinculan HARD_CAP_PROVEN al ámbito de esa semana: no cabe una sesión adicional sin reemplazar alguna. No se afirma inviabilidad global.

La estimación swimming_css previamente capturada se conserva con calidad LOW, límites y fuente del draft exacto. Los adaptadores/generador no llaman estimadores. Las dos reutilizaciones exactas de contenido del replay corresponden a un único recibo, sin estimaciones nuevas. La asignación colocada y el target no colocado forman una partición disjunta; la estimación de construidas suma asignadas y la construida no asignada. Los residuos son cero.

La diferencia presupuesto/estimación se separa de la diferencia target/asignación; no se atribuye la desviación semanal entera a la natación. Se genera un único SESSION_UNASSIGNED con intención, prioridad, motivo y referencias a 7.1–7.3 y al recibo original. Las demás comparaciones semanales son dimensiones independientes. No hay cambio de fecha/receta, sustitución o compensación. Los datos personales y los valores detallados permanecen privados.

## Candidatos y cobertura

Ocho propuestas con identidad y validación propias, 44 linajes de construcción UNKNOWN, sin herencia de workouts/estimaciones/avisos públicos del efectivo. Tienen 80 comparaciones de carga completas, 160 no disponibles y 120 relaciones aritméticas desconocidas. Cinco mejores y tres peores scores conservan cobertura relevante insuficiente y fallback. Cero horizontes completos certificados y cero activaciones.

La frecuencia global puede coincidir y diferir por disciplina. Construir no implica colocar; asignación conocida no implica estimación completa; mejor score no completa fronteras; duración prescrita conocida no completa tiempo independiente. Unknown, cero y no aplicable conservan significados distintos. La gravedad solo procede de una política original compatible; cuando falta, permanece ausente. Ausencia de avisos no es garantía de validez.

## Validación, conservación y repositorio

Validación acumulada repetida en 7.5: **2.339 pruebas backend superadas (ocho warnings existentes), 345 dirigidas y 152 específicas del bloque 7**. No se añaden tests artificiales. Tiempos: 455,38 s backend y 86,64 s dirigidas. Cuatro casos sintéticos/oráculos, compileall y diff-check correctos.

Los cinco replays pasan: **70 pares de archivos protegidos idénticos**, incluidos artefactos públicos/workouts/calendarios/fingerprints/warnings, diagnósticos del 6, informes temporales/elegibilidad y salidas completas de 7.1–7.4. **2.015 archivos anteriores preservados, sin excepciones**; el auditor coincide con los bytes ejecutados. Las 20 sondas de repetición conservan resultados y entradas. No se detectan regresiones o defectos que requieran corregir dominio.

Coste observado de las cuatro etapas: 317,80 s en las 247 cadenas; 6,28 s adicionales de repeticiones; 528,91 s externos de replay con planificación/checks/IO. Salidas compactas acumuladas: 55.769.440 bytes, sin medición de memoria máxima. Son mediciones concurrentes de auditoría, no un benchmark de latencia productiva; requieren validación del punto de integración antes de activarlo. Detalles y límites en `block7-5-delivery.md`.

Strength Timing: **468 partial, cero elegibles, cero activaciones, duración efectiva legacy intacta**. Ningún subtotal temporal entra en duración o carga. El calendario global sigue desactivado en la ruta efectiva; fallback y guard originales intactos. Sin API, schemas públicos, frontend, migraciones, datos reales o planes activos modificados; sin aceptación de planes.

Rama sprint-0.8a-authentication, HEAD cdacd28a6b887cae69a4edfbf70c2ecda6ee6519, índice vacío. Se preservan los cuatro cambios frontend y 36 históricos ajenos. El bloque 7 continúa pendiente de consolidación; la propuesta de commits dependientes está en la entrega 7.5, sin ejecutar staging, commit o push.

## Condiciones de integración y riesgos pendientes

La incorporación observacional del evaluador puede revisarse independientemente de exponer diagnósticos o sustituir warnings. Necesita fuentes válidas en el punto de integración, aislamiento de fallos y coste/memoria medidos. Publicar avisos requiere selección útil de información, revisión de niveles, compatibilidad del contrato público y retirada explícita de duplicados/avisos obsoletos; no exponer dumps internos al atleta.

La reconciliación factual no autoriza otro gate. Seleccionar candidatos o activar calendario exige invariantes y comparación de horizonte, contexto suficiente y fallback/rollback probado. Activar tiempo de fuerza exige datos independientes suficientes, revisión temporal y política autorizada para consumir intervalos; no está listo. Ninguna decisión está implícita en el cierre de otra.

Persisten falta de UUID/enlaces generales de ocurrencia, fuentes construidas específicas del candidato, contexto exterior/actividad no importada, envelope independiente de minutos no aportado y temporalidad de fuerza incompleta. Calidad LOW no está calibrada como confianza estadística. Los snapshots por semana pueden tener coste relevante en horizontes largos y necesitan una política explícita de conservación. No se ocultan estas limitaciones como cumplimientos.

## Dictamen

**Bloque 7 cerrado funcional y arquitectónicamente en su alcance observacional shadow**, con toda la validación final superada. No equivale a activación ni certificación de un plan completo. El siguiente trabajo original es **bloque 8 — Comparación de horizonte**: ensayo integrado del plan completo, diferencias por fase/semana y efectos separados de cada política, antes de cualquier activación revisada por versión/flag. No se implementa en esta entrega.
