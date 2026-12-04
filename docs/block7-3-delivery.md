# Bloque 7.3 — Load Reconciliation and Uncertainty, exclusivamente shadow

## 1. Alcance original recuperado

La hoja de ruta original, sección M de `coherent-weekly-planning-engine-design.md`, exige en el 7 evaluación única intención/final, avisos derivados, trade-offs y conciliación de carga con incertidumbre. No confundir review/unknown con cumplimiento certificado. Se contrastan preparación del 7, entregas 7.1/7.2, cierre del 6 y cierre 4B. Este incremento implementa el adaptador de carga recomendado por 7.2, conservando generador/aceptación y todos los límites anteriores. El 7.4 de avisos y el bloque 8 no se implementan.

## 2. Auditoría de fuentes de carga

Rutas de dominio relativas a `backend/app/domains/planning/`, salvo indicación. Fuente de verdad significa autoridad para esa magnitud, no equivalencia entre magnitudes.

| Magnitud / fuente | Unidad | Método | Significado | Procedencia | Cobertura | Momento | Dependencias | Límites | Duplicidades |
|---|---|---|---|---|---|---|---|---|---|
| Presupuesto: WeeklyTrainingBudget.target_load en `weekly_budget.py` | load_points del plan | baseline/ajustes vigentes | objetivo previo a prescribir | historia/contexto/temporada | puede ser desconocido; horizonte semanal | antes de intención | baseline, fase, disponibilidad, competición | no es carga medida; floor/ceiling no son confianza estadística | copia en intent y WeeklySessionPlan |
| Disciplina: DisciplineBudget.target_load | misma escala planificada | reparto vigente | objetivo de carga, no minutos/distancia | presupuesto y composición | por deporte; algunos targets pueden faltar | antes de sesiones | metas/shares y datos disponibles | no rellenar target ausente con cero | SportCompositionIntent.allocated_load es proyección relacionada |
| Sesión prevista: SessionIntent.allocated_load | puntos planificados | `_needs`/asignación existente | objetivo previo a construcción/colocación | Weekly Intent vinculado | lista prevista, con campos opcionales | antes del builder | composición/roles | no es estimación independiente del workout | SessionPrescription.target_load puede conservarlo |
| Asignada: SessionPrescription.target_load | puntos planificados | prescripción vigente | cantidad asignada al entrenamiento planificado | resultado concreto | solo colocadas; competición excluida | prescribir/distribuir | sesión, rango y fase | no esfuerzo observado; no duración | week.planned_load y reconciliación agregan estas filas |
| Objetivo de construidas | puntos planificados derivados | suma de targets de intents con construcción conocida | asignación prevista asociada al contenido construido | linajes 7.1/7.2 | exige identidad/construcción suficientes | adaptador shadow | intent y linaje | no confundir con carga estimada de construidas | solapa otras vistas; no sumarlo otra vez al total |
| Estimación asignada: PrescribedLoadEstimate / WeeklyLoadReconciliation, `prescribed_load.py` | escala común de reconciliación existente | calculadores actuales por extremos, midpoint ya existente y fallback | proxy de carga del contenido prescrito | definición del workout y referencias existentes | COMPLETE/PARTIAL/UNAVAILABLE; calidad MEDIUM/LOW | build_preview_artifact | pasos, targets soportados, duración legacy | no medición fisiológica; puede haber número con cobertura partial | VolumeComparison copia agregados; no recalcularlos |
| Estimación de construidas no asignadas | misma escala existente | `estimate_prescribed_load` actual, solo si aún no existía cálculo | estimación del draft inmutable no colocado | inventario real + recibo ligado a evaluación/resultado | según estimador, sin forzar complete | auditoría local, una vez por workout pendiente | draft y snapshot de build | ausente sin receta/vínculo; no inventar tiempo ni fórmula | no volver a contar el draft como asignado |
| Carga objetivo de no asignadas | puntos planificados | suma de targets vinculados | exposición prevista ausente del resultado | estado UNASSIGNED con intent | total o subtotal explícito | adaptador | partición/linaje | no imputar toda desviación semanal a esta suma | subgrupos construida/no construida/desconocida son disjuntos |
| Carga observada | load_points/points según fuente original | calculadores de actividad vigentes | actividad observada, no prescripción | no hay fuente pertinente vinculada en estos inputs | UNKNOWN en 7.3 | no se calcula | requeriría su propio ámbito y fuente | no usar baseline histórico como actividad completada de esta semana | no sumarla a estimaciones planificadas |

`weekly_budget.py` declara `LOAD_UNIT=load_points` y `EXISTING_COMBINED_TRAINING_LOAD_UNIT`; `reconcile_plan_load` ya agrega los métodos endurance y fuerza. El nombre `load_units` reutiliza la etiqueta interna 7.1 para esa escala; no introduce conversión numérica. Las magnitudes originales permanecen en sus snapshots, incluidas varianzas/porcentajes anteriores y guard de aceptación.

## 3. Compatibilidad de métodos y unidades

| Fuente/método | Operación soportada | Limitación conservada |
|---|---|---|
| cycling_power, running_pace, swimming_css del calculador endurance 0.7b.1, a través de PrescribedLoad 0.8G.2E.1 | suma/comparación diagnóstica en la escala existente | targets/referencias, no esfuerzo observado ni calibración entre deportes |
| strength_rpe del calculador manual 0.7e.1 a través de PrescribedLoad | misma agregación ya existente | RPE prescrito, calidad LOW; duración efectiva legacy |
| duration_only, strength_duration | referencia/subtotal de la proyección existente | partial/LOW no se convierte en total completo |
| Objetivos de presupuesto/sesión y asignación | diferencias aritméticas declaradas contra la proyección en la escala vigente | no igualdad semántica entre target y estimación ni equivalencia fisiológica |
| Método/versión/agregador no soportado | no evaluable | no sumar solo porque tenga un número |
| Unidad o familia incompatible, distinto sujeto o sin fuente común verificable | no evaluable | no conversiones arbitrarias ni mezcla de semanas/sesiones |
| Observación externa no vinculada | no evaluable | no hay adaptador de actividad observada en este incremento |

La lista admitida procede de los seis métodos que emite actualmente `_step_estimates`. HEART_RATE existe en el dominio endurance, pero no se emite como método de PrescribedLoad en esta versión: no se admite una etiqueta introducida desde fuera como prueba suficiente de comparabilidad. Una nueva versión requeriría revisión explícita del contrato. Todas las comparaciones de este adaptador están dentro de la misma identidad 7.1/7.2; el helper exige además igual sujeto y fuente compartida.

## 4. Contratos reutilizados

UnifiedWeekEvaluation/EvaluationIdentity/SourceReference e IntentBuildSnapshot del 7.1; IntentOutcomeReconciliation, FactualComparison y compare_values del 7.2; PrescribedLoadEstimate, métodos/versiones y `rounded` existentes; artefacto, presupuesto, SessionIntent/Prescription y diagnósticos existentes. No se modifican formatos 7.1/7.2 ni contratos públicos. Las comparaciones de volumen/duración 7.2 se referencian sin calcular nuevas duraciones.

## 5. Arquitectura implementada

`load_outcome.py` añade un adaptador puro `reconcile_load` y contratos frozen de magnitud, comparación, relación aritmética, fila de sesión y salida. UnassignedLoadEvidence/SuppliedWorkoutLoad permite aportar una estimación ya calculada y vinculada al inventario real. No retiene referencias mutables a workouts en la salida: solo valores, tuplas y referencias a snapshots.

Se validan sellos/versiones 7.1/7.2, evaluación/identidad/ruta/calendario y snapshots fuente. Un inventario suplementario exige misma evaluación, resultado, intent, atleta/semana/contexto, snapshot de build y workout íntegro, con IDs únicos. Fuentes ajenas no completan datos ausentes; duplicados o contradicciones de linaje/receta se rechazan. El adaptador no llama estimadores, builders, búsqueda, DB o servicios.

El auditor reutiliza la ejecución de los cinco escenarios anteriores y consume exactamente las salidas existentes. Reutiliza estimaciones asignadas del artefacto. Para el único draft construido/no asignado sin estimación previa, llama una vez al estimador existente **fuera** del adaptador, conservando recibo y snapshot de build privados. No se vuelve a calcular ninguna estimación asignada ni se genera una receta nueva.

## 6. Comparaciones válidas

Por semana y disciplina: presupuesto vs asignada; asignada vs estimada asignada; presupuesto vs estimada asignada; objetivo de construidas vs asignada; estimación de construidas vs estimación de asignadas; y presupuesto vs suma de objetivos de sesión. Cada comparación conserva magnitudes, unidad, fuentes/métodos/cobertura en las medidas vinculadas, diferencia firmada, valor absoluto y porcentaje relativo si el denominador es positivo.

La diferencia se obtiene de Decimals originales sin redondeo intermedio nuevo. Solo el porcentaje final usa `prescribed_load.rounded` (dos decimales, HALF_UP). Denominador cero o desconocido produce porcentaje None con razón explícita; no se cambia el porcentaje histórico que pudiera figurar en otro contrato. No se introducen tolerancias, umbrales de desviación, ajuste de carga o decisión de aceptación.

## 7. Parciales y no evaluables

Un total solo existe con cobertura COMPLETE y componentes disjuntos/verificables. PARTIAL conserva un subtotal conocido separado, sin diferencia total o porcentaje. UNAVAILABLE no se convierte en cero. NOT_APPLICABLE representa ausencia explícita de workout construido para estimar. Una suma vacía conocida puede ser cero; una construcción desconocida sin componentes conocidos sigue no disponible.

Cuando métodos, unidades, sujeto o procedencia son incompatibles no se suma ni compara. Métodos/versión de estimación desconocidos se conservan como razón de no evaluabilidad, sin reinterpretar su número. Una comparación parcial no supone fracaso deportivo ni se usa para escoger calendario.

## 8. Descomposición de diferencias

Sean B presupuesto, T suma de objetivos de intents, A asignación colocada, E estimación de asignadas y U la carga objetivo identificada como no asignada:

- `(E − B) = (A − B) + (E − A) + residuo` cuando las tres magnitudes son comparables y completas.
- `(T − A) = U_conocida + residuo_no_atribuido` cuando se puede restar el subtotal identificado sin duplicación.
- `(A − B) = (T − B) − U_conocida + residuo` separa la diferencia previa de asignación de la exposición no colocada.
- `E_construidas = E_asignadas + E_construidas_no_asignadas + residuo`, solo con cobertura suficiente.
- `T = T_construidas + T_no_construidas + residuo`, con construcción completa conocida.

Son identidades aritméticas, no explicaciones causales. Cada relación registra sus operandos y residuo exacto; con información insuficiente no se rellena con cero. Las relaciones no se suman entre sí. La vista `not_built_target` puede solapar no asignadas y se marca OVERLAPPING_VIEW; los subgrupos de no asignadas BUILT/NOT_BUILT/UNKNOWN son DISJOINT_COMPONENT. Se rechazan componentes repetidos y se cuentan índices/IDs una vez.

## 9. Incertidumbre

Se preservan métodos, warnings y calidad originales. Min/max respaldados se conservan por sesión y se suman solo para un conjunto completo/disjunto en la escala existente. Son extremos de proyección, no intervalos estadísticos. En partial no se presentan extremos de un subtotal como intervalo del total. Se reutiliza el value/subtotal ya calculado; no se calcula un midpoint nuevo, ni se usa el intervalo de fuerza temporal para recalcular carga.

La cobertura de carga puede ser COMPLETE con calidad LOW mientras el tiempo independiente de fuerza sigue partial. Ninguna de ambas condiciones autoriza fuerza temporal, bloqueo por confianza o certificado fisiológico. BaselineConfidence y los rangos presupuestarios no se convierten en confianza estadística del nuevo diagnóstico.

## 10. Carga por disciplina

Se separan carrera, ciclismo, natación y fuerza conforme a los deportes soportados en Weekly Intent. Se conservan por deporte su presupuesto, targets, asignación, estimaciones, subgrupos de no asignadas y relaciones posibles. Un deporte sin filas en un ámbito completamente conocido tiene suma vacía cero; un target de disciplina ausente permanece desconocido. No se inventan otras disciplinas ni se convierten distancias/volúmenes en puntos.

Las dobles siguen siendo sesiones individuales identificadas; no se deduplican por deporte o por compartir fecha y no se crean bricks. Una receta de mismo contenido puede corresponder a dos intents distintos; la identidad de ocurrencia, no la igualdad del número, controla el conteo.

## 11. Relación con volumen y duración

Se conservan las comparaciones nominal_duration/workout_volume_minutes del 7.2, incluidas las no evaluables. No se suman minutos con puntos ni se ajustan targets para hacer coincidir presupuesto y estimación. La duración del workout se utiliza exclusivamente dentro del estimador existente cuando todavía falta ese cálculo; fuerza conserva duración legacy y sus 468 diagnósticos temporales partial permanecen protegidos.

## 12. Natación construida y no asignada

Se comprueba el intent, prioridad SUPPORT, rol SWIM_TECHNIQUE y motivo `WEEKLY_LIMIT_INCLUDING_COMPETITION` del escenario reference-race-cap. Se vinculan su target, duración y draft inmutable, estimación suplementaria y snapshot de build al mismo resultado. No hay asignación colocada de esa sesión: no se confunde su target previo con carga efectivamente asignada al calendario.

El alcance del cap sigue siendo la ocupación actual semanal, sin prueba de inviabilidad global. No se compensa, mueve o modifica la receta. La auditoría confirma una sola estimación suplementaria, método swimming_css, coverage COMPLETE y calidad LOW por pasos de distancia con segundos estimados. Se conservan el valor y el intervalo ya producidos por el estimador existente, no un midpoint nuevo. Su target previo y su estimación son magnitudes diferentes; no existe una prescripción colocada de esa sesión.

En esta semana concreta B=T y la diferencia T−A coincide aritméticamente con el target identificado de la no asignada. La diferencia E−B tiene **dos términos distintos**, A−B y E−A: no se imputa entera a la natación. A su vez, E_construidas es la suma verificable de E_asignadas y la proyección del draft no asignado. Los cinco residuos semanales son cero, sin afirmación causal. Los operandos exactos, duración, intervalos y referencias de identidad permanecen en el detalle privado, no en documentación publicable.

## 13. Matriz de 239 evaluaciones efectivas

La matriz privada se agrupa por escenario, semana y disciplina. Incluye presupuesto, targets, asignación, carga estimada de asignadas/construidas, carga prevista no colocada, calidad/método/cobertura, diferencias válidas y residuos. Las identidades 7.1 y 7.2 permanecen exactas.

| Escenario | Evaluaciones | Comparaciones completas | Diferencia cero | Derecha menor | Derecha mayor | Residuos cero |
|---|---:|---:|---:|---:|---:|---:|
| current-null | 47 | 1.410 | 940 | 178 | 292 | 1.175 |
| current-target6 | 47 | 1.410 | 940 | 110 | 360 | 1.175 |
| reference-target6 | 49 | 1.470 | 980 | 14 | 476 | 1.225 |
| reference-race-cap | 49 | 1.470 | 975 | 23 | 472 | 1.225 |
| double-target6 | 47 | 1.410 | 940 | 110 | 360 | 1.175 |
| Total de escenarios solapados | 239 | 7.170 | 4.775 | 435 | 1.960 | 5.975 |

Hay 30 comparaciones por evaluación: seis por cada uno de cinco ámbitos (semana y cuatro deportes). Los signos agregan magnitudes/comparaciones distintas; no son un conteo de semanas con sobrecarga fisiológica. En esta cohorte se pueden comparar todos esos pares; partial/unavailable/no aplicable se prueban sintéticamente y aparecen como desconocidos en candidatos. **2.395 diferencias numéricas no son cero**, aunque se cierren las identidades aritméticas. Residuo cero no significa presupuesto cumplido, estimación exacta o calidad alta.

1.390 construidas y 1.389 asignadas, como en 7.2. Calidad de estimación asignada semanal LOW en las 239 evaluaciones. Métodos presentes en esas semanas: cycling_power 239, running_pace 239, strength_rpe 239 y swimming_css 238; la estimación de la natación no asignada se conserva aparte. Son conteos de semanas con método, no cálculos repetidos o muestras independientes. Carga observada UNKNOWN en las 239; no se utiliza historia para convertirla en actividad completada.

## 14. Matriz de ocho candidatos

Identidad/ruta/calendario propios, con contexto/fallback de los contratos anteriores. Los 44 linajes con construcción desconocida no reciben recetas o estimaciones del efectivo. Solo los targets y prescripciones realmente vinculados admiten operaciones; lo demás permanece desconocido. Ninguna aproximación a presupuesto autoriza un candidato ni certifica fronteras incompletas.

| Escenario | Candidatos | Comparaciones completas | No evaluables | Residuos cero | Residuos desconocidos |
|---|---:|---:|---:|---:|---:|
| current-null | 2 | 20 | 40 | 20 | 30 |
| current-target6 | 2 | 20 | 40 | 20 | 30 |
| reference-target6 | 1 | 10 | 20 | 10 | 15 |
| reference-race-cap | 1 | 10 | 20 | 10 | 15 |
| double-target6 | 2 | 20 | 40 | 20 | 30 |
| Total | 8 | 80 | 160 | 80 | 120 |

Las 80 comparaciones completas corresponden a cantidades presupuestadas/objetivos/asignadas declaradas, y coinciden en estas capturas. No incorporan estimación de workouts del efectivo. Las 160 restantes y los 120 residuos desconocidos no se rellenan; todos los totales semanales de estimación/construcción siguen desconocidos. No hay cambio respecto a los ocho candidatos y sus 44 linajes previos; cero activaciones, fallback intacto. Los resultados detallados conservan los ámbitos de contexto del 7.2 por referencia.

## 15. Limitaciones

No hay nueva fórmula o motor de carga, observaciones de esfuerzo, calibración entre deportes, compensación automática o score global. La escala común es la ya usada por el planificador y conserva sus aproximaciones. Los recibos externos requieren productor confiable: los hashes aseguran vinculación, no autenticidad clínica o empírica. Los escenarios se solapan y no constituyen una muestra estadística independiente.

No se estiman workouts que no existen ni se atribuye carga desconocida a una sesión arbitraria. El residuo puede contener diferencias de asignación, información ausente u otras partidas; una igualdad numérica no demuestra causalidad. Las referencias necesitan conservar los snapshots privados para expandir su detalle.

## 16. Pruebas

43 pruebas nuevas: igualdad/exceso/defecto, diferencia asignada/estimada, identidades y residuos, partial/unavailable/no aplicable, cero y denominadores, precisión, intervalos heredados, unidades/métodos/procedencia, duplicados, sesiones no construidas/no asignadas, scopes ajenos, candidatos, disciplinas, fuerza legacy, determinismo/inmutabilidad y falta de estimadores nuevos en el adaptador. Las dobles se cubren además con el caso 7.2 existente y el replay double-target6; no se agrupan sesiones por fecha. La selección conjunta de 7.1–7.3 pasa 111 casos.

Validación final sobre copia aislada de HEAD más todas las fuentes pendientes, verificadas byte a byte contra los archivos Python finales:

- Backend: **2.298 passed, 8 warnings, 430,65 s**; referencia 2.255 + 43 nuevas. Sin fallos, skips o casos desactivados. Warnings existentes de dependencias, serialización y fixtures.
- Dirigidas: **304 passed**, un warning, 63,03 s: 153 bloque 6 + 36 7.1 + 32 7.2 + 40 previas de carga + 43 nuevas.
- Cuatro comparaciones sintéticas reproducibles y oráculos exhaustivos pequeños existentes correctos.
- Cinco replays correctos; **239 + ocho evaluaciones**, 1.390 construidas/1.389 asignadas; una estimación suplementaria, cero estimaciones asignadas recalculadas.
- Compileall de aplicación/scripts y fuentes nuevas/modificadas; `git diff --check`, whitespace/UTF-8 de nuevos archivos, privacidad y preservación correctos. Configuración privada temporal de pruebas retirada.

Los tests detectaron fixtures que intentaban comparar sujetos distintos o tratar un número parcial como total; se ajustaron a la semántica exigida sin debilitar la comprobación. No se modifica ningún calculador para hacer pasar las pruebas. No se repiten frontend/build: no cambian API pública, dependencias o interfaz; los cuatro cambios ajenos siguen intactos. Tiempos medidos con otras validaciones concurrentes, sin afirmación de benchmark aislado.

## 17. Identidad protegida

Los cinco replays conservan bytes de artefactos, workouts/calendarios/fingerprints, diagnósticos 6.2–6.5, informes temporales/elegibilidad, 239 + ocho evaluaciones 7.1 y las comparaciones 7.2. La auditoría escribe prefijos 7.3 separados, con un recibo privado adicional para el cálculo que faltaba. No se sobrescriben las capturas originales. Se mantienen **468 partial, cero elegibles, cero activaciones y cero cambios de duración legacy**, sin activar búsqueda experimental en la ruta efectiva ni alterar fallback. Evidencia privada bajo `backups/block7-3-validation/candidate2/informe/`; manifiesto final `backups/block7-3-validation/final-validation.json`.

## 18. Archivos

Nuevos: `backend/app/domains/planning/load_outcome.py`, `backend/tests/test_load_outcome.py`, `backend/scripts/audit_load_outcome.py` y este documento. Solo cambia el test de aislamiento de `test_unified_evaluation.py`: permite exactamente load_outcome como consumidor shadow autorizado y sigue prohibiendo consumidores productivos de 7.1/7.2/7.3. No cambian los ensambladores, adaptador 7.2, auditores anteriores o schemas públicos.

## 19. Estado del repositorio

Rama `sprint-0.8a-authentication`, HEAD `cdacd28a6b887cae69a4edfbf70c2ecda6ee6519`, índice vacío. **1.703 de los 1.704 archivos anteriores siguen idénticos**, incluida la base original de 1.457; única modificación autorizada, el test de aislamiento, cuyo diff exacto se conserva. Se preservan los cuatro cambios frontend, 36 históricos, trabajo pendiente 7.1/7.2 y datos/evidencias privados. Cuatro archivos nuevos 7.3 y ese único test actualizado. No staging, commit o push.

Se trabaja en copia aislada de HEAD más fuentes pendientes. Las pruebas usan PostgreSQL local verificado y bases desechables de fixtures; se retira la configuración privada temporal al finalizar. No se modifican datos reales, planes activos, preferencias, migraciones, API pública, recetas, duraciones/carga efectivas, presupuestos, fechas, warnings o guard de aceptación.

## 20. Dictamen

7.3 queda técnicamente cerrado como reconciliación factual de carga en shadow, con incertidumbre explícita, todas las verificaciones superadas y sin cambios de decisiones. No se exige cobertura completa: los candidatos y la actividad observada conservan desconocidos. La duración independiente de fuerza, activación de calendario, avisos del 7.4 y bloque 8 siguen fuera de esta entrega.

## 21. Siguiente incremento exacto recomendado

7.4 — Generador unificado de avisos, inicialmente shadow: derivar avisos y trade-offs de evaluaciones vigentes 7.1–7.3 con procedencia/ámbito, evitar avisos obsoletos o duplicados y conservar unknown/review. No convertir diferencias numéricas o calidad LOW en nuevos bloqueos, ajustes o activaciones. Antes de cualquier integración pública, fijar un contrato revisable y regresión de warnings/guard existentes. No se implementa en 7.3; el bloque 8 mantiene comparación y eventual activación tras revisión explícita.
