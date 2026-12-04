# Bloque 7.2 — Intent-to-Outcome Reconciliation, exclusivamente shadow

## 1. Alcance original recuperado

La hoja de ruta original (`coherent-weekly-planning-engine-design.md`, sección M) reserva al 7 la evaluación única intención/final, avisos derivados, trade-offs y conciliación de carga con incertidumbre. No confundir review/unknown con cumplimiento certificado. El 8 conserva comparación de horizonte y activación tras revisión. Se contrastan la preparación del 7, entrega 7.1 y cierre del 6. Este incremento implementa el adaptador factual recomendado por 7.1; el encargo actual reserva la reconciliación detallada de carga al siguiente incremento. No implementa avisos, compensación, selección ni activación.

## 2. Auditoría inicial

Rama `sprint-0.8a-authentication`, HEAD consolidado `cdacd28a6b887cae69a4edfbf70c2ecda6ee6519`, índice vacío. 7.1 está implementado sin consolidar: 2.223 tests de referencia, 36 nuevos, 239 evaluaciones efectivas y ocho de candidatos. Los cuatro cambios frontend, 36 históricos y evidencia privada se preservan. Se congelan hashes de 1.575 archivos, incluidos los resultados privados 7.1.

Revisados Weekly/Session Intent, Volume/Strength Intent, IntentWorkoutBuild/WorkoutBuilder, distribución, candidatos/cobertura, diagnósticos y reconciliación/guard de aceptación. Hallazgos vigentes: roles repetidos sin ID persistente; conteo de build distinto de colocación; NULL sin partición unplaced; carga asignada distinta de estimación; y candidatos sin fuentes propias de construcción/carga. No se resuelven esas ausencias por semejanza o inferencia.

## 3. Contratos reutilizados

- `UnifiedWeekEvaluation`, EvaluationIdentity, EvaluationDatum, SourceReference, ExistingEvaluation y linaje de sesión del 7.1.
- WeeklyPlanningIntent/SessionIntent: deportes, tipos, purpose, prioridad, claves, goals, intensidad y minutos existentes.
- WeeklySessionPlan/SessionPrescription: resultado concreto y metadatos prescriptivos; no actividad observada.
- CalendarSearchReport y CalendarCandidateValidation: evidencia de intento, reglas comprobadas, ámbito, cobertura y fallback.
- Reconciliación de carga existente: referencias intactas; no estimadores nuevos.

## 4. Arquitectura del adaptador

Nuevo módulo `intent_outcome.py`, junto al dominio de evaluación única. `reconcile_intent_outcome` consume el resultado sellado del ensamblador 7.1 y, opcionalmente, sus fuentes exactas. No vuelve a ensamblar, construir, distribuir o estimar. Modelos frozen mínimos para comparaciones factuales, resultados de sesión, evidencia de no asignación y salida vinculada. ProducerSessionLinks es evidencia opcional explícita del productor, no un matcher.

La salida contiene identidad 7.1, fingerprint de evaluación, comparaciones, linajes, no asignadas, referencias de carga/contexto y limitaciones. Tiene fingerprint privado determinista y `activation_authorized=False`. No hay consumidor productivo, IO en el adaptador, cache global, score compuesto, reloj o UUID aleatorio. El ensamblador anterior no se modifica.

## 5. Comparaciones implementadas

Frecuencia prevista/asignada, solicitada/asignada, prevista/construida; diferencias netas globales y por disciplina; duración nominal semanal y por disciplina; volumen en minutos si la cantidad prescriptiva equivalente ya existe; y campos de intención por vínculo verificado. Solo restas de cantidades equivalentes, conteos disjuntos e igualdad de clasificaciones. No se calculan porcentajes, ni siquiera con denominador positivo.

Los datos de carga se referencian desde ExistingEvaluation. Se conserva DEFERRED la comparación asignada/estimada del 7.1. No se recalculan carga, calidad, intervalos o confianza ni se alteran tolerancias/guards.

## 6. Vinculación de fuentes

Se verifica primero el sello determinista completo del contrato 7.1. Cada expansión exige SourceReference con el mismo hash y su identidad/semana/contexto: intent, resultado, artefacto íntegro, búsqueda y validación de candidato. Las fuentes suministradas de otra revisión/deportista/semana quedan fuera y se explica su falta; los hechos ya sellados del 7.1 no se sustituyen con ellas.

El candidato requiere su propio result_week; nunca se usa el calendario del artefacto como candidato implícito. Se reutilizan únicamente índices de linaje 7.1 o enlaces explícitos con evaluation_fingerprint, EvaluationIdentity completa —incluida ruta y rol de calendario— y productor declarado. Duplicados, índices extranjeros o vínculos contradictorios se rechazan. No se buscan correspondencias nuevas por fecha aproximada, deporte, minutos, nombre o score.

Un hash asegura vinculación al snapshot suministrado, no autenticidad externa de la declaración del productor. Los enlaces heredados conservan el límite del matching exacto por atributos ya declarado en 7.1; el adaptador no los presenta como UUID persistentes.

## 7. Reconciliación de sesiones

SATISFIED significa que, en el alcance prescriptivo comprobado, hay construcción, asignación y los campos comparados coinciden. **No significa sesión realizada, adherencia, equivalencia fisiológica o certificado de todas las propiedades del workout.** PARTIALLY_SATISFIED describe una parte conocida —por ejemplo, construida no asignada— o campos verificablemente distintos. NOT_SATISFIED se usa ante evidencia explícita de no construcción, no ante una ausencia de datos.

NOT_EVALUABLE conserva información incompleta; AMBIGUOUS identifica linajes no resueltos que ya estaban declarados ambiguos. Una sesión únicamente planificada sin evidencia de construcción no se declara satisfecha. No se crea un estado de exclusión justificada porque los contratos actuales no lo aportan como estado general inequívoco.

Los índices de resultado se cuentan una vez. Filas de intent y filas de resultado sin vínculo son vistas distintas, no sesiones físicas para sumar. El informe conserva por separado los resultados asignados sin vínculo, sin llamarlos automáticamente adicionales. Inventario construido parcial mantiene total desconocido y subtotal conocido disjunto.

## 8. Frecuencia

El target es TOTAL, incluida fuerza. Dobles son dos sesiones individuales; no se crean bricks. Se distinguen solicitud explícita sujeta a ajustes existentes, intención resuelta explícita y captura observacional legacy. No se convierte una preferencia en hard nuevo.

Las diferencias por disciplina pueden existir aunque el total global coincida. Adicionales/ausentes globales son diferencias netas de conteo, no prueba de identidad o sustitución. Si no existe intención expandible, sus cantidades semanales ya vinculadas pueden compararse, pero los objetivos por disciplina siguen desconocidos. Un objetivo desconocido nunca se rellena con cero.

## 9. Intención deportiva

Con vínculo válido se comparan disciplina, SessionType, purpose, prioridad, key_session, rol largo existente, recuperación por purpose existente, intensidad declarada, goals relacionados y duración nominal. No se infiere intensidad del tiempo. Igual deporte no demuestra equivalencia. Diferencias se llaman diferencias de campos planificados, sin concluir regresión deportiva, autorizar sustitución o regenerar contenido.

Se reutilizan LONG_TYPES y SessionPurpose.RECOVERY; no se añaden clasificaciones o fisiología. Los campos ausentes permanecen no evaluables aunque otros campos de la misma sesión sí puedan compararse.

## 10. Volumen y duración soportados

Comparaciones factuales en minutos: objetivo semanal capturado vs duración nominal asignada; objetivo de minutos por disciplina vs prescripciones correspondientes; y objetivo semanal vs volumen prescrito capturado del 7.1 cuando está disponible. Esto no iguala duración nominal, segundos de workout, tiempo real y tiempo independiente de fuerza.

No se estiman nuevos tiempos ni se convierten tiempo/distancia. No se suman distancias de diferentes deportes. Las capturas de regresión no contienen VolumeComparison expandida: esa comparación sigue no evaluable. La fuerza usa minutos legacy; sus subtotales temporales independientes no entran en estas sumas.

## 11. No asignadas

Por intent se conservan deporte, rol, prioridad, minutos, carga asignada previa si existe, motivo original, fuente y ámbito. Se distingue:

- HARD_CAP_PROVEN: código explícito de límite semanal, límite de la intención y ocupación actual suficientes para demostrar que no se añade otra sesión sin reemplazar alguna. No prueba inviabilidad de todas las distribuciones.
- LOCAL_DISCARD: motivo local explícito del colocador, sin elevarlo a prueba global.
- SEARCH_LIMIT: corte respaldado por diagnóstico vinculado de la semana; no identifica por sí solo la causa individual de exclusión.
- INSUFFICIENT_CONTEXT: input de búsqueda explícitamente insuficiente, con fuente vinculada.
- UNKNOWN: no existe respaldo suficiente para una categoría más precisa.

Si coexisten corte y contexto insuficiente, se conserva como categoría principal el corte observado; las fuentes retienen los demás detalles. No se deduce causalidad por frecuencias de rechazo de ramas. Nunca se reubica/elimina una sesión ni se afirma inviabilidad global.

## 12. Comparaciones parciales

FactualComparison conserva sujeto, magnitud, unidad, target/result, diferencia válida, subtotal conocido separado, fuentes, requisito, coverage y finding. Coverage reutiliza COMPLETE/PARTIAL/UNAVAILABLE y distingue NOT_APPLICABLE. COMPLETE exige ambos valores equivalentes; PARTIAL no permite diferencia total ni MATCH/DIFFERENT de un total desconocido. Los campos de sesión tienen su propia cobertura.

La matriz separa comparaciones semanales/por deporte de campos de sesión. Sus totales no son una medida estadística ni una puntuación deportiva. Los conteos de estado de linaje de intent se separan de los resultados sin vínculo para evitar doble contabilización.

## 13. Información desconocida

Se conserva None, no cero, cuando falta target, resultado, construcción, cuerpo de intent o vínculo. Los campos de otra revisión no completan un resultado parcial. Diferencia desconocida no es ausencia de diferencia. Los motivos de no comparación son explícitos y se incluyen limitaciones de contexto/fallback copiadas de la validación vinculada.

## 14. Matriz efectiva

El auditor `audit_intent_outcome.py` rodea la misma ejecución 7.1 con un consumidor puro y devuelve exactamente el mismo contrato anterior. Captura sus fuentes ya calculadas en el último pase, incluidas las observacionales NULL, sin reconstruirlas a partir de un conteo. **Las 239 salidas coinciden byte a byte con las capturas 7.1 autorizadas**, y se reutilizan esas mismas identidades. Detalle por semana/sesión exclusivamente privado.

| Escenario | Evaluaciones | Construidas | Asignadas | Comparaciones completas | No evaluables |
|---|---:|---:|---:|---:|---:|
| current-null | 47 | 238 | 238 | 564 | 329 |
| current-target6 | 47 | 282 | 282 | 846 | 47 |
| reference-target6 | 49 | 294 | 294 | 882 | 49 |
| reference-race-cap | 49 | 294 | 293 | 882 | 49 |
| double-target6 | 47 | 282 | 282 | 846 | 47 |
| Total de escenarios solapados | 239 | 1.390 | 1.389 | 4.020 | 521 |

Son 4.541 comparaciones semanales/por disciplina: 4.014 MATCH, seis DIFFERENT y 521 UNKNOWN. PARTIAL/NOT_APPLICABLE: cero en esta cohorte, con semántica cubierta por tests sintéticos. Las seis diferencias corresponden a varias vistas de **una sola sesión** no asignada, no a seis pérdidas. No hay sesiones adicionales netas. El volumen de workouts no capturado y los targets observacionales NULL ausentes explican comparaciones desconocidas; no se fabrican nuevos objetivos.

Frecuencia prevista/asignada agregada: carrera 247/247, ciclismo 436/436, natación 239/238 y fuerza 468/468. Los conteos de entrenamiento excluyen competición. El estado prescriptivo es SATISFIED para 1.389 linajes y PARTIALLY_SATISFIED para uno construido/no asignado. No hay NOT_BUILT ni ambigüedades en estas capturas; ambos casos se prueban sintéticamente. Hay 13.890 comparaciones de campos completas, diez no evaluables para la sesión sin resultado y cero diferencias verificadas entre campos de sesiones asignadas.

La no asignada es SWIM_TECHNIQUE de prioridad SUPPORT, con motivo `WEEKLY_LIMIT_INCLUDING_COMPETITION`. El límite y la ocupación actual respaldan HARD_CAP_PROVEN en el ámbito de añadir sin reemplazo; `global_infeasibility_claimed=False`. Sus minutos/carga conocidos y procedencia se conservan en el detalle privado. SATISFIED de las necesidades observacionales NULL no significa que exista un target explícito del deportista ni actividad completada.

## 15. Matriz de candidatos

Ocho candidatos, separados de los efectivos por identidad/ruta/calendario. Pueden compararse frecuencias y metadatos prescriptivos vinculados, sin heredar construcción, volumen de workouts, carga reconciliada o búsqueda del calendario efectivo. Roles repetidos pueden permanecer ambiguos. Mejor score no implica mejor satisfacción de intención. La evidencia de cobertura insuficiente y fallback se conserva literalmente por referencia; ningún candidato se activa o certifica como horizonte completo.

| Escenario | Candidatos | Linajes asignados | Construcción desconocida | Comparaciones completas | No evaluables |
|---|---:|---:|---:|---:|---:|
| current-null | 2 | 8 | 8 | 14 | 24 |
| current-target6 | 2 | 12 | 12 | 26 | 12 |
| reference-target6 | 1 | 6 | 6 | 13 | 6 |
| reference-race-cap | 1 | 6 | 6 | 13 | 6 |
| double-target6 | 2 | 12 | 12 | 26 | 12 |
| Total | 8 | 44 | 44 | 92 | 60 |

Las 92 comparaciones completas coinciden; 60 siguen desconocidas. PARTIAL/NOT_APPLICABLE: cero en esta cohorte. Hay 440 comparaciones de metadatos prescriptivos completas y cero diferencias de campos, pero **los 44 estados de satisfacción siguen NOT_EVALUABLE** por construcción desconocida. Frecuencia prevista/asignada: carrera 14/14, ciclismo 14/14, natación 8/8 y fuerza 8/8. No se declaran cero sesiones no asignadas: su partición no está aportada para ese candidato. No hay nuevos vínculos ambiguos en estas ocho capturas; el caso se mantiene explícito y probado. Se conserva la comparación 6.5 de cinco mejores/tres peores sin utilizarla como criterio de satisfacción. No hay diferencia respecto a las 239 + ocho evaluaciones anteriores.

## 16. Limitaciones

No hay nuevas políticas de equivalencia, exclusión, tolerancia, tempo, distancia, incertidumbre o compensación. No hay observaciones de entrenamientos realizados. Solo se comparan metadatos y cantidades que las fuentes actuales soportan; no se certifica todo el contenido fisiológico de las recetas. Los vínculos declarados requieren un productor confiable; la ambigüedad no se resuelve buscando una coincidencia más conveniente.

Las evaluaciones previas no son cohortes independientes para inferencia estadística. Sus escenarios se solapan. Los estados de campo/linaje y sus conteos no deben sumarse como cargas, sesiones físicas o puntuación global. Los warnings públicos y el guard de aceptación siguen siendo los existentes.

## 17. Pruebas

32 pruebas nuevas: satisfacción prescriptiva, parcialidad/no construcción, adicionales, deportes, desconocido/cero, unidades, volumen/duración, linaje/enlaces, duplicidad, scopes ajenos, prioridad y motivos, caps demostrados/cortes/contexto, candidato/fallback, dobles y ausencia de brick, fuerza partial/legacy, determinismo, inmutabilidad y falta de estimadores nuevos. Las 36 pruebas 7.1 se mantienen. La selección conjunta pasa 68 pruebas.

Validación final sobre copia aislada de HEAD más las fuentes pendientes 7.1/7.2, idénticas a los bytes finales de Python del working tree:

- Backend completo: **2.255 passed, 8 warnings, 684,77 s**; referencia 2.223 + 32 nuevas. Sin fallos, skips o casos desactivados. Warnings existentes de dependencias, serialización y fixtures.
- Dirigidas: **261 passed**, un warning, 95,04 s: 153 bloque 6 + 36 bloque 7.1 + 32 nuevas + 40 de carga. Incluyen oráculos exhaustivos pequeños existentes.
- Cuatro comparaciones sintéticas reproducibles correctas con el auditor 6.4.
- Cinco replays y matrices correctos; bytes íntegros 4B–6.5 y 7.1; 468 partial, cero elegibles, cero activaciones, cero cambios de duración legacy.
- Compileall de aplicación/scripts y fuentes nuevas/modificadas; `git diff --check`, whitespace/UTF-8 de archivos nuevos y guard de preservación correctos. Configuración privada temporal de pruebas retirada.

No se repiten frontend/build: no hay contratos públicos, dependencias o interfaz afectados. Los tiempos se midieron con otras validaciones concurrentes y no son un benchmark aislado o una exigencia de equivalencia temporal. Durante los tests se separaron explícitamente los fixtures de corte y de contexto insuficiente: el fixture original contenía ambos, y la precedencia documentada del corte se mantenía correctamente.

## 18. Artefactos protegidos

Pasan las comparaciones de bytes de artefactos, workouts/calendarios/fingerprints, diagnósticos y reportes temporales 4B–6.5; se añaden las cinco capturas completas 7.1 con sus 239 efectivos y ocho candidatos. Nuevos resultados exclusivamente en archivos `block7-2-*` de la copia aislada. No se sobrescriben las capturas originales. Se conservan las 468 partial, cero elegibles y cero activaciones previas, con fuerza legacy. Evidencia y matriz detallada privadas en `backups/block7-2-validation/candidate2/informe/`; manifiesto final en `backups/block7-2-validation/final-validation.json`.

## 19. Archivos

Nuevos: `backend/app/domains/planning/intent_outcome.py`, `backend/tests/test_intent_outcome.py`, `backend/scripts/audit_intent_outcome.py` y este documento. Única modificación anterior: `backend/tests/test_unified_evaluation.py`, cuyo test de aislamiento ahora permite exactamente el adaptador shadow autorizado y sigue prohibiendo consumidores productivos de ambos módulos. Mantiene sus 36 casos. No se modifica `unified_evaluation.py`, su auditor, su documentación ni formatos/salidas del 7.1.

## 20. Repositorio

Sin staging, commit o push; mismo HEAD y rama, índice vacío. Cuatro cambios frontend y 36 históricos intactos. **1.574 de los 1.575 archivos congelados siguen idénticos**, incluida toda la base original de 1.457; única excepción autorizada: test de aislamiento 7.1, cuyo diff exacto se conserva. El resto del trabajo 7.1 y sus capturas están intactos. Cuatro archivos nuevos 7.2 y ese único test actualizado. La validación usa copia aislada de HEAD más el trabajo pendiente 7.1/7.2; PostgreSQL local verificado, únicamente bases desechables de pruebas y configuración privada temporal retirada al terminar. No cambios de datos reales, planes activos, API/schema públicos, migraciones, preferencias, workouts, fechas, carga, duraciones, presupuestos, warnings o aceptación.

## 21. Dictamen

7.2 queda cerrado técnicamente en su alcance de adaptador factual shadow, con regresión y todas las identidades protegidas verificadas. No se impone cobertura completa. La comparación detallada de carga y su incertidumbre, generación unificada de avisos y responsabilidades del 8 siguen fuera de esta implementación. No hay activación de calendario o fuerza.

## 22. Siguiente incremento exacto recomendado

Reconciliación detallada de carga e incertidumbre **en shadow**, con fuentes vinculadas al mismo resultado: distinguir presupuesto, asignación, estimación/subtotal, cobertura y calidad existentes, incluida la carga no asignada únicamente si hay evidencia calculada válida. Reutilizar métodos actuales, sin fórmulas alternativas, confianza fabricada, ajustes automáticos o cambios de aceptación. El encargo 7.2 reserva expresamente ese incremento; no se implementa aquí. Posteriormente quedarán avisos/trade-offs derivados y agregación/handoff al 8, sin renumerar la hoja de ruta original ni activar políticas.
