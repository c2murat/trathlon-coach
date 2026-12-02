# Bloque 6.3 — Constraints and Calendar Context

Nota de publicación: documento histórico de diseño/implementación, previo a la consolidación Git autorizada. Los estados de HEAD, índice y ausencia de commits descritos aquí corresponden a aquella entrega. Las evidencias locales mencionadas no se incorporan al repositorio; no contienen enlaces públicos a capturas privadas.

## 1. Alcance recuperado y diferencia entre encargos

La sección 13 de `block6-implementation-design.md` y la continuación de `block6-2-delivery.md` denominan el 6.3 **Búsqueda, prioridades y score verificable**: semillas completas, MRV/identidades, poda admisible y score versionado, primero en comparación observacional. El nuevo encargo lo denomina **Constraints and Calendar Context**, pide definir restricciones antes de mejorar decisiones y ordena respetar la arquitectura original si difieren.

Se implementa la preparación interna de ese trabajo: referencias verificables a la entrada, ocupación conocida/desconocida, aplicabilidad y fuentes de reglas existentes, y política de score identificada sin cambiar sus valores. No se cambia el buscador efectivo. **No se declara completada toda la evolución algorítmica del 6.3 original**: nuevas semillas, poda y comparación de otra estrategia quedan pendientes de un encargo específico. La coordinación de fijos/fronteras pertenece expresamente al **6.4**; no se adelanta. Se caracterizan sus límites actuales en los diagnósticos existentes.

## 2. Auditoría inicial

Rama `sprint-0.8a-authentication`, HEAD `7308e4a64fdeb4087330f27f75238ad9a8ebde35`. Referencia: 2.064 pruebas backend, incluidas las 30 del 6.2, y cinco replays protegidos. Se revisaron diseño, preparación, entrega 6.2, hoja de ruta original (sección M), distribuidor, diagnósticos, aplicación, contratos de disponibilidad/prescripción, frecuencia, compatibilidad y suites. Se congelaron hashes de **666 archivos preexistentes**, incluidas las fuentes/documentos 6.2, en `informe/block6-3-baseline/manifest.json`. Se preservan los cambios frontend ajenos y evidencias históricas.

## 3. Decisiones arquitectónicas

Un solo `distribute_week`. Su DFS, semilla, orden MRV, score numérico, desempate, límite 12.000, callbacks y fallback permanecen iguales. El nuevo contexto se construye únicamente al emitir un diagnóstico; sin observador no se construye. Es una descripción de **la entrada de ese intento**, no otro plan, candidato ganador o calendario persistente. La aplicación no necesita un segundo sidecar: conserva su propiedad efímera 6.2 y el último pase tras adaptación numérica.

No se consultan DB, actividades, planes aceptados o atletas adicionales. No se consume `other_sessions` para enriquecer el contexto. No se usa la estimación temporal de fuerza. Los minutos son los de `SessionPrescription.target_duration_minutes` recibidos, con su autoridad actual: resistencia desde su ruta existente y fuerza legacy.

## 4. Contratos reutilizados

`FrozenModel`, `WeeklySessionPlan`, `SessionPrescription`, `SessionPlanningConfig`, `AvailabilitySlot`, `PlanningPreferences`, `context_fingerprint`, `daily_capacity` y `explicit_doubles`. `pair_cost` sigue siendo la única regla deportiva de parejas, ejecutada por la búsqueda ya existente. Weekly/Session Intent, frecuencia, carga, presupuestos y builder no cambian. Sus datos deportivos — disciplina, rol, propósito, prioridad, intensidad, clave y objetivos — siguen en la prescripción original; no se copian a un SessionIntent alternativo.

## 5. Contratos nuevos

`CalendarConstraintContext`, versión privada `0.8G.2E.1-calendar-search-context-6.3`, vincula atleta/contexto y un hash de la semana de entrada; contiene índices de movibles/fijos, índices fuera del rango semanal, ocupación diaria, reglas y alcance vecino. **Los índices son referencias locales a esa entrada inmutable**, no IDs persistentes ni un matching inventado con intents. El hash permite identificar la entrada exacta sin copiar recetas o alterar el fingerprint público.

`InputDayOccupation`: referencias únicas, subconjunto fijo, subtotal conocido en minutos, número de duraciones desconocidas, completitud exclusivamente de esa lista, disponibilidad y capacidad efectiva o unknown, bloqueo por política actual y observaciones. Las particiones validadas exigen que cada referencia aparezca exactamente una vez entre días/fuera de semana y entre movibles/fijos. Unknown no se convierte en cero total; cero subtotal conocido no demuestra cero duración. Competición cuenta una sesión, conservando duración desconocida.

`CalendarRuleEvidence` separa `HARD`, `SOFT`, `CONTEXT`, `UNSUPPORTED`; estados `SUPPORTED_BY_SEARCH`, `NOT_APPLICABLE`, `NOT_EVALUABLE`, `UPSTREAM_ONLY`, `INPUT_ONLY`. **SUPPORTED describe soporte/aplicabilidad**, no afirma que todos los predicados se ejecutaran o se satisficieran: la evidencia de ejecución real sigue en los contadores 6.2. Cada entrada declara alcance y fuente; no hay un DSL ni un segundo evaluador de restricciones.

`score_term_names` centraliza los nombres en el orden exacto vigente, con identificador privado `weekly-distribution-existing-lexicographic-v1`. No altera prioridades o fórmulas, ni versiones de configuración públicas. Los valores siguen procediendo de la tupla efectivamente seleccionada por el distribuidor.

## 6. Restricciones obligatorias

| Elemento | Clasificación y alcance |
|---|---|
| Slot disponible, minutos y máximo diario | Hard de las movibles; se reutiliza `daily_capacity` |
| Fecha de evento/fijo | Exclusión de dominio existente; bloqueo del día completo |
| Fuerza preevento y separación del mismo largo vecino | Predicados hard actuales, sin extender cobertura |
| Parejas incompatibles/dos claves el mismo día | Hard únicamente cuando se aplica la política explícita existente |
| Capacidad semanal, frecuencia por disciplina y carga asignada | Hard de etapas anteriores, `UPSTREAM_ONLY`; no revalidados aquí |
| Duración desconocida | Capacidad temporal no evaluable; se conserva el comportamiento legacy sin certificarlo |

No se añaden vetos fisiológicos, márgenes o límites de claves semanales. Las observaciones `INPUT_KNOWN_MINUTES_EXCEED_SLOT` y `INPUT_SESSION_COUNT_EXCEEDS_TRAINING_CAPACITY` describen la entrada y la capacidad de entrenamiento; no prueban que el resultado final sea inviable ni resuelven la política especial de competición. Un slot ausente sigue siendo unknown en el contexto; slot cero conserva el valor cero explícito.

## 7. Preferencias flexibles

Descanso preferido, largos preferidos, adyacencias de fuerza/tipo/largos, separación de claves, pairing, spacing, adyacencias deportivas/similares, dobles y concentración mantienen su precedencia lexicográfica actual. En la ruta explícita descanso cuenta usos por sesión, no días únicos; no se cambia esa semántica. Ausencia de preferencia no crea disponibilidad falsa ni un veto.

`SessionPriority` es información de entrada: no se transforma en una ponderación nueva. Los indicadores clave/largo conservan sus desempates MRV. Las preferencias respecto a fijos/vecinos completos no se presentan como evaluadas: el score actual incluye solo movibles locales y el alcance ausente se conserva explícito.

## 8. Sesiones fijas

Se usa exactamente el criterio actual: flexible y no competición es movible; el resto fijo. Un largo preferido en viernes sigue siendo flexible si su flag lo permite. Una fecha previa no fija automáticamente una sesión. Una competición se considera fija incluso con flag flexible inconsistente. Identidad, fecha y contenido no se cambian.

La ocupación recibida cuenta cada índice una vez y suma su duración conocida una vez. No se suman además cargas o frecuencias importadas. El contexto no permite compartir capacidad con un fijo, validarlo globalmente o repararlo: eso ampliaría el 6.4. Una actividad realizada no entra en esta lista; no se importa ni se deduplica contra un plan sin un contrato de vínculo. No se afirma que dos filas idénticas sean la misma sesión persistente: esa identidad no existe en la prescripción.

## 9. Fronteras semanales

`neighbor_coverage` solo admite lo demostrable: `UNKNOWN` o `PARTIAL_GENERATED_SNAPSHOT`, consistente con 6.2. La segunda etiqueta incluye contexto del coordinador generado, con semanas futuras provisionales; no certifica el exterior del horizonte ni un calendario final vecino. La búsqueda conserva únicamente su regla actual de mismos largos.

**Conocido con sesiones y conocido sin sesiones no se implementan como cobertura completa**: requieren procedencia y un ámbito que el contrato actual no certifica. Se rechaza `KNOWN_EMPTY` en tests en vez de convertir una tupla vacía en descanso. Incorporar contratos de cobertura completa y coordinación real de vecinos corresponde al 6.4. No hay otro planificador multisemana ni lectura entre atletas.

## 10. Integración con 6.2

Única extensión: campo opcional privado `constraint_context` de `CalendarSearchDiagnostics`, con default None para contratos anteriores. Captura, callbacks bool, estados, optimalidad, causas, contadores, límites y semántica 6.2 permanecen. No se crea otro canal diagnóstico ni se añade nada a `placement.context`, artefactos, API o persistencia. Contextos de cada intento completo/subconjunto siguen separados.

Los descartes reales continúan en sus contadores de primer fallo. El catálogo de soporte no aporta causas globales, proof de inviabilidad, optimalidad ni una validación del calendario. Las observaciones de ocupación son del input del intento, no del testigo ganador.

## 11. Escenarios sintéticos

22 pruebas nuevas cubren: 0/1/varios fijos; fijo con minutos insuficientes o slot ausente sin reparación; ocupación conocida/desconocida; subtotal independiente de defaults; preferencia distinta de fijo; competición fija con duración unknown; límites diarios; parejas swim+strength y bike+run y pareja incompatible; dos sesiones sin brick; ausencia de doble contabilización por índice; reglas hard/soft/contexto; restricciones upstream; límites de vínculo con actividades; frontera unknown/parcial y rechazo de conocido-vacío no respaldado; referencias fuera de semana; particiones inválidas; aislamiento de contexto por atleta; determinismo/inmutabilidad; identidad de resultados y campos 6.2; no construcción si no hay observador.

No soportados deliberadamente: ocupación real completa, vínculos actividad-plan deduplicados, capacidad compartida con fijos, fronteras completas conocidas con/sin sesiones, horarios/traslados, bricks y nuevas estrategias de búsqueda. No se introducen para cumplir fixtures fuera del alcance original.

## 12. Resultados de pruebas

Pruebas dirigidas: **52 passed, 1 warning, 13,27 s** — 22 nuevas y las 30 completas del 6.2. La validación backend completa, compileall y diff-check se registran en `informe/block6-3-final-checks.json`; el log completo es `informe/block6-3-backend.log`.

Resultado final backend: **2.086 passed, 8 warnings, 368,42 s**: las 2.064 de referencia más 22 nuevas. Compileall y diff-check correctos. Se comprueban 664 archivos preexistentes preservados, excluyendo únicamente las dos fuentes de este encargo, con HEAD sin cambios e índice vacío. La configuración temporal de pruebas se retiró al finalizar.

La suite completa usa snapshot aislado de HEAD más las fuentes 6.2/6.3 finales, PostgreSQL local y bases de fixtures desechables. No utiliza una base de atleta ni acepta planes. El runner conserva el filtrado de credenciales y retira su configuración temporal. No se ejecuta frontend/build: no hay contrato o dependencia frontend afectado. No se desactiva ninguna prueba.

## 13. Artefactos y fingerprints

`audit_calendar_constraint_context.py` reutiliza el replay offline anterior en un directorio privado nuevo. Ejecuta los cinco escenarios (NULL, target6 actual/referencia, race-cap y doble), apagado/encendido. Compara bytes completos con 4B.5 y todos los campos diagnósticos previos con las capturas 6.2; solo se permite el campo nuevo. Protege también los informes temporales de fuerza reconstruidos. No sobrescribe evidencias anteriores.

El resumen queda en `informe/block6-3-validation.json`. Calendario, orden, workouts, duración, carga y fingerprints están incluidos en los artefactos completos; no se limita la comparación a sus hashes. No hay ninguna activación temporal de fuerza.

Los cinco replays pasan: **239 intentos**, todos con testigo en el modelo, conservan exactamente todos los campos diagnósticos 6.2; siguen siendo 95 exhaustivos y 144 con cortes por límite. El contexto añade cinco observaciones `INPUT_DURATION_TOTAL_UNKNOWN` sin convertirlas en causas globales. La comprobación AST confirma identidad de `valid`, `feasible`, `score`, `search` y ambos helpers estructural/warnings respecto al inicio del encargo.

## 14. Limitaciones

El contexto describe una lista de entrada, no inventaría el calendario real. Las prescripciones carecen de atleta/ID persistente propios: la vinculación al atleta deriva del contexto proporcionado por el coordinador; no se certifica procedencia persistente de cada fila. No se puede deduplicar un vínculo con una actividad ausente. Una duración conocida de fuerza sigue siendo legacy, sin inferir tiempo independiente. Un dato desconocido sigue sin poder certificar capacidad.

No hay nuevos predicados deportivos, semillas, poda, score numérico o selección. No se pretende haber cumplido el oráculo de una estrategia nueva que no se ha implementado. El coste adicional es construcción de contexto/validación/hash por intento observado, con memoria proporcional a sesiones y días, más un catálogo acotado; no se almacenan candidatos. No se afirma rendimiento idéntico y el benchmark 6.2 no se reutiliza como medición de este cambio.

## 15. Archivos de este encargo

Modificados respecto al estado inicial 6.2: `backend/app/domains/planning/weekly_distribution.py` y `backend/app/domains/planning/calendar_search_diagnostics.py`.

Creados: `backend/app/domains/planning/calendar_search_context.py`, `backend/tests/test_calendar_search_context.py`, `backend/scripts/audit_calendar_constraint_context.py` y este informe. Evidencia privada bajo `informe/block6-3-*` y snapshot/runner `backups/block6-3-validation`. Las modificaciones previas de `application/planning_preview.py`, el resto del 6.2 y frontend ajeno se conservan; no se atribuyen al 6.3.

## 16. Repositorio

Sin staging, commit, push, cambio de rama, migraciones o modificaciones de datos reales. HEAD/índice, manifiesto y conservación de archivos se verifican en el cierre local. Los cuatro archivos frontend ajenos permanecen intactos respecto al inicio. No se revierten ni eliminan informes históricos, fuentes anteriores o capturas privadas. El working tree conserva las entregas pendientes 6.2 y 6.3, además del trabajo anterior.

## 17. Siguiente paso conforme a la hoja de ruta

Antes de adelantar 6.4, completar mediante un encargo acotado la parte pendiente del **6.3 original**: estrategia determinista de semillas/poda y score verificable, comparación exclusivamente observacional dentro del mismo distribuidor, oráculo pequeño y medición comparable de nodos/calidad/coste. No activar esa estrategia como consecuencia de este contexto.

Después, **6.4 — Coordinación con fijos y fronteras**: procedencia/cobertura conocidas, integración de ocupación fija con reglas existentes y vecinos, con reparación acotada solo si se autoriza. 6.5 conserva validación del calendario y entrega a 7/8; no se adelantan reconciliación global ni activación productiva. Nada de ello se implementa en esta entrega.
