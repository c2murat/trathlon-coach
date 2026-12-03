# Bloque 6.5 — Candidate Validation and Horizon Coverage

Nota de publicación: informe histórico de implementación anterior a la consolidación Git. Sus referencias locales no implican publicar capturas o credenciales. El estado consolidado y las nuevas validaciones se documentan en `block6-final-summary.md`.

## 1. Alcance original recuperado

Se completa la etapa 6.5 de `block6-implementation-design.md`: certificar el alcance, integridad, cobertura y evidencia de búsqueda de candidatos de calendario, reutilizando auditores y contratos; preparar su entrega a 7/8. No se implementan evaluación intención/final, reconciliación global de carga ni activación del producto. La hoja de ruta original conserva esas responsabilidades en 7 y 8.

## 2. Auditoría inicial

Referencia: `sprint-0.8a-authentication`, HEAD `b09fcce703490291f93edd50878a00e9c14088eb`; 6.4 pendiente de consolidación, 2.159 pruebas backend y 125 específicas. Se revisaron diseño original/preparación/cierre 6.4, entrega 6.3B y consolidación, coordinador, contexto, diagnósticos, distribuidor, preview, builder y suites/auditores. Se congelan hashes de archivos previos y dos fuentes en `informe/block6-5-baseline/`.

Hallazgo principal: las ocho mejoras eran propuestas **no aceptadas** por el 6.4. Todas pertenecen a extremos con frontera posterior parcial o desconocida. El calendario efectivo no las contiene. Los 224 resultados semanales válidos comunicados por 6.4 no equivalen a 224 movimientos ni a horizontes certificados.

## 3. Las ocho propuestas, individualmente

Se usan nombres de escenario y ordinales del horizonte, sin publicar identidad del atleta, fechas absolutas o capturas. Calendarios completos, referencias, disciplinas, roles, duraciones/carga, vectores de score, fronteras y validación individual permanecen en la auditoría privada `informe/block6-5-eight-proposals.json`.

| Escenario / semana | Sesiones movidas | Primer término decisivo 6.4 | Frontera posterior | Fijos |
|---|---:|---|---|---|
| current-null / 46 | 4 | same_type_spacing 36 → 14 | PARTIAL | Sin fijo local |
| current-null / 47 | 4 | same_type_spacing 8 → 2 | UNKNOWN | Competición preservada |
| current-target6 / 46 | 5 | same_type_spacing 54 → 17 | PARTIAL | Sin fijo local |
| current-target6 / 47 | 4 | same_type_spacing 26 → 7 | UNKNOWN | Competición preservada |
| reference-target6 / 48 | 5 | same_type_spacing 23 → 18 | PARTIAL | Sin fijo local |
| reference-race-cap / 48 | 5 | same_type_spacing 23 → 18 | PARTIAL | Sin fijo local |
| double-target6 / 46 | 5 | same_type_spacing 63 → 20 | PARTIAL | Sin fijo local |
| double-target6 / 47 | 6 | same_type_spacing 37 → 18 | UNKNOWN | Competición preservada |

Movimientos por rol (las sesiones no enumeradas permanecen):

- current-null/46: fuerza mar→jue; bici endurance mié→mar; técnica swim sáb→mié; run easy dom→vie.
- current-null/47: fuerza lun→mar; bici endurance mar→mié; técnica swim mié→jue; run easy jue→vie.
- current-target6/46: run recovery mar→mié; fuerza mié→vie; bici endurance jue→sáb; bici recovery sáb→mar; run easy dom→jue.
- current-target6/47: bici recovery y run easy mar→jue; bici endurance y run recovery jue→mar.
- reference-target6/48: técnica swim mar→mié; run easy mié→mar; fuerza vie→mié; run recovery sáb→vie; bici endurance dom→sáb.
- reference-race-cap/48: mismos cinco movimientos que el escenario anterior, sobre su contexto de capacidad distinto.
- double-target6/46: run recovery mar→sáb; bici endurance mié→dom; run easy sáb→mar; fuerza y técnica swim dom→mié.
- double-target6/47: fuerza y técnica swim mar→mié; bici recovery y run easy mié→vie; bici endurance y run recovery vie→mar.

En los ocho casos los niveles lexicográficos anteriores al término decisivo no mejoran ni empeoran. No se resuelve un conflicto hard: las distribuciones de referencia y propuestas no lo tenían en el modelo comprobado. La mejora procede del coste cuadrático existente de espaciamiento de roles iguales, incluyendo anclas vecinas conocidas; no de nueva fisiología, menor carga o cambio de receta.

Hay concesiones blandas explícitas: current-target6/46 incrementa sport_adjacencies, similar_adjacencies y double_pairs de 0 a 1 y concentración 653→658. reference-target6/48 incrementa similitud/doble de 0 a 1 y concentración 653→657; race-cap/48, 623→643. double-target6/46 incrementa similitud de 0 a 1, pero reduce concentración 681→634. Las mejoras del término anterior prevalecen según la tupla vigente; no se presentan todos los costes como mejores.

La comparación original 6.4 usa el snapshot del intento. El 6.5 reevalúa bajo un único marco contrafactual del horizonte de propuestas completo, con ambos candidatos puntuados contra los mismos vecinos. No se comparan numéricamente vectores de marcos diferentes como si fueran idénticos. Ningún snapshot contrafactual se interpreta como entrenamiento real o calendario aceptado.

La reevaluación encuentra **cinco mejores y tres peores**, todos con comparación limitada a filas conocidas:

| Caso | same_type_spacing referencia → candidato, marco 6.5 | Relación | Motivos de fallback adicionales a la cobertura |
|---|---|---|---|
| current-null/46 | 24 → 8 | BETTER | Ninguno |
| current-null/47 | 4 → 1 | BETTER | Ninguno |
| current-target6/46 | 30 → 26 | BETTER | Límite de búsqueda |
| current-target6/47 | 4 → 11 | WORSE | Score peor |
| reference-target6/48 | 23 → 18 | BETTER | Límite de búsqueda |
| reference-race-cap/48 | 23 → 18 | BETTER | Límite de búsqueda |
| double-target6/46 | 34 → 50 | WORSE | Límite y score peor |
| double-target6/47 | 2 → 25 | WORSE | Score peor |

Las tres inversiones son efecto de combinar cambios de semanas adyacentes y volver a comparar ambas alternativas en ese mismo marco; no un cambio de pesos ni de fórmula. En current-null/46 también cambia el trade-off de concentración: 276→293, aunque el término anterior mejora. Ningún caso presenta pérdida/duplicación, fijo movido, cambios de duración/carga/contenido o conflicto hard comprobado. No se afirma que la cobertura ausente carezca de otros conflictos. Los ocho quedan **no aptos para revisión como calendario certificado** y todos mantienen fallback por cobertura relevante insuficiente.

## 4. Contratos reutilizados

`FrozenModel`, `BoundarySnapshot`, `CalendarConstraintContext`, referencias de sesión, validación de identidad y conflictos del 6.4, `SearchScoreTerm`, reglas de parejas/capacidad y score vigente. Se reutiliza `_SearchScope` para las mismas contribuciones a anclas. Los diagnósticos 6.2/6.3A/6.3B y los reportes 6.4 mantienen su formato y semántica protegidos.

## 5. Cambios implementados

Se extrae el cuerpo del score existente a `_score_dates`, sin cambiar operaciones, prioridades o desempate. El buscador sigue delegando en ese mismo cuerpo; la validación lo invoca directamente **sin otra búsqueda**, nuevas semillas o reparación.

Nuevo módulo `calendar_candidate_validation.py`: informes privados `BoundaryRuleCoverage`, `CalendarCandidateValidation` y `CalendarHorizonValidation`, versión `0.8G.2E.1-calendar-candidate-validation-6.5`. El coordinador conserva además las propuestas locales no aceptadas para poder analizarlas, pero no cambia el conjunto retenido ni su fallback. Tras emitir su informe anterior, un hook de solo lectura observa ambas listas.

Captura opt-in `capture_calendar_candidate_validation()`, anidable y restaurada ante excepción. Si ya existe un consumidor 6.4 se conserva su flujo; si no, se abre una captura interna para obtener las propuestas. La aplicación no abre ninguna captura nueva y la planificación efectiva permanece intacta. No hay endpoints, persistencia, flags de activación o schemas públicos nuevos.

## 6. Criterios de integridad

Se exige la misma semana y multiconjunto completo de prescripciones, con la misma frecuencia por disciplina, roles, objetivos, duraciones y cargas. Fijos completos y posiciones se conservan; una sesión perdida, añadida, duplicada en sustitución de otra o alterada impide la elegibilidad. Se preserva además el ancla de contenido de workout usada por el builder, no solo el rol o minutos.

La identidad es contractual/snapshot, no un UUID persistente inventado para filas indistinguibles. Los objetivos relacionados y las fronteras se validan contra atleta/contexto declarados; no se importan otros deportistas o actividades. Los workouts de los ocho casos se reconstruyen con el builder/configuración existentes y se comparan definición, targets/procedencia, decisiones, warnings y demás contenido; se excluye únicamente el fingerprint derivado de prescripción/fecha/placement. No se congela una huella ficticia de candidato ni se publica un artefacto experimental.

Una mejora de score nunca compensa conflictos hard. Estos se registran aparte mediante el checker de colocación del 6.4. Duración desconocida no se convierte en cero y queda no evaluable; un subtotal que ya excede capacidad sigue siendo un conflicto comprobado.

## 7. Cobertura del horizonte

Cada frontera conserva su cobertura original: conocida con sesiones, conocida vacía, parcial o desconocida. Se calcula además qué fechas exteriores son relevantes para **las condiciones realmente evaluadas** en referencia y candidato:

- Mismo largo con anclas: radio del mínimo de separación vigente menos uno.
- Costes movible–ancla: adyacencias, gap de claves cuando corresponda y ventana de concentración/spacing del score actual.
- Disponibilidad, plazas, frecuencia de entrada y fijos locales no requieren por sí mismos sesiones exteriores.

Una frontera desconocida puede ser `NOT_REQUIRED` si ninguna condición aplicable depende de ella (por ejemplo fijo no largo sin variables movibles, o lista vacía). Su cobertura permanece UNKNOWN; no se declara vacío el exterior. Si hay fechas requeridas, PARTIAL/UNKNOWN es insuficiente. Una ventana necesaria que excede los siete días del snapshot también impide certificar; no se presume cobertura más allá del contrato.

Los snapshots interiores del horizonte propuesto son conocidos solo dentro de ese marco derivado. No se rellena el exterior del plan con descanso. La completitud de intención y conciliación de carga se etiquetan `NOT_RECONCILED_STAGE_7`, fuera de esta certificación de calendario.

## 8. Procedencia del contexto

Se usan contexto/prescripciones ya generados, slots declarados, fijos explícitos, competiciones y snapshots 6.4. Se distinguen sus fechas explícitas de referencias/cobertura derivadas del ámbito de planificación. La selección de ocho casos procede de los registros originales y se contrasta con su replay idéntico.

Planificación previa, UUID persistentes, reprogramaciones y vínculos actividad-plan existen en otros modelos, pero no se incorporan como nuevas fuentes de esta entrega. No se hacen consultas DB para fabricar fronteras ni se importan capturas de otros atletas. Un periodo sin declaración no se considera conocido-vacío.

## 9. Comparación de propuestas

`comparison` distingue BETTER/EQUAL/WORSE/NOT_COMPARABLE. Se conservan vectores nombrados y desempates por fecha. Es comparación del mismo contenido y marco, no mejora fisiológica demostrada. Integridad inválida o ancla alterada impide puntuar de manera comparable.

`comparison_scope` separa `KNOWN_ROWS_ONLY` de `COMPLETE_FOR_CHECKED_RULES`. Así un valor BETTER puede coexistir con cobertura insuficiente o conflictos hard, que bloquean su uso. No se crean pesos ni se transforma unknown en una penalización deportiva. La puntuación y el juicio de validez permanecen separados.

## 10. Elegibilidad experimental

`ready_for_reconciliation_review` solo expresa preparación del candidato de calendario para revisión posterior: integridad válida, ningún conflicto evaluado, cobertura relevante suficiente, comparación comparable y no peor, y ausencia de un corte o falta de testigo en la evidencia de búsqueda proporcionada. La evaluación estática de un candidato suministrado no afirma haber ejecutado una búsqueda.

`activation_authorized=False` siempre. Tampoco se afirma óptimo global o cumplimiento de intención/carga. El informe de horizonte requiere que todas sus semanas sean aptas dentro de este alcance, y mantiene aparte el resultado/fallback protegido del 6.4. No envía ni acepta un plan y no realiza la reconciliación del 7.

## 11. Fallback

La ruta efectiva no cambia y el fallback del 6.4 se conserva literalmente. La validación señala por separado fallback requerido por integridad, hard, duración/cobertura relevante desconocida, score no comparable/peor, límite o búsqueda sin testigo. Una propuesta válida con mejor score no se selecciona automáticamente. Los cortes no se presentan como inviabilidad ni se usa un score para ocultar una sesión perdida.

## 12. Oráculos

Se mantienen los oráculos anteriores de semillas/poda/fijos/fronteras y se enumeran candidatos sintéticos admisibles para comprobar su integridad, capacidad y cobertura sin repararlos. Se prueba que la validación no llama al distribuidor. Se cubren pérdida/duplicación, fijo movido, duración/carga/ancla alteradas, mejor score con conflicto hard, estados BETTER/EQUAL/WORSE, fronteras unknown/partial/conocido-vacío, exterior irrelevante, ventanas fuera del snapshot, límites, aislamiento y determinismo.

No se amplía el oráculo a un nuevo motor productivo ni se extrapola exhaustividad al horizonte completo.

## 13. Rendimiento

El validador no explora estados ni genera alternativas: dos evaluaciones directas de la función de score por candidato íntegro, comprobaciones lineales/multiconjunto y cobertura de ventanas. No incrementa los límites del buscador. Los nodos, hojas, podas, reparaciones y cortes siguen siendo los del 6.4 y se preservan en sus reportes originales.

En los cinco replays se validan 239 semanas: 231 EQUAL, 5 BETTER y 3 WORSE en el marco propuesto. Hay 88 aptas para revisión dentro del alcance del calendario, 15 con cobertura relevante insuficiente y 144 con límite de búsqueda; los motivos se solapan y no se suman como candidatos distintos. Cero fallos de integridad, cero conflictos hard comprobados y **cero de cinco horizontes aptos**. No se modifica la aceptación/fallback 6.4 al obtener estos estados nuevos.

La auditoría mide externamente el tiempo de validación y el worker completo; este último incluye generaciones, búsquedas previas y reconstrucción del contenido de ocho casos. Se ejecuta una pasada, potencialmente concurrente con tests; no hay confianza estadística, benchmark aislado o mejora obligatoria frente al 10,4 % histórico. Los tiempos no entran en decisiones, hashes o diagnósticos deterministas.

Pared observada acumulada: **6,969706 s de validación** y **204,113799 s del worker completo**. Son magnitudes de trabajo distintas y no permiten afirmar un porcentaje de aceleración del distribuidor. La comparación no añade nodos o cortes a los contadores de búsqueda protegidos. La reconstrucción del contenido de cada sesión de las ocho propuestas conserva todos los campos del draft salvo fingerprint; no se cuentan esas reconstrucciones como validación del solver ni como nuevas sesiones.

## 14. Pruebas

Se añaden 28 pruebas. La selección dirigida conserva las 125 anteriores y pasa **153 pruebas**, 1 warning, 43,60 s. Suite completa y verificaciones finales en `informe/block6-5-backend.log`, `informe/block6-5-directed.log` y `informe/block6-5-final-checks.json`.

Resultado completo: **2.187 passed, 8 warnings, 385,48 s (6:25)**, las 2.159 de referencia más 28 nuevas. Compileall y `git diff --check` correctos, con revisión de whitespace de archivos no rastreados. Las fuentes finales coinciden byte a byte con la copia probada y su configuración privada temporal se retiró. Los warnings corresponden a dependencias/serialización y fixtures existentes; no hay fallos ni casos desactivados.

La regresión se ejecuta en copia aislada de HEAD con las fuentes pendientes 6.4 y 6.5; PostgreSQL local verificado, bases desechables de fixtures y configuración privada temporal retirada al terminar. No se omiten pruebas ni se modifican datos reales. Frontend/build no se repiten porque no hay contrato público o dependencia afectada.

## 15. Identidad protegida

Cinco replays comparan bytes completos de artefactos, workouts/calendarios/fingerprints protegidos, política temporal/elegibilidad de fuerza y diagnósticos 6.3A/6.3B/6.4. Los registros nuevos se escriben exclusivamente bajo prefijo privado 6.5. Se mantienen 468 evaluaciones temporales partial, cero elegibles y cero autorizaciones de activación; no se sustituye la duración legacy.

Resultado: los cinco escenarios pasan todas las comparaciones de bytes, incluidos los reportes completos 6.4 y evolución 6.3B. Se auditan individualmente las ocho propuestas y se comprueba contenido de todos sus workouts con el builder existente. No se ha rellenado una frontera real ni alterado un reporte protegido para conseguir un resultado más favorable.

La extracción del score se verifica por AST contra su cuerpo anterior. Los reportes del 6.4 no reciben campos nuevos; la vinculación nueva se hace mediante un fingerprint de su traza. La aplicación, presupuestos, API, schemas, DB, migraciones y guard de aceptación se conservan.

## 16. Limitaciones

Se valida la lista colocada suministrada, no la satisfacción de toda la intención original, la fisiología o la reconciliación del producto. Los UUID/vínculos persistentes ausentes no se inventan; duplicados contractualmente indistinguibles mantienen ocurrencias, sin prueba de identidad física adicional. Los snapshots declarados requieren un productor confiable de su ámbito.

Cobertura parcial no identifica por sí sola qué fechas vacías están completas, por lo que no se completa por inferencia. Las condiciones externas solo pueden certificarse en ventanas soportadas. La aptitud para revisar en 7 no es aprobación, activación ni óptimo del horizonte. No se consulta nueva información exterior para forzar certificación.

## 17. Archivos

Modificados por 6.5: `weekly_distribution.py` (score reutilizable) y `calendar_coordination.py` (hook de observación y conservación de propuestas, sin alterar su selección). Creados: `calendar_candidate_validation.py`, `backend/tests/test_calendar_candidate_validation.py`, `backend/scripts/audit_calendar_candidate_validation.py` y este informe. Los módulos de dominio están en `backend/app/domains/planning/`.

Se conservan las modificaciones 6.4 de `session_planning.py`, sus nuevos módulos/tests/auditores y documentación. Evidencia local bajo `informe/block6-5-*`, incluida auditoría individual de ocho propuestas, y copia aislada `backups/block6-5-validation`; no se propone publicar capturas o credenciales.

## 18. Repositorio

Misma rama y HEAD inicial, índice vacío y sin staging/commit/push. Se preservan los cambios 6.4, los cuatro archivos frontend ajenos, los 36 históricos y evidencia privada. El manifiesto de inicio permite verificar los archivos anteriores excluyendo únicamente las dos fuentes modificadas por este bloque. No se aceptan planes ni se modifican preferencias/datos reales.

Se congelaron 679 archivos anteriores y se verifican **677 sin cambios**, excluyendo únicamente distribuidor y coordinador. La extracción del cuerpo del score conserva su AST exacto; factibilidad, búsqueda/poda, adaptador y validaciones/coordinación 6.4 conservan sus AST. Los hooks nuevos no alteran las decisiones o los reportes anteriores. 6.4 y 6.5 siguen pendientes de consolidación Git.

## 19. Dictamen de cierre

El 6.5 queda técnicamente cerrado dentro del alcance autorizado: integridad/hard/cobertura/score verificables, auditoría individual de ocho propuestas y contenido de sus workouts, oráculos, 2.187 pruebas y cinco replays íntegros. En el marco común cinco propuestas siguen siendo mejores y tres pasan a peores; ninguna de las ocho es apta por cobertura relevante insuficiente, con límites/score peor como motivos adicionales donde corresponde. De 239 semanas hay 88 aptas para revisión acotada del calendario y cero horizontes completos aptos. No se fuerza certificación, no se activa ningún candidato y el fallback protegido permanece literal.

## 20. Estado global del bloque 6

6.1 diseño, 6.2 diagnósticos, 6.3A contexto, 6.3B semillas/poda, 6.4 coordinación/reparación y 6.5 validación/handoff completan la arquitectura experimental prevista. Se dispone de un único distribuidor y ruta efectiva protegida. Los límites de representación/cobertura, la fuerza temporal shadow y la ausencia de evaluación de intención/carga quedan explícitos; el bloque 6 no los disfraza como coherencia global.

## 21. Siguiente fase original

**Bloque 7 — Evaluación única**: intención frente al resultado final, warnings derivados y trade-offs, conciliación de carga con incertidumbre. Después corresponde el **8 — Comparación de horizonte y activación por versión/flag tras revisión**. No se implementa ni activa ninguno en esta entrega.
