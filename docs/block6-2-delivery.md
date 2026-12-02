# Bloque 6.2 — Search Diagnostics

Nota de publicación: documento histórico de diseño/implementación, previo a la consolidación Git autorizada. Los estados de HEAD, índice y ausencia de commits descritos aquí corresponden a aquella entrega. Las evidencias locales mencionadas no se incorporan al repositorio; no contienen enlaces públicos a capturas privadas.

## 1. Auditoría inicial

Implementación exclusivamente observacional, conforme a `block6-implementation-design.md` y `block6-planning-preparation.md`. Referencia: rama `sprint-0.8a-authentication`, HEAD `7308e4a64fdeb4087330f27f75238ad9a8ebde35`, 2.034 pruebas backend. Se revisaron los contratos, Weekly/Session Intent, frecuencia, compatibilidad, distribuidor y suites existentes. Antes de editar se congelaron hashes de 662 archivos preexistentes y las dos fuentes modificadas en `informe/block6-2-baseline/`. Las capturas privadas permanecen locales.

## 2. Algoritmo identificado

DFS acotado sobre una asignación de fecha por sesión movible; los dominios contienen los días que superan los predicados individuales. Orden MRV estable por tamaño de dominio e índice; con target explícito se priorizan además largos con día preferido y sesiones clave. En esa ruta, las ramas ordenan preferencia del largo, descanso, conservación de fecha y fecha. No se han cambiado estos órdenes.

La asignación original se valida como semilla. Cada hoja completa se compara mediante la tupla lexicográfica existente de costes y fechas de desempate. No existe nueva semilla, poda, evaluación ni score. El límite sigue siendo **12.000 entradas DFS admitidas por llamada**, no por semana ni horizonte. El adaptador estructural puede efectuar dos llamadas: intento completo, seguido del subconjunto retenido si falla. Si el completo excede el límite semanal, se omite y se conserva su razón. Los unplaced mantienen el tratamiento y las identidades anteriores. Sin testigo se devuelve el calendario original conforme al fallback legacy; no se certifica ese retorno como válido.

## 3. Contratos implementados

`calendar_search_diagnostics.py` reutiliza `FrozenModel`. `CalendarSearchDiagnostics` separa entrada, dominios, búsqueda, testigo, score, alcance y limitaciones. Contadores enteros estrictos no negativos; validación de particiones y cotas. `CalendarSearchReport` vincula atleta, contexto, fingerprint del plan, conteos finales e intentos. Versión privada `0.8G.2E.1-calendar-search-diagnostics-6.2`.

Captura mediante `ContextVar`, restaurada incluso ante excepciones y anidamiento; pruebas de aislamiento entre tareas concurrentes. Callback diagnóstico opcional independiente: `status_observer` conserva su bool original. La aplicación expone una propiedad efímera, reiniciada al comenzar; retiene solo el último pase tras adaptación numérica. No se serializa en API, artefacto, persistencia ni fingerprint, ni interviene en decisiones. No contiene reloj, aleatoriedad o tiempos operacionales.

## 4. Estados soportados

| Dimensión | Valores y significado |
|---|---|
| outcome | `WITNESS_IN_CHECKED_MODEL`, `NO_WITNESS_IN_CHECKED_MODEL`, `NOT_EVALUATED` |
| termination | `EXHAUSTED_CHECKED_MODEL`, `NODE_LIMIT`, `NO_MOVABLE_SESSIONS` |
| input_quality | `KNOWN_FOR_CHECKED_SCOPE`, `INSUFFICIENT` por duración desconocida, `INVALID` por rango semanal invertido |
| optimality | `WITHIN_CHECKED_MODEL` solo con testigo, sin cortes y entrada conocida para ese alcance; de otro modo `NOT_PROVEN` o `NOT_EVALUATED` |
| global_feasibility | Siempre `NOT_EVALUATED` |

Testigo y optimalidad son conceptos separados. Ausencia de testigo con cortes significa búsqueda incompleta; sin cortes significa ausencia en el modelo comprobado, nunca inviabilidad global. El retorno sin movibles conserva el callback legacy True, pero diagnostica `NOT_EVALUATED`. La calidad no equivale a una revalidación universal de entradas ni certifica fijos o fronteras.

## 5. Semántica de contadores

| Campo | Unidad |
|---|---|
| domain_probes | Una consulta real sesión/día al predicado individual |
| domain_sizes | Días admitidos para cada movible en su orden original |
| domain_rejections | Consultas rechazadas, agrupadas por primer fallo observado |
| states_visited | Entradas DFS admitidas, incluida raíz y hojas |
| branch_attempts | Una opción de fecha considerada desde un estado parcial |
| branch_rejections | Opciones rechazadas antes de recursión, primer fallo |
| branch_assignments | Opciones aceptadas que solicitan una entrada recursiva |
| complete_assignments_evaluated | Hojas completas puntuadas, no estados parciales ni semilla |
| limit_cutoffs | Entradas recursivas rechazadas por presupuesto agotado |
| assigned_movable_in_witness | Todas las movibles del testigo, o unknown si no existe |

Invariantes: `domain_probes = sum(domain_sizes) + sum(domain_rejections)`; `branch_attempts = branch_assignments + sum(branch_rejections)`; en una búsqueda, `states_visited + limit_cutoffs = branch_assignments + 1`. La raíz explica el +1. La semilla se identifica aparte y puede coincidir con una hoja: no se pretende contar distribuciones únicas. `node_threshold_reached` no implica corte: alcanzar exactamente el último nodo y terminar puede ser exhaustivo. Los conteos de intención/unplaced pertenecen a la entrada del intento; el informe de aplicación referencia los totales finales ya existentes. NULL sin resultado estructural conserva unplaced desconocido.

## 6. Restricciones diagnosticadas

Dominios: `EVENT_DATE`, `FIXED_SESSION_DATE`, `SLOT_UNAVAILABLE`, `INDIVIDUAL_DURATION_EXCEEDS_SLOT`, `EXISTING_PRE_EVENT_STRENGTH_RULE`, `EXISTING_NEIGHBOR_LONG_SPACING`. Ramas: `DAILY_SESSION_LIMIT`, `DAILY_MINUTES`, `PAIR_INCOMPATIBLE`. Se conserva el orden de los predicados; cuando coinciden fallos solo se cuenta el primero. Frecuencia y capacidad semanal pertenecen al adaptador; se transportan conteos y la nota `FULL_ATTEMPT_NOT_RUN_WEEKLY_LIMIT`, sin reimplementar esas políticas.

Score blando nombrado según la ruta efectiva: descanso preferido/precompetición, largos preferidos, adyacencias de fuerza, claves, tipo y largos, spacing, adyacencias de deporte/similitud, pairing, dobles y concentración. Se reutiliza la tupla seleccionada; no hay una segunda puntuación. Los descartes no son causas demostradas de inviabilidad. Separación de claves y fuerza continúa con la política existente; no se añade un veto hard. Duración desconocida conserva la aritmética legacy, pero se señala explícitamente y no se certifica capacidad completa.

## 7. Sesiones fijas

Se cuenta la representación recibida: sesiones no movibles, incluidos eventos. Sus fechas y las fechas de objetivos bloquean el día completo como antes. No se valida su contenido/capacidad ni se infiere que esta lista represente todos los fijos de base de datos. Limitación explícita `FIXED_DATES_BLOCKED_FIXED_CONTENT_NOT_VALIDATED`. No hay arquitectura nueva, persistencia o reparación.

## 8. Fronteras semanales

Por defecto `UNDECLARED`: incluso un iterable vacío no prueba ausencia de sesiones vecinas. Un iterable sin tamaño conserva conteo unknown y no se consume para observarlo. `GENERATED_CALENDAR_SNAPSHOT` identifica el contexto proporcionado por el coordinador: semanas previas ya distribuidas y futuras provisionales. Solo se comprueba la regla actual de separación de largos del mismo tipo. Fuera del horizonte generado el contexto sigue siendo desconocido. No hay validación final multisemana, recuperación añadida ni afirmación de completitud por el mero número de vecinos.

## 9. Dobles y bricks

`pair_policy_applied` identifica únicamente la política de dobles explícitas existente. La ruta legacy puede admitir dobles según su configuración sin aplicar esa política; el diagnóstico no amplía su alcance. Swim+strength y bike+run conservan sus reglas por objetivo y sus dos sesiones individuales. No se crea un brick, orden intradía, margen ni workout combinado.

## 10. Ejemplos sintéticos

Dos sesiones de carrera, un único día y capacidad diaria uno: 14 consultas de dominio, tamaños (1,1), 12 rechazos de slot; 2 estados, 2 opciones, 1 aceptación, 1 rechazo diario, ninguna hoja ni corte. Es exhaustivo sin testigo **en ese modelo**, no una prueba global.

Una sesión y un día, con límite de prueba 2: dos estados, una hoja, umbral alcanzado y cero cortes; termina exhaustivamente. Con límite 1 se registra corte: con semilla válida hay testigo sin optimalidad probada; sin semilla válida no se confunde ausencia de testigo con inviabilidad. Los límites reducidos pertenecen solo a fixtures mediante monkeypatch.

Los tests cubren también intento completo fallido seguido de retenido, éxito completo y omisión por límite semanal; ambos intentos quedan separados. Sin movibles no se pierde el diagnóstico ni se altera el bool legacy.

## 11. Limitaciones

La instrumentación observa el modelo actual y sus carencias: no certifica todo el calendario, contenido fijo, disponibilidad global ni fronteras completas. Las comprobaciones de calidad añadidas se limitan a duración desconocida y rango semanal invertido; no capturan ni silencian excepciones previas de otros contratos. No ejecuta una búsqueda para explicar otra ni guarda todos sus candidatos. Un testigo con información insuficiente es únicamente testigo de los predicados efectivos. No se corrigen entradas o retornos legacy como efecto de diagnosticarlos.

## 12. Pruebas

30 pruebas nuevas superadas (`test_weekly_distribution_diagnostics.py`), incluyendo particiones, límites, determinismo, unknown, fijos, fronteras, dobles, callbacks, captura anidada/concurrente, intentos estructurales, NULL/explicit y limpieza tras error. Primera selección dirigida: 92 pruebas superadas; ese número se solapa con la suite y no se suma al total.

Suite backend completa: **2.064 passed, 8 warnings, 372,47 s**: las 2.034 de referencia más 30 nuevas. Ejecutada sobre snapshot aislado de HEAD con las fuentes de este bloque, PostgreSQL local y bases desechables de fixtures; configuración temporal retirada al terminar. No se usó una base de atleta ni se aceptaron planes. Evidencia local `informe/block6-2-backend.log`. Los warnings corresponden a deprecaciones/serialización y fixtures anteriores. Frontend/build no se ejecutan porque no se modifica ninguna dependencia o contrato frontend.

Compileall, diff-check y comprobación de conservación quedan registrados en `informe/block6-2-final-checks.json`. Las fuentes de runtime y los 30 tests del snapshot son las finales; la corrección posterior del script offline solo conserva el formato CRLF de los informes históricos al comparar bytes.

## 13. Identidad de artefactos y fingerprints

Auditor offline `audit_calendar_search_diagnostics.py`: cinco capturas consolidadas — current-null, current-target6, reference-target6, reference-race-cap y double-target6 — con diagnóstico apagado/encendido. Compara bytes completos con los artefactos anteriores 4B.5, incluidas sesiones, orden, fechas, workouts, duraciones, carga y fingerprints. Reconstruye y protege también los informes temporales de fuerza. No sobrescribe capturas anteriores; resultados bajo prefijo local `block6-2-`. La primera ejecución detectó exclusivamente LF/CRLF en la serialización del auditor; se mantuvo el formato histórico para la comparación estricta, sin normalizar ni cambiar sus evidencias.

Resumen reproducible en `informe/block6-2-validation.json`; las pruebas de aplicación comparan además artefactos completos con captura habilitada/deshabilitada. Strength Timing sigue shadow y fuerza mantiene duración legacy; ningún consumidor del estimador temporal cambia.

Resultado de los cinco replays: **239 intentos**, todos con testigo en el modelo; **95 exhaustivos y 144 con corte por límite**, 1.972.492 estados admitidos, 1.625.611 hojas completas y 1.327 entradas rechazadas por límite. Son 47 intentos directos NULL y 192 de semana retenida; los intentos completos/fallback adicionales se ejercitan sintéticamente. No se afirma optimalidad en los 144 intentos cortados. Estos escenarios se solapan y no representan cohortes independientes ni todos los deportes.

## 14. Rendimiento

Medición externa, fuera de cualquier diagnóstico/fingerprint: una semana sintética explícita de seis sesiones, warmup y cinco muestras secuenciales por modo, sin otra suite simultánea. Original congelado frente a nuevo sin/con captura; mismos bytes de salida. Medianas: original 0,205857 s; sin captura 0,205001 s; con captura 0,206236 s. Sobrecoste observado con/sin captura **+0,603 %**, con/original **+0,184 %**; sin/original −0,416 %. No se afirma igualdad, significación estadística o representatividad anual.

Pico tracemalloc de una llamada medida aparte: 8.904 / 9.872 / 20.296 bytes respectivamente; no es RSS ni intervalo estadístico. Evidencia `informe/block6-2-performance.json`. Memoria agregada: contadores de razones acotadas, dominios y una única tupla ganadora; captura proporcional al número de intentos del horizonte. No se almacenan todos los estados/hojas ni se explora adicionalmente para medir.

## 15. Archivos

Modificados: `backend/app/domains/planning/weekly_distribution.py` y `backend/app/application/planning_preview.py`.

Creados: `backend/app/domains/planning/calendar_search_diagnostics.py`, `backend/tests/test_weekly_distribution_diagnostics.py`, `backend/scripts/audit_calendar_search_diagnostics.py` y este informe. Evidencias privadas adicionales en `informe/block6-2-*` y snapshot/runner local en `backups/block6-2-validation`; no contienen nuevas credenciales publicables ni se proponen para staging.

## 16. Repositorio

Sin staging, commit, push, cambio de rama, merge o force push. Se preservan los cuatro cambios frontend ajenos, documentos/auditores históricos no rastreados y evidencias privadas. El manifiesto inicial permite comprobar 660 archivos preexistentes sin cambios, excluyendo únicamente las dos fuentes modificadas deliberadamente. HEAD e índice se comprueban al cierre. No se altera configuración pública, API, schemas, migraciones o base de datos real. El working tree queda con este bloque y el trabajo previo pendiente.

## 17. Siguiente subbloque propuesto

**6.3 — Búsqueda, prioridades y score verificable**, conforme al diseño aprobado. Partir de estos contadores y del bloque 5 conservado para evaluar semillas completas, MRV/identidades, poda admisible y score versionado. Primero comparación observacional con oráculo pequeño, equivalencia de hard, claves, determinismo, presupuesto lógico y calidad/nodos. No seleccionar una política nueva sin evaluación y autorización propia. Fijos/fronteras coordinados permanecen en 6.4; validación y entrega a 7/8 en 6.5. No se implementa 6.3 en esta entrega.
