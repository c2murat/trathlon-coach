# Bloque 6 — Global Weekly Calendar: auditoría y diseño previo

Nota de publicaci?n: documento hist?rico de dise?o/implementaci?n, previo a la consolidaci?n Git autorizada. Los estados de HEAD, ?ndice y ausencia de commits descritos aqu? corresponden a aquella entrega. Las evidencias locales mencionadas no se incorporan al repositorio; no contienen enlaces p?blicos a capturas privadas.

Auditoría del 25/11/2026 sobre `sprint-0.8a-authentication`, HEAD `7308e4a64fdeb4087330f27f75238ad9a8ebde35`. Esta entrega crea únicamente este documento: no implementa funcionalidades, modifica reglas, acepta planes ni activa duración de fuerza. Los cuatro cambios de interfaz ajenos, auditores/informes históricos y evidencias privadas se preservan.

Los resultados de partida son los verificados al consolidar: 2034 pruebas backend, 390 frontend del contenido comprometido, build/compileall/diff-check correctos, cinco replays y 468 evaluaciones de fuerza partial, cero elegibles y cero activaciones. Son evidencia previa, **no una nueva ejecución de pruebas ni un benchmark realizado por esta auditoría**. Las 397 pruebas del working tree incluían cambios de interfaz ajenos y no deben confundirse con las 390 de HEAD.

## 1. Alcance original y límites del bloque 6

La fuente es [el diseño original, secciones I/J/L/M](coherent-weekly-planning-engine-design.md). Su bloque 6 pide «Precedencia nueva, semillas, poda, score desglosado y estados de búsqueda», con salida: **«Mismas sesiones antes/después; dobles solo si ayudan; rendimiento y fronteras medidos»**.

Se amplía el distribuidor existente para coordinar fechas de las mismas sesiones de natación, ciclismo, carrera y fuerza, respetando competición y disponibilidad. «Global semanal» significa una decisión conjunta dentro de la semana, con contexto de semanas vecinas; no implica búsqueda exhaustiva de todo el año ni otro generador de recetas.

El bloque 7 original sigue siendo la evaluación unificada intención/final y warnings; el 8, comparación/activación del conjunto tras revisión. El 6 necesita diagnósticos de su propia búsqueda y una comprobación de colocación, pero no absorbe esos dos bloques.

Se revisaron [la preparación previa](block6-planning-preparation.md), [la consolidación](integral-consolidation-status.md), [Weekly Intent](weekly-intent-consolidated.md), [Volume Intent](endurance-volume-intent-consolidated.md) y [el cierre 4B](block4b-final-summary.md). La preparación previa conserva frases históricas de «consolidación pendiente»; este documento las contextualiza: los prerrequisitos ya están en HEAD. No se reescribe ese trabajo anterior.

## 2. Estado concreto del bloque 5

Su alcance original es «Builder desde intent/asignación; semántica de fuerza y duración contrastada». Su salida exige mismos catálogos/campos/targets y una regla explícita para cualquier cambio de duración.

El núcleo está implementado mediante [IntentWorkoutBuild](../backend/app/domains/planning/intent_workouts.py): `prepare` construye desde prescripciones asociadas a cada intent, rechaza duplicados y conserva drafts por `intent_id`; `finish` reutiliza esos drafts tras la colocación y revincula identidad con las reglas existentes. [WorkoutBuilder](../backend/app/domains/planning/workout_builder.py) conserva el ancla de contenido al reconocer `original_date`/`distributed_date`. Mover una fecha no debe cambiar variante, progresión ni targets.

4A aplica la duración de resistencia desde Volume Intent antes de construir/colocar. 4B contrastó la semántica de fuerza y cerró su infraestructura temporal en shadow, conservando legacy. Eso satisface la construcción legacy contrastada; **no significa que exista duración independiente de fuerza activable**, una nueva fisiología de progresión ni presupuesto top-down de minutos. Esas limitaciones no se resuelven moviendo sesiones.

Las pruebas `test_content_and_legacy_draft_identity_unchanged_for_each_intent`, `test_prebuilt_content_precedes_final_distribution_and_greedy_loss_is_recovered`, los tests de conservación de workouts y los replays son la base reutilizable. Antes de cambiar búsqueda habrá que conservar esos invariantes en cada candidato y en el horizonte.

## 3. Auditoría de componentes existentes

Todas las rutas siguientes son del código revisado, no módulos propuestos. Los nombres de tests identifican suites existentes; su presencia no implica cobertura exhaustiva de todos los casos de esta propuesta.

| Componente / estado | Archivos y contratos | Responsabilidad y reutilización | Límite relevante | Pruebas existentes |
|---|---|---|---|---|
| Weekly Intent — implementado | `domains/planning/weekly_intent.py`: WeeklyPlanningIntent, StructuralWeekResult, StructuralPlanningReport | Fuente de composición/frecuencia explícita; capacidad separada; razones y unplaced con identidad | El matching final no es un `intent_id` persistente en cada fila: se reconstruye por atributos | `test_weekly_intent_shadow.py`, `test_structural_weekly_intent.py` |
| Session Intent — implementado | Mismo módulo: SessionIntent, DurationTrace, IntentReason, IntentConstraint | Identidad/ordinal, deporte, rol, importancia, clave, duración, carga y objetivos relacionados | No contiene horario de inicio, orden de brick ni estado fisiológico proyectado | Invariantes de composición, frecuencia, atleta y determinismo |
| Construcción — implementada | `intent_workouts.py`, `workout_builder.py`, `models.py`, `workout_labels.py` | Recetas anteriores a distribución, campos/catálogos existentes, ancla y binding | No regenerar receta usando la nueva fecha; simetrías requieren equivalencia real | Tests estructurales, `test_weekly_distribution.py`, fuerza |
| Distribución — parcial respecto a 6 | `weekly_distribution.py`: distribute_week, distribute_structural_week | Un solo buscador de fechas; intenta lista completa antes de conservar subconjunto | Estado booleano, una semilla original, sin branch-and-bound ni evaluación global de todas las fronteras | `test_weekly_distribution.py`, `test_structural_weekly_intent.py` |
| Frecuencia — implementada | `contracts.py`: PlanningPreferences; `session_planning.py`: _explicit_frequency; aplicación/BD de preferencias; migración 0028 | Target TOTAL incluye fuerza; prorrateo y competición/capacidad explícitos | Capacidad agregada no demuestra que las parejas y fechas sean factibles | `test_frequency_intent.py`, `test_frequency_intent_migration.py` |
| Disponibilidad — parcial | AvailabilitySlot, WeeklyTrainingBudget; `_slots`, `_place`, `valid`, validador | Minutos y número de sesiones diarios; horizonte y capacidad semanal | `earliest_time/latest_time` existen en el contrato, no en la búsqueda de horarios; no hay buffer de traslados entre sesiones | Preferencias, presupuesto, distribución y dobles |
| Límite diario — implementado con alcance | `session_compatibility.py`: daily_capacity; preferencias globales y slot | Reutilizar el mínimo de límites y la política de dobles | Sin `allow_double_sessions`, la ruta explícita automática se limita a 2 aunque las preferencias admitan más | Tests global/slot=1 y minutos insuficientes |
| Claves y calidad — parcial para calendario | `_metadata`, `_needs`, SessionPriority, key_session, configuración | Roles/claves ya elegidos antes del calendario; prioridades para greedy y orden de búsqueda | `max_key_sessions_per_week` no es un hard cap final de todas las claves; la separación entre días es blanda | Session planning, exposición de calidad y tests de dos claves |
| Compatibilidad/dobles — implementada | `session_compatibility.py`: explicit_doubles, pair_cost; CompatibleDouble en intent | Parejas por disciplina, objetivos/segmentos relacionados y coste blando | Predicado simétrico, sin orden intradía; elegibilidad de pareja no obliga a agrupar | `test_compatible_double_sessions.py` |
| Brick — no implementado | SessionType y StructuredWorkoutDefinition no aportan un rol/modelo de brick multideporte | Mantener dos sesiones individuales compatibles | Un repeat de fuerza o una transición de progresión numérica no son un brick | Hay tests de parejas, no de creación de bricks |
| Carga asignada — implementada | `_needs`, SessionPrescription.target_load/floor/ceiling | Reparto previo según reglas existentes; se conserva al cambiar fechas | No es carga medida ni duración; no hay límite fisiológico diario derivable por defecto | Prescribed load, session planning y conservación de contenido |
| Presupuesto semanal — implementado | `weekly_budget.py`: WeeklyTrainingBudget, DisciplineBudget, WeeklyBudgetPlan | Carga/capacidad/fase/competición antes de generación | Shares de carga no son shares de minutos; baseline puede ser desconocido | `test_weekly_budget.py` |
| Reconciliación — implementada, sin certificación general | `prescribed_load.py`, `preview.py`, `application/planning_preview.py` | Reestima workouts, conserva calidad/cobertura; reconstruye diagnóstico antes de aceptar | No aporta confianza bloqueante calibrada; mover fechas no corrige un exceso semanal de carga | Tests prescribed load, baseline policy y guard |
| Volume Intent — implementado en alcance 4A | `volume_intent.py`: activate_endurance_volume, VolumeShadowBuild | Autoridad explícita bottom-up para resistencia; ruta NULL protegida | No nueva política top-down ni ajuste de duración por el distribuidor | `test_volume_intent_shadow.py`, `test_endurance_volume_authority.py` |
| Fuerza — implementada solo en shadow temporal | `strength_intent.py`, `strength_timing*.py` | Estructura observada, inputs, estimador, política y elegibilidad interna | Duración efectiva legacy; complete/elegible tampoco autoriza activación | 167 casos de fuerza, 147 temporales |
| Calendario/explotación — implementado fuera del buscador | `application/calendar_execution.py`, rutas de calendario, modelos de sesiones/planes y frontend calendario | Proyección de sesiones y evidencia ejecutada, no fuente de un segundo calendario deportivo | La evidencia pasada no es una simulación de recuperación futura | `test_calendar_execution.py`, suites frontend de calendario |
| Competiciones — implementadas | `season_structure.py`, `_competition_sessions`, validador | Fecha fija, exclusividad, fases y reserva de capacidad | Las reglas para slot ausente/cero deben contrastarse: el validador cuenta competición en límite diario | Season/session planning y carrera con límite semanal |
| Reprogramación — implementada y separada | `application/planned_session_rescheduling.py`, ruta `planned_session_activity_links.py`, PlannedSessionScheduleChange | Acción manual autorizada, misma semana, plan draft/active, conserva workout y escribe historial | No llama al buscador ni valida todas sus reglas de capacidad/recuperación; 6 no debe cambiar esa API por sorpresa | `test_planned_session_rescheduling.py` |

Las rutas de dominio están bajo `backend/app/`; las suites citadas, bajo `backend/tests/`. El frontend conserva sus cuatro cambios ajenos sin usarlos como prerrequisito de este diseño.

## 4. Matriz de funcionalidades y hallazgos

| Funcionalidad | Clasificación | Evidencia y acción propuesta |
|---|---|---|
| Intención antes de calendario y recetas conservadas | Implementada | Reutilizar interfaces actuales; no otro generador/planificador |
| Dobles swim+strength y bike+run | Implementada | Conservar `pair_cost`, límites y pruebas; sin premio obligatorio |
| Búsqueda finita y determinista | Implementada | Límite de 12000 nodos por invocación, orden actual y desempate por fechas |
| Semillas completas diversas | Parcial | Existe testigo original si `feasible(original)`; falta cartera acotada de semillas |
| Poda de capacidad/compatibilidad | Implementada | Contadores de sesiones/minutos y parejas incrementales |
| Poda por límite inferior del score | Pendiente | No existe branch-and-bound actual; requiere prueba de admisibilidad |
| Score con términos de dominio | Implementada parcialmente | Tupla interna completa, sin desglose externo suficiente ni impacto de fijos en los términos |
| Estados de búsqueda y pruebas de inviabilidad | Pendiente | `status_observer` solo transmite bool; no distingue límite/exhaustividad/optimalidad |
| Diagnóstico cuando no cambia calendario | Parcial | `best == original` retorna antes de insertar métricas en placement; fuerza/fecha no deben alterarse para obtener diagnóstico |
| Restricciones globales consistentes | Parcial | Comprobaciones repartidas; el validador final no reevalúa toda la semántica declarada en IntentConstraint |
| Fronteras entre semanas | Parcial | `other_sessions` se usa para mismos largos; claves y preferencias se puntúan localmente |
| Concurrencia horaria, traslados y fisiología individual | Fuera de alcance actual | Datos insuficientes; no inventar márgenes, tiempos ni ventanas universales |
| Crear bricks o nuevas recetas | Fuera de 6 | Requiere semántica deportiva/contenido que no existe |
| Activar tiempo de fuerza | Fuera de 6 | Prohibido como efecto secundario; 4B permanece shadow |
| Cambiar carga, frecuencia, duración o políticas de volumen | Fuera de 6 | Se conservan como inputs del problema de fechas |
| Evaluador único del producto / activación de arquitectura completa | Bloques 7 / 8 | Preparar puntos de integración, no duplicarlos dentro de 6 |

Hallazgos concretos de lectura de código, que requieren fixtures de caracterización antes de corregirlos:

- `fixed_dates` bloquea por completo los días con sesiones fijas; el score itera solo `movable`. Es una política conservadora, no soporte general de compartir capacidad con un fijo ni de puntuar su interferencia.
- Si no hay movibles, el callback recibe True sin ejecutar la búsqueda. No debe reutilizarse ese bool como certificación universal de integridad del input fijo.
- El par de claves se rechaza vía `pair_cost` cuando está habilitada la política explícita. No es una prohibición hard universal añadida a todas las variantes NULL/configuración legacy.
- El fallback de `distribute_structural_week` puede ejecutar una búsqueda completa y otra del subconjunto retenido. **12000 es por llamada**, no un límite probado por semana u horizonte. El bool no conserva la causa del intento completo fallido.
- El coste de descanso preferido cuenta sesiones en esos días, no días ocupados únicos. La tupla explícita prioriza descanso, después largos; no agrega ambos en un único número de preferencias.
- Un target de duración nullable se trata como cero en varias sumas. Las recetas generadas suelen tener minutos válidos, pero ese contrato no permite certificar capacidad de cualquier entrada incompleta.
- El validador final comprueba carga asignada/capacidad/competición, pero no es un verificador exhaustivo de espaciamiento de claves, veto preevento o mismos largos. Tampoco demuestra optimalidad.
- `search_limit_reached = nodes >= MAX_SEARCH_NODES` no distingue por sí solo corte real de terminar exactamente en ese número. Un nuevo resultado debe registrar si quedaron ramas sin explorar.

No se presentan estos puntos como regresiones observadas en los cinco replays ni como defectos ya reproducidos/corregidos en esta intervención. No se modifica código para resolverlos aquí.

## 5. Arquitectura propuesta y responsabilidades

Se mantiene **un único** `distribute_week`, coordinado por el `build_session_plan` existente. `distribute_structural_week` sigue siendo adaptador de intents completos/subconjunto, no un segundo motor. Los predicados de compatibilidad/capacidad y los contratos de intención se reutilizan. No se propone un DSL genérico de restricciones, otra base de datos de planes ni una dependencia de optimización externa.

La extensión mínima es un sidecar interno de búsqueda, provisionalmente `CalendarSearchDiagnostics`, basado en FrozenModel y referencias a contexto/semana, sin copiar recetas ni crear otro SessionIntent. Reutiliza IntentReason/IntentConstraint para fuentes y StructuralWeekResult para colocados/unplaced. Sus campos nuevos describen el proceso de búsqueda, que hoy no tiene contrato equivalente.

Separar tres ejes evita conclusiones falsas: **completitud de colocación**, **validación de las restricciones aplicables** y **estado de búsqueda**. Una semana parcial puede respetar capacidad y seguir sin satisfacer el intent; un testigo encontrado por un predicado limitado no certifica reglas no comprobadas. La aceptación de planes continúa siendo responsabilidad de su aplicación actual.

## 6. Flujo de planificación e integración

```mermaid
flowchart TD
    C[Contexto y preferencias] --> S[SeasonStructure y WeeklyBudget existentes]
    S --> I[WeeklyPlanningIntent y SessionIntent]
    I --> V[Volume Intent de resistencia / fuerza legacy]
    V --> N[Needs e identidades del intent]
    N --> G[Greedy existente / testigo inicial]
    G --> Q[seed_prescriptions: lista completa por intent]
    N --> Q
    Q --> B[IntentWorkoutBuild.prepare]
    B --> D[Distribuidor semanal existente ampliado]
    G --> D
    D --> W[Semana final y StructuralWeekResult]
    D -. fuera del artefacto .-> R[Diagnóstico interno de búsqueda]
    W --> F[IntentWorkoutBuild.finish]
    F --> P[Artefacto / reconciliación existentes]
    P -. observación .-> T[Strength Timing shadow]
```

El esquema detalla la ruta explícita. La ruta NULL conserva su generación y observación legacy; no pasa automáticamente a la nueva política de calendario. La autoridad de duración de resistencia sigue arriba del distribuidor, no dentro de él.

El greedy se ejecuta antes de `prepare`; `seed_prescriptions` recupera también los intents omitidos por esa primera colocación. La preparación de contenido ocurre antes de la distribución final de las semanas. El bloque 6 no debe cambiar ese orden ni realimentar progresión/calidad con sus fechas optimizadas.

La aplicación puede reconstruir entradas por adaptación numérica: el informe debe corresponder solo al último pase/contexto y limpiarse al iniciar otra generación, como hacen los sidecars actuales. No persistirlo, añadirlo a schemas públicos ni incluirlo en hashes. En especial, las métricas nuevas no deben escribirse en `SessionPlacementDecision.context`: ese contenido forma parte de la prescripción y puede afectar identidad. La instrumentación sin cambios de fecha debe conservar **todos los bytes** de artefactos protegidos.

## 7. Restricciones obligatorias y preferencias flexibles

La fuente de verdad son las reglas actuales con su aplicabilidad, no una lista nueva desconectada del código. La unificación futura debe extraer/reutilizar predicados y hacer que construcción/búsqueda/verificación coincidan; no mantener copias con umbrales distintos.

| Regla | Naturaleza y alcance conservado |
|---|---|
| Identidad, atleta, horizonte y semana | Hard de integridad; no mover entre semanas en la primera implementación |
| Sesión fija y competición | Fecha inmutable; competición exclusiva y en marcador correcto |
| Disponibilidad y minutos | Hard con límites existentes; no acortar recetas para hacerlas caber |
| Máximo diario/slot y máximo semanal | Hard; competición consume capacidad semanal; política automática de dobles conserva su límite actual |
| Parejas incompatibles y dos claves simultáneas | Hard donde `IntentConstraint.enabled`/política explícita lo establecen; respetar diferencias legacy |
| Fuerza en los dos días anteriores al evento | Regla hard existente, no nueva afirmación fisiológica universal |
| Espaciamiento mínimo entre mismos largos | Regla existente, default 5 días; cobertura actual de fronteras parcial, no garantía de todas las combinaciones con fijos |
| Intención/frecuencia | Conservar todas las identidades; si no caben, informar unplaced/causa sin reescribir el target |
| Carga asignada y techo semanal existentes | Invariantes del materializador/validador; no recalibrar cargas para mejorar calendario |
| Días preferidos libres y días de largos | Preferencias blandas explícitas, nunca disponibilidad falsa |
| Separación entre claves en días distintos | Preferencia/advertencia con gap actual, default 2 días; no convertir en veto general |
| Fuerza adyacente, fuerza+largo, concentración y dobles redundantes | Costes blandos existentes; no nuevas prohibiciones |

Casos de política a caracterizar antes de ampliar cobertura: compartir día con una sesión fija; competición cuando el slot de entrenamiento está ausente frente a max_sessions=0; máximos diarios mayores de 2; duplicados de un mismo largo dentro de una semana; datos de duración desconocidos. Si el contrato actual no permite certificar alguno, informar integridad/capacidad no verificable en el sidecar. No rellenar unknown con cero ni cambiar de forma encubierta la ruta NULL.

`earliest_time/latest_time` no justifican inventar horas de inicio. La factibilidad actualmente demostrable es por día/minutos. No hay un margen genérico de transporte/cambio de disciplina: se suman las duraciones prescritas bajo ese alcance limitado, sin afirmar que modelan todo el tiempo real. Un margen futuro requeriría dato/política explícita y otra validación.

## 8. Estrategia de distribución y de búsqueda

Mantener las recetas y la composición, precalcular dominios y usar las mismas reglas para filtrar semillas y ramas. Conservar el candidato actual si es un testigo válido, incluso al agotarse el presupuesto; no confundir semilla parcial con solución completa.

Evolución propuesta tras instrumentación:

1. Semillas completas y deterministas: calendario original factible; largos preferidos con huecos para dominios estrechos; alternativa con doble compatible que preserve un día libre. No obligar a usar ninguna si empeora reglas superiores.
2. Orden MRV existente, con claves/largos como desempate y luego `intent_id`/ordinal estable. No fijar irrevocablemente las claves antes del resto: esa decisión puede dejar una sesión sin dominio.
3. Poda inmediata por capacidad, minutos, pareja, exclusividad y reglas temporales existentes. Añadir capacidad residual y detección de dominios vacíos, que son condiciones necesarias, no pruebas suficientes de factibilidad global.
4. Branch-and-bound solo con límites inferiores admisibles de los niveles lexicográficos. No podar una rama por un coste blando que podría compensarse mejorando un nivel anterior. Oráculo exhaustivo solo en fixtures pequeños.
5. Simetrías solo entre intents indistinguibles en receta, objetivos, claves, restricciones y procedencia. Igual deporte/rol/duración no basta.
6. Presupuesto determinista por nodos/candidatos; mantener inicialmente el límite actual por llamada. Medir intentos completo/subconjunto antes de decidir si se comparte un presupuesto por semana. No aumentar el límite por defecto sin evidencia.
7. Evaluación final de horizonte y, solo si queda justificado, reparación acotada entre vecinos que preserve pertenencia semanal e identidades. No un bucle anual sin cota ni desplazamientos silenciosos entre semanas.

Score propuesto: niveles nombrados de preferencias explícitas, costes de dominio, heurística y desempate. La primera instrumentación describe **exactamente la tupla vigente**, sin cambiar su orden. Una política posterior debe fijar explícitamente si descanso/largos se agregan o se comparan lexicográficamente y si descanso se cuenta por fecha ocupada única; son cambios de preferencia, no refactorizaciones neutras. Se recomienda contar la violación de un día libre una vez por fecha y mantener trazable el desempate frente a largos, sujeto a sus fixtures y aprobación de esa política antes de activarla.

Estados internos propuestos: testigo validado sin optimalidad probada; óptimo dentro del modelo explorado; búsqueda exhaustiva sin testigo dentro de ese modelo; límite sin testigo; entrada/alcance no verificable. Una interrupción operativa se distingue del límite lógico. «Sin testigo» no equivale a inviabilidad del problema real, especialmente si los dominios excluyen días fijos conservadoramente. La ausencia de movibles también requiere comprobar las reglas aplicables antes de certificar.

No se implementa otro score basado en carga diaria, fatiga o recuperación no disponibles. Se conserva y explica la política vigente de roles/prioridades como aproximación de dominio.

## 9. Sesiones clave y largos

Se consumen `key_session`, SessionPriority y tipos ya generados; no se reclasifican workouts por su título o duración. Los largos deben recibir preferencia de día y atender restricciones vecinas, manteniendo una solución completa como objetivo anterior a mejoras blandas.

`max_key_sessions_per_week=2` no debe convertirse en una nueva eliminación hard: `_needs` calcula presupuesto de calidad no larga y conserva largos estructurales. Puede haber dos largos y otra clave. El distribuidor no debe «corregirlo» borrando una tercera sesión o cambiando su intensidad.

Una pareja de claves el mismo día permanece incompatible en la ruta explícita actual; el gap entre días continúa blando. Se incorporará a la evaluación el impacto de fijos y claves vecinas, con la misma aplicabilidad de reglas y sin inventar descanso adicional. Toda concesión blanda explica qué preferencia prevaleció y qué sesiones afectó.

## 10. Dobles, multideporte y bricks

`pair_cost` es la única política de pareja reutilizable: swim+strength tiene coste 0; bike+run, coste 1 cuando objetivo/segmentos relacionados lo permiten; strength+run/bike tiene coste 2 o 6 con largo. Son **costes heurísticos existentes**, no tiempos de recuperación ni unidades fisiológicas. Swim+run se admite en el alcance de aquathlon/segmentos soportados. No se generaliza swim+bike ni se crea otra tabla deportiva.

Triatlón y duatlón pueden conservar bici y carrera individuales el mismo día, con minutos/capacidad y máximo una clave según la regla explícita. Carrera+bici y bici+carrera son indistinguibles para el predicado simétrico actual: no hay datos horarios para certificar un orden de transición. Una doble solo gana si mejora niveles relevantes; si días separados cumplen igual, se prefiere evitar concentración innecesaria según el score aprobado.

**No existe brick estructurado en el dominio auditado.** No se inventa sesión combinada, objetivo nuevo, contenido, transición deportiva ni una excepción para dos claves. Los `transitions` de Strength Timing son huecos entre ejercicios; `prescription_level_transition` es progresión numérica; ninguno debe reutilizarse como semántica de brick. Los tests de brick de esta etapa son negativos: no creación accidental y conservación de dos identidades. Una verdadera receta brick queda fuera de 6 hasta una extensión deportiva explícita.

## 11. Recuperación e interferencias

Lo aplicable con datos actuales son reglas de días/roles: separar claves blandamente, penalizar fuerza adyacente, preservar descansos preferidos, espaciar mismos largos y aplicar el veto preevento ya existente. Fuerza+carrera y fuerza+ciclismo no tienen prohibición hard general; fuerza+largo puede perder frente a una alternativa mejor por su coste existente.

No hay hora de sesión, 1RM/carga externa por ejercicio, recuperación individual futura ni evidencia suficiente para introducir 24/48/72 horas universales, veto a días exigentes consecutivos o un índice de interferencia entre deportes. La intensidad, RPE o carga estimada tampoco se convierten automáticamente en ese dato. No se usa el tiempo shadow de fuerza para reducir o aumentar descanso/capacidad.

La continuidad de dos semanas exige incluir sesiones vecinas/fijas en la evaluación de las mismas reglas actuales. La evidencia de ejecución pasada del calendario puede informar otros módulos existentes, pero 6 no debe proyectar que un entrenamiento futuro ya se completó ni recalcular estado fisiológico por calendario.

## 12. Reconciliación, identidad y aceptación

Se reutilizan `structural_week_result`, `compare_weekly_intent`, `_finalize_structural_week`, `refresh_explicit_date_warnings`, `validate_session_plan` y `reconcile_plan_load`. La búsqueda no altera presupuesto, load_floor/ceiling ni targets para cerrar diferencias numéricas. La suma asignada y la estimación prescrita son magnitudes distintas.

`reconciliation_state` separa cobertura/calidad de confianza bloqueante; la implementación actual no suministra evidencia calibrada para bloquear por simple desviación. El guard de aceptación reconstruye diagnóstico desde prescripciones verificadas y debe conservarse sin nuevas condiciones basadas en score de calendario o elegibilidad de fuerza.

El bloque 6 solo renueva los diagnósticos de colocación que le corresponden, sin duplicar toda la evaluación del 7. Los warnings de fecha deben corresponder al calendario final; los actuales callbacks/bool y subconjuntos deben conservar su contrato mientras se añade el sidecar. Unplaced debe distinguir límite sin testigo de restricciones demostradas cuando exista esa evidencia, sin presentar un fallo greedy como prueba matemática.

Dos niveles de identidad: para instrumentación sin cambio de calendario, conservar bytes y fingerprints completos; para una mejora futura de fechas, conservar `intent_id`, definición, targets, duración, carga y ancla, dejando que la proyección de identidad existente refleje los cambios reales. No congelar un fingerprint obsoleto ni exigir identidad del artefacto completo si cambian sus fechas. El matching de intents con roles repetidos requiere fixtures dedicados antes de usarlo como prueba de equivalencia o simetría.

La reprogramación manual persiste una acción e historial, mientras el bloque 6 trabaja sobre generación de preview. Compartir algún predicado puro en el futuro no autoriza a ejecutar el optimizador en planes aceptados, endurecer la API manual o reescribir su historial durante esta etapa.

## 13. Subdivisión definitiva propuesta

Se adopta una subdivisión del **mismo bloque original**, reduciendo las fases provisionales redundantes. Cada subbloque requiere su encargo de implementación; aquí solo se diseña.

| Subbloque | Objetivo/alcance y archivos previsibles | Contratos/algoritmo y dependencias | Pruebas/aceptación, riesgos y activación |
|---|---|---|---|
| **6.1 — Auditoría y arquitectura** | Este documento; fuentes de 0–5/4A/4B y distribuidor | Identificar reglas, cobertura y vacíos sin modificar runtime | Entrega actual documental; no activación ni nueva suite pretendida |
| **6.2 — Diagnóstico y contratos mínimos de búsqueda** | `weekly_distribution.py`, integración efímera en `application/planning_preview.py` si hace falta; pruebas de distribución/estructurales y un test de diagnóstico | Sidecar FrozenModel, fuentes IntentReason/IntentConstraint; observar la búsqueda actual sin nuevas semillas/poda/score | Bytes idénticos en cinco escenarios/NULL; sin datos reales, schemas ni aceptación modificados. Riesgo: métrica en fingerprint o pérdida de callback. Solo observación |
| **6.3 — Búsqueda, prioridades y score verificable** | Mismo distribuidor y predicados reutilizables de `session_compatibility.py`/validación; contratos anteriores | Semillas completas, MRV/IDs, poda admisible y score versionado; parte de 6.2 y del bloque 5 conservado | Oráculo pequeño, equivalencia de hard, claves, límite y determinismo; comparar nodos/calidad. Riesgo: poda incorrecta o cambio de preferencia encubierto. Comparación observacional antes de elegir salida |
| **6.4 — Coordinación con fijos y fronteras** | Distribuidor, coordinador de `session_planning.py` y helpers de intención ya existentes | Aplicar mismas reglas a vecinos/fijos, dobles y costes de recuperación vigentes; reparación solo acotada si procede | Restricciones entre semanas, fijos, carrera/descarga y frecuencia no perdida; sin bricks ni reglas fisiológicas. Riesgo: orden de semanas/simetrías/capacidad compartida. Mantener política anterior hasta revisar resultados |
| **6.5 — Validación del calendario y entrega a 7/8** | Auditores reutilizables y suites de horizonte; integración solo de informes de 6 | Certificar alcance/completitud/búsqueda, conservar reconciliación actual; no crear evaluador completo del producto | Cinco escenarios, deportes sintéticos, rendimiento/fronteras y fallbacks documentados. Riesgo: confundir búsqueda con cumplimiento global. Cualquier activación productiva requiere decisión explícita y coordinación con 8 |

Se integra la propuesta provisional de «recuperación e interferencias» en 6.3/6.4 porque no hay nueva política fisiológica justificable. La reconciliación global completa se mantiene en el 7; la activación de la arquitectura completa, en el 8. No se crea un nuevo bloque numerado para la deuda de fuerza.

## 14. Criterios de aceptación del bloque 6

- Criterio original completo: mismas sesiones antes/después, dobles solo si ayudan, rendimiento y fronteras medidos.
- La frecuencia mantiene target TOTAL con fuerza y separa competición/capacidad. Una intención no colocada conserva identidad, causa y clasificación; no se disfraza como reducción de fase.
- Ningún candidato seleccionado viola una regla hard aplicable; alcance de certificación explícito y conflicto fijo/unknown no oculto. No se cambia el alcance legacy por un helper reutilizado sin prueba.
- Definitions, targets, carga, duración y ancla no cambian al distribuir. Fuerza sigue legacy y Timing sigue shadow, incluso en casos complete/elegibles sintéticos.
- Días preferidos libres/largos y costes de dominio siguen una precedencia documentada y versionada. Una mejor semilla nunca se selecciona sin verificar la lista completa.
- Estados y métricas veraces incluso si no cambia el calendario, si no hay movibles o si falla el intento completo y se conserva un subconjunto.
- Determinismo de resultado, razones, orden y presupuesto lógico; tiempos de pared solo operacionales, fuera de decisiones, hashes y snapshots de igualdad.
- Medición por llamada, semana y horizonte; mismo presupuesto de comparación. No imponer ahora un objetivo arbitrario en milisegundos ni afirmar mejora con un único caso.
- Legacy NULL y modo anterior conservan su salida cuando no se activa una nueva política. Añadir diagnóstico no cambia versión de configuración fingerprinted ni artefactos.
- No crear bricks, nuevas duraciones, cargas, sesiones extra, schemas públicos o escrituras de datos reales como efecto del calendario.

## 15. Plan de pruebas y escenarios

Las cinco capturas existentes son variantes de contexto de referencia y se solapan; no representan cinco cohortes ni validación de todos los deportes. Permanecen privadas. Los nuevos fixtures compartibles deben ser sintéticos, con IDs y fechas artificiales. No publicar capturas para hacer reproducible la suite.

| Escenario | Tipo de evidencia | Aceptación prevista |
|---|---|---|
| Triatlón, target 6 con fuerza 2, preferencia de día libre y dos largos | Sintético + replays existentes | 6 TOTAL; largos/descanso según precedencia; sin sesiones añadidas |
| Duatlón, bici+run con una sola clave | Sintético; pruebas de parejas ya existentes | Doble compatible si mejora; siguen siendo dos sesiones sin orden de brick inventado |
| Carrera, ciclismo y natación individuales | Sintético | Conteos/roles del intent; no introducir un deporte o fuerza adicional para «rellenar» |
| Aquathlon swim+run | Sintético dentro del alcance actual | Conservar compatibilidad por objetivo/segmentos; no generalizar a swim+bike |
| max diario/slot 1, 2 y preferencias mayores | Sintético | Respetar política automática actual; no tercera sesión por mero hueco disponible |
| Minutos justo suficientes/insuficientes | Sintético | Sumatorio exacto de prescripción; no acortar ni usar fuerza shadow para caber |
| Descanso preferido frente a doble / doble innecesaria | Sintético | Comparación de semanas completas; evitar concentrar cuando no mejora niveles relevantes |
| Dos claves, fuerza+largo y fuerza en días adyacentes | Sintético | Separar hard explícito de costes blandos; permitir trade-off documentado, sin veto nuevo |
| Misma familia de largo a ambos lados de semana | Sintético | Regla existente aplicada con contexto vecino; evaluar resultado final, no solo candidato local |
| Fijo manual y competencia por capacidad | Sintético | Fijo intacto; caracterizar bloqueo del día y score antes de aprobar cualquier ampliación |
| Semana de competición / máximo semanal reservado | Sintético + escenario race-cap existente | Evento inmutable/exclusivo; conservar unplaced por límite sin reducir intención |
| Slot ausente frente a slot cero en día de competición | Sintético de caracterización | Hacer visible cualquier discrepancia de política; no mover evento para ocultarla |
| DELOAD, TAPER, BUILD/SPECIFIC, semanas parciales | Sintético + fases realmente presentes en capturas | Consumir recetas ya modificadas por fase; no duplicar descarga ni inventar PEAK/RECOVERY no presentes |
| Duración desconocida / reglas incompatibles / referencias inválidas | Sintético | No certificar capacidad completa ni asumir cero; sin falsas pruebas de inviabilidad |
| Límite con testigo / límite sin testigo / exhaustividad pequeña | Sintético, oráculo acotado | Estado correcto y retención del mejor testigo verificado |
| Ningún movible / calendario sin cambios / fallback parcial | Sintético | Diagnóstico no perdido, alcance correcto y cero cambio de identidad por observación |
| Repetidos del mismo rol e inputs con orden permutado e IDs estables | Sintético | Binding inequívoco o límite explícito; ninguna simetría inválida |
| Brick solicitado sin dominio que lo represente | Negativo sintético | No crear combinado; señalar alcance no soportado, conservar sesiones individuales |
| NULL, adaptación numérica y aislamiento de atleta | Suites previas + fixtures | Sin cambio accidental de ruta; solo informe del último contexto; sin filtración entre llamadas |
| Fuerza partial/unavailable/complete/elegible sintética | Suites 4B | Ninguna activación ni sustitución de legacy |

Reutilizar `test_frequency_intent.py`, `test_weekly_distribution.py`, `test_compatible_double_sessions.py`, `test_weekly_intent_shadow.py`, `test_structural_weekly_intent.py`, `test_endurance_volume_authority.py`, `test_volume_intent_shadow.py`, pruebas de carga/guard y las seis suites de fuerza. `test_planned_session_rescheduling.py` y calendario protegen que no se amplíe la escritura manual como efecto secundario.

Validación futura: pruebas del alcance en cada cambio, regresión backend completa, frontend/build si se toca su contrato o interfaz, compileall y diff-check. En el cierre, todos los cinco replays, comparación por fase/semana y todos los casos nuevos; preservar como mínimo el inventario previo sin omisiones injustificadas. Para 6.2 se exige identidad byte a byte completa; para cambios aprobados de fechas posteriores se comparan contenido/invariantes y diferencias de fecha/identidad justificadas. No se promete conservar el artefacto completo cuando se modifica deliberadamente su calendario.

## 16. Riesgos arquitectónicos y decisiones de control

| Riesgo | Control de diseño |
|---|---|
| Otro planificador o copia de reglas | Extender funciones existentes; extraer predicados compartidos solo con pruebas de equivalencia |
| Diagnóstico cambia huella/legacy | Sidecar privado, sin placement.context nuevo ni versión pública cambiada para instrumentar |
| Límite presentado como imposibilidad u optimalidad | Estados con testigo, alcance, exhaustividad y motivo real de corte |
| Fechas cambian contenido o asociación de intents repetidos | Ancla existente, mapping estable, comparación de definición y fixtures de duplicados |
| Fijos/vecinos fuera del score o validación | Caracterización previa y verificación del horizonte con reglas aplicables |
| Carga/recuperación interpretadas como evidencia más fuerte de lo que son | No calibrar con calendario ni añadir bloqueos por estimación; dejar unknown/review |
| Dobles indiscriminadas o brick encubierto | Mantener pair_cost, receta independiente y precedencia; no nuevo contenido |
| Coste anual duplicado por intentos/sidecar | Medir invocaciones y nodos agregados; observador no relanza el solver |
| Cambio de selección por reloj, orden o datos de otro atleta | Desempates estables; decisiones sin wall clock; reset/contexto de diagnóstico |
| Exposición de capturas o escrituras reales | Fixtures sintéticos, auditoría offline, sidecars internos; sin aceptación ni migraciones reales |

La activación futura debe usar el mismo distribuidor con política identificada y una ruta anterior conservada, no dos motores con restricciones divergentes. Seleccionar una política nueva solo tras resultados comparables y autorización propia; fallback explícito a la ruta anterior con causa si se aborta o no hay testigo certificable. No activar en NULL por accidente ni activar Strength Timing. La decisión productiva del conjunto se coordina con el bloque 8.

## 17. Primer subbloque de implementación recomendado: 6.2

Implementar **solo contrato y observación de la búsqueda actual**, después de aprobar este diseño. Archivos previstos: `weekly_distribution.py`, su consumidor estructural si necesita transportar el sidecar y la propiedad efímera de aplicación; tests de diagnóstico/distribución (por ejemplo, un nuevo `backend/tests/test_weekly_distribution_diagnostics.py`) y el auditor offline existente. Sin nuevos endpoints, tablas, schemas públicos, contenido de workout, selección de fechas ni flags productivos.

Campos mínimos propuestos, sin segundo modelo de plan: versión privada del diagnóstico; contexto/semana; clase de intento (lista completa/subconjunto/legacy); conteos de movibles/fijos y tamaños de dominio; límite y nodos visitados; candidatos completos; semilla válida dentro del alcance actual; corte real por presupuesto; existencia de testigo; score nombrado vigente y desempate; calendario cambiado; referencia a colocados/unplaced existentes. Alcance de validación explícito, sin llamar «globalmente factible» a lo que solo verificó el predicado actual. Tiempo de pared opcional y operacional, nunca decisorio.

Mantener `status_observer` compatible o añadir otro callback opcional; no cambiar su bool a un objeto truthy que haga aceptar un fallo como True. Registrar también los retornos tempranos y ambos intentos del adaptador estructural, sin ejecutar otra búsqueda para obtener estadísticas. No añadir nuevas semillas, poda, reordenación ni políticas de recuperación en ese primer cambio.

Criterios de salida de 6.2: diagnósticos deterministas salvo tiempo operacional; métricas disponibles sin cambio de calendario; referencias de atleta/contexto correctas y limpieza de estado tras error; interpretación correcta de límite/testigo; bytes íntegros de workouts/planes/fingerprints/reportes anteriores en los cinco escenarios y NULL; fuerza legacy y todos los guards intactos. Medir el coste añadido y la frecuencia real de agotamiento sin inventar objetivos de rendimiento. La entrega siguiente contendría código acotado, pruebas y evidencia; **esta intervención no lo implementa**.
