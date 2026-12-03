# Bloque 6.4 — Fixed Sessions, Weekly Boundaries and Bounded Repair

Nota de publicación: este informe conserva los resultados y el estado histórico de implementación anteriores a la consolidación Git. La evidencia privada referenciada permanece fuera del repositorio. El cierre actualizado se recoge en `block6-final-summary.md`.

## 1. Alcance original recuperado

Se aplica el alcance de `block6-implementation-design.md` (secciones 7–13) y `block6-4-preparation.md`: coordinación experimental con fijos/vecinos, mismas reglas deportivas y reparación acotada si procede. Un solo núcleo de distribución, sin activar selección nueva. 6.5 conserva validación del calendario y entrega a 7/8; no se implementan evaluación global de producto o activación.

## 2. Auditoría inicial

Referencia: rama `sprint-0.8a-authentication`, HEAD `b09fcce703490291f93edd50878a00e9c14088eb`, 2.113 pruebas backend, 79 específicas y cinco replays protegidos. Se revisaron diseño, preparación, entregas 6.2/6.3A/6.3B y consolidación; contexto/diagnósticos, distribuidor, aplicación, Weekly/Session Intent, disponibilidad/frecuencia, validación de competición, calendario y reprogramación. Baseline privado de hashes y dos fuentes en `informe/block6-4-baseline/`.

Fuentes reales de estado: `SessionPrescription.flexible` y disciplina de competición en el input generado. `PlannedTrainingSession` aporta UUID, atleta, fecha, estado/origen y plan, pero no un nuevo flag de bloqueo importable por inferencia. `PlannedSessionActivityLink` vincula planificación/actividad; `PlannedSessionScheduleChange` registra una reprogramación manual, sin convertirla automáticamente en fija. Ninguna de estas tablas se consulta o modifica para esta implementación.

## 3. Contratos reutilizados

`FrozenModel`, `CalendarConstraintContext`, referencias de entrada, `InputDayOccupation`, `CalendarRuleEvidence`, `CalendarSearchDiagnostics`, `SearchCount`, `SearchScoreTerm`, prescripciones y configuración existentes. Capacidad y parejas siguen en `daily_capacity` y `pair_cost`; frecuencia, necesidades, contenidos, carga y presupuestos permanecen aguas arriba.

El núcleo `_distribute_week` recibe únicamente un parámetro privado opcional de coordinación. En ausencia de ese parámetro sus decisiones y diagnósticos protegidos se conservan. La aplicación no abre la nueva captura; el coordinador llama a un observador que retorna inmediatamente si no existe un opt-in explícito.

## 4. Contratos nuevos

`calendar_coordination.py`, versión privada `0.8G.2E.1-calendar-coordination-6.4`:

- `BoundarySnapshot`: atleta, fingerprint de contexto, intervalo adyacente de siete días, procedencia, cobertura, prescripciones y referencias. Valida intervalo, fechas, partición/identidad y coherencia de conocido-vacío/conocido-con-sesiones/unknown.
- `FixedEvidence`: índice original, referencia, día, duración conocida/unknown, razón de fijo y procedencia `SessionPrescription`.
- `ResidualDay`: ocupación fija conocida, desconocidos, capacidad restante o indeterminada, conflicto o exclusividad de evento.
- `CoordinationResult`: contexto de input, fronteras/fijos/ocupación, conflictos antes/después, condiciones no evaluables, traza del núcleo, score inicial comparable cuando existe, podas, referencias y fechas propuestas, estado y aceptación limitada.
- `HorizonCoordinationReport`: comparaciones por intento, conflictos del horizonte inicial y candidato final, pasada única y fallback.

Los contratos no son públicos ni se incorporan a artefactos, fingerprints, placement, API o DB. Se validan particiones de referencias y fijos, posición fija y condiciones de aceptación. No hay reloj o aleatoriedad en estos informes. Las mediciones están exclusivamente en la auditoría externa.

## 5. Sesiones fijas e identidad

Competición o `flexible=False` constituye fijo; el resto permanece flexible. Una preferencia de viernes, fecha previamente asignada, origen humano o cambio manual no crean por sí mismos un bloqueo nuevo. La competición conserva fecha y exclusividad.

Las referencias vinculan contexto/semana, contenido y ocurrencia. Para fijos incluyen la prescripción completa e inmutable: mover flexibles no cambia su identidad. Para flexibles excluyen únicamente fecha/placement, preservando contenido y ocurrencias sin fusionar roles repetidos. No equivalen a UUID persistentes: la prescripción no dispone de ese vínculo. El contrato de atleta/contexto y objetivos relacionados valida el ámbito que puede demostrarse; no se finge una prueba de propiedad persistente por fila sin datos.

La validación de candidato compara multiconjuntos de contenido, cantidades y prescripciones fijas completas. Rechaza cambios de semana, frecuencia, receta o ubicación fija. No se importa actividad ejecutada; por tanto, un enlace plan-actividad no se suma como otro entrenamiento. Su importación/deduplicación persistente sigue sin estar representada y se prueba como extensión no aceptada por el contrato.

## 6. Ocupación y disponibilidad

Una sesión fija de entrenamiento conocida puede compartir día con flexibles cuando lo permiten plazas, suma de minutos y pareja vigente. Sus minutos/plaza se incorporan una sola vez a contadores iniciales, semillas, validación de semilla y poda residual. La competición bloquea el día completo.

Duración fija desconocida produce capacidad temporal indeterminada y no se ejecuta una reparación certificable de ese input. No se sustituye por cero ni por estimación de fuerza. Un subtotal conocido que ya excede el slot demuestra ese conflicto incluso si faltan otros datos. Slot ausente no se rellena con minutos disponibles.

En la ocupación, los minutos y duraciones desconocidas se refieren a entrenamiento fijo. El evento conserva duración no estimada en su evidencia propia; capacidad adicional cero procede de la exclusividad, no de deducir tiempo cero.

Un fijo fuera de disponibilidad, exceso diario o incompatibilidad fija se diagnostica sin moverlo. El exceso semanal de la lista completa y las fechas fuera de semana son conflictos del input, sin borrar sesiones. El presupuesto de entrenamiento semanal específico sigue siendo responsabilidad upstream; se verifica aquí el máximo semanal disponible en preferencias.

## 7. Fronteras semanales

Coberturas: `KNOWN_SESSIONS`, `KNOWN_EMPTY`, `PARTIAL`, `UNKNOWN`. La ausencia de una declaración produce unknown, nunca descanso. Se rechazan scopes no adyacentes, duplicados, fechas fuera de intervalo y atletas/contextos u objetivos ajenos.

El coordinador construye snapshots del **calendario generado final ya colocado**, después de distribuir todas las semanas legacy; no usa como definitivas las semanas futuras provisionales de una iteración previa. Un intervalo íntegramente dentro del conjunto generado puede declararse conocido con sesiones o conocido-vacío. Intersección parcial con los extremos del horizonte es parcial; fuera de él es desconocido.

Conocido-vacío certifica solo esa lista de planificación generada, sin afirmar ausencia de entrenamiento real o satisfacción de intents no colocados. Cada informe declara `PLACED_INPUT_ONLY_UNPLACED_INTENTS_NOT_RECOVERED`. No se recuperan nuevas sesiones ni se leen datos de otros atletas.

## 8. Coordinación entre sesiones

Se reutilizan restricciones actuales de slot/minutos/plazas, parejas, exclusividad de competición, fuerza en los dos días anteriores al evento y separación del mismo largo. Esta última considera anclas fijas y vecinos conocidos, en ambos sentidos temporales. No se añade un nuevo veto general entre dos largos flexibles locales: su tratamiento local legacy sigue siendo coste blando; el alcance ampliado se aplica a fijos/fronteras.

Se incorporan al score las interacciones movible–ancla usando los mismos términos y umbrales existentes: separación de claves, adyacencias de fuerza/tipo/largos/deporte/similitud, spacing, concentración y coste de pareja/doble. Sin nuevos pesos ni ventanas fisiológicas. Los vecinos lejanos no reciben una penalización cuadrática creciente: los términos de concentración/spacing se limitan a la ventana semanal comparada. No se deduce intensidad de duración ni se convierte un incumplimiento blando en hard.

No se construye un brick; swim+strength y bike+run continúan como sesiones distintas con la compatibilidad ya vigente. Dos claves coincidentes siguen rechazándose donde se aplica la política explícita.

## 9. Reparación acotada

Entrada: semanas generadas, inmutables y con contexto declarado. Solo movimientos de flexibles dentro de su semana. Se reutilizan las cuatro semillas del 6.3B y su DFS; como máximo una invocación por semana y **una pasada forward**, conservando 12.000 nodos por invocación y propuestas greedy acotadas.

Se retiene la semilla original si es válida. El candidato usa el score existente ampliado a las anclas conocidas. Se acepta una reparación semanal únicamente con testigo, sin conflictos comprobados ni condiciones no evaluables. Un corte con testigo permite una propuesta válida, sin óptimo demostrado. Sin testigo se distingue agotamiento del modelo de corte por límite.

Las semanas posteriores observan las propuestas anteriores aceptadas. Al terminar se reevalúan los conflictos de todo el horizonte candidato contra su snapshot final. Para aceptar el horizonte se exige además cobertura/estado certificado de sus intentos; de lo contrario se declara `RETAIN_INPUT_HORIZON_NO_CERTIFIED_COMPLETE_REPAIR`. No hay segunda pasada, recursión anual o eliminación silenciosa.

Los extremos de un horizonte generado normalmente carecen de información exterior completa: se conserva esa limitación y puede no certificarse la reparación global aunque existan reparaciones interiores válidas. Este fallback es deliberadamente conservador. En ningún caso el horizonte privado sustituye al calendario efectivo.

## 10. Semillas, poda y diagnósticos anteriores

Dominios incorporan ocupación/pareja fija y mismos largos con anclas conocidas. Las plazas/minutos fijos se inicializan en todos los estados y propuestas; así no se promete capacidad inexistente. Los contadores 6.2 conservan sus unidades y particiones. La poda 6.3B sigue comprobando solo condiciones necesarias: dominio residual vacío, plazas insuficientes y minutos insuficientes conocidos. No hay dominancia, fusión de estados o poda por preferencias.

El nuevo informe contiene la traza experimental del mismo contrato de búsqueda, no otro sistema de selección. Su contexto/fronteras de autoridad están en `CoordinationResult`; los indicadores del mecanismo de captura legacy en `search` no sustituyen ese ámbito explícito. El contexto 6.3A se reutiliza como descripción protegida del input; sus etiquetas históricas no autorizan la coordinación.

Las capturas 6.2 y 6.3B solo reciben sus llamadas anteriores: las búsquedas 6.4 usan callbacks locales y no contaminan esos registros. Captura nueva `ContextVar`, anidable y restaurada incluso ante error. Reportes de aplicación y fingerprints permanecen intactos.

## 11. Garantías de seguridad

Un fijo nunca pertenece a la variable de búsqueda. La validación posterior comprueba integridad completa y posición fija. La suma fija aparece una sola vez en capacidad; las referencias de frontera están fuera del rango local. Unknown no aporta minutos/plazas libres ni permite certificar el exterior.

La poda conserva su justificación: una extensión no libera lo ya ocupado y necesita fecha/plaza/minutos para cada pendiente. Compatibilidad con fijos y mismos largos con anclas son filtros sobre datos conocidos, no inferencias sobre vecinos ausentes. La poda temporal agregada exige duraciones conocidas. Las preferencias solo ordenan/comparan, nunca descartan definitivamente.

No se afirma inviabilidad global a partir de un fallo local ni optimalidad de reparación/horizonte. La validación tampoco se presenta como el evaluador unificado del bloque 7.

## 12. Oráculos sintéticos

Producto exhaustivo de fechas para fixtures pequeños, solo en tests. Se compara el conjunto completo de vectores puntuados con el conjunto admisible de referencia, incluyendo plazas fijas, minutos, parejas y separación del largo vecino. Incluye cobertura parcial: las filas conocidas restringen el modelo, pero no certifican el calendario ausente.

Se comprueba igualdad de conjuntos, no solo el mejor resultado, y ausencia de falsos descartes en los casos examinados. No se extrapola exhaustividad al año completo. La referencia no es un segundo planificador productivo.

## 13. Matriz comparativa

| Caso | Resultado verificado |
|---|---|
| 0/1/varios fijos | Particiones correctas y prescripciones fijas intactas |
| Swim flexible inicialmente sin slot + fuerza fija conocida | Reparación al mismo día compatible, sin cambiar fuerza o crear sesiones |
| Fijo con minutos insuficientes, slot ausente/cero o límite diario | Conflicto explícito, sin desplazamiento |
| Fijo de duración unknown | Capacidad temporal indeterminada, sin certificación ni uso de legacy como evidencia independiente |
| Competición sin slot frente a slot cero | Se conserva política vigente: sin slot usa máximo global; slot cero puede violar el máximo diario |
| Largo frente a vecino anterior/posterior conocido | Fecha flexible reparada respetando el gap vigente |
| Preferencia de día y claves adyacentes | No se fijan ni se vetan; costes blandos comparables |
| Pareja compatible/incompatible y dos sesiones individuales | Política existente, sin brick |
| Límites, falta de reparación y exceso semanal | Estados diferenciados, frecuencia intacta |
| Cobertura vacía/partial/unknown y scopes ajenos | No se infiere descanso; validaciones de ámbito/identidad |
| Actividad vinculada | No se importa ni se contabiliza sin contrato soportado |
| Horizonte con conflicto final y extremos unknown | Detección final, pasada única y fallback explícito |
| NULL, target6 actual/referencia, carrera-cap y dobles | Cinco replays protegidos y comparación privada separada |

Comparación sintética adicional sobre **exactamente la misma semana, contexto y filas vecinas** (`informe/block6-4-synthetic-comparison.json`): el caso swim+fuerza fija pasa de ausencia de testigo legacy y conflicto de slot a reparación válida (1 frente a 2 nodos); el caso de clave fija reduce el uso del gap blando de 1 a 0 manteniendo 3 nodos en ambas rutas. Sin fijos conserva el caso válido (10 nodos cada ruta); ante capacidad insuficiente ambas carecen de testigo, pero la poda reduce 5 a 1 nodo. Se conservan contenido/fijos en los cuatro casos. Son mejoras funcionales de fixtures, sin extrapolación al calendario real.

En los cinco replays: **239 intentos**, 224 resultados semanales válidos para el ámbito declarado y 15 indeterminados. Hay 8 propuestas con fechas distintas, 8 mejoras del score numérico comparable y 231 empates; los 224 resultados válidos incluyen semanas sin movimiento, no significan 224 calendarios cambiados. Se consideran 5 fijos de competición. No aparecen conflictos hard en el input ni en el horizonte candidato. Ninguno de los 5 horizontes completos se certifica, por cobertura exterior incompleta: se conserva el fallback. Cobertura: 463 fronteras conocidas con sesiones, 5 parciales y 10 desconocidas; conocido-vacío se ejercita sintéticamente.

## 14. Rendimiento observado

Auditoría externa `audit_calendar_coordination.py`: mide por separado núcleo baseline, búsqueda 6.3B, núcleo coordinado y worker completo. El núcleo coordinado no incluye construcción de snapshots/reportes; el worker completo incluye generación y las tres evaluaciones. No se comparan esas magnitudes como si fueran el mismo trabajo.

Una pasada sobre las mismas capturas de generación y ejecución concurrente con pytest; sin confianza estadística o benchmark aislado. Las llamadas baseline/6.3B corresponden a sus intentos locales originales; el 6.4 arranca del resultado legacy ya colocado y del snapshot final vecino. Por tanto, esos totales no son un A/B por llamada de estado inicial idéntico. Para comparar entradas idénticas se usa además la auditoría sintética descrita arriba. No se exige reproducir el +10,4 % histórico. Memoria acotada a vectores/contadores del núcleo, snapshots de vecinos y reportes por semana/pase, no todos los candidatos. La reconstrucción de snapshots recorre el horizonte por semana: se declara ese coste, sin prometer mejora de complejidad o pared.

Las contribuciones blandas de una movible en una fecha frente a anclas estáticas se calculan una sola vez por instancia de búsqueda y se reutilizan como vectores. La clave es índice local/fecha, ligada al contexto y anclas de esa instancia; no es una equivalencia de estados ni una poda. La tabla crece como sesiones × días × términos, sin retener hojas. Un test comprueba hits de caché y aislamiento entre instancias. La primera auditoría anterior a este ajuste se cerró y se repitió: no se mezclan sus tiempos con los de la versión final.

Pared acumulada observada del núcleo: baseline 151,367717 s; 6.3B 169,589528 s; coordinación 139,991638 s. Worker completo, que incluye las tres evaluaciones y generación/reportes: 519,523670 s. No se deduce aceleración de esos totales por sus diferentes estados iniciales y trabajo. El núcleo coordinado admite 1.976.644 nodos y registra 1.060 cortes; estos replays no activan las podas residuales, ejercitadas en fixtures. Las cuatro comparaciones sintéticas de una llamada muestran mayor coste total del coordinador por preparación/diagnóstico, aun cuando reduce nodos en el caso insuficiente; no son muestras estadísticas.

## 15. Pruebas

Se añaden **46 pruebas** del 6.4, además de conservar las **79 específicas anteriores**. La selección dirigida final pasa: **125 passed, 1 warning, 38,74 s**. Una ejecución anterior atravesó una interrupción de la sesión; su tiempo de pared no se utiliza como benchmark del algoritmo. La evidencia final y la suite completa se registran en `informe/block6-4-directed.log`, `informe/block6-4-final-backend.log` y `informe/block6-4-final-checks.json`. El primer ensayo completo, anterior al ajuste final de ocupación/caché, se conserva aparte en `informe/block6-4-backend.log`; no certifica las fuentes finales.

La suite completa usa copia aislada de HEAD más cinco fuentes de esta entrega, PostgreSQL local verificado y bases desechables de fixtures. La configuración privada temporal se retira al terminar. No se modifican datos reales, no se aceptan planes ni se desactivan pruebas. Frontend/build no se repiten: no se altera API/schema/interfaz ni sus dependencias; los cuatro cambios ajenos se preservan.

La revisión de ocupación corrigió un dato del sidecar: un día de competición tiene capacidad adicional cero por exclusividad, no minutos/plazas libres derivados del slot. No se estima por ello la duración del evento. Se añadió la aserción correspondiente y se repitió la validación sobre las fuentes finales, junto con la optimización de costes estáticos.

Resultado completo de las fuentes finales: **2.159 passed, 8 warnings, 668,59 s (11:08)**: las 2.113 pruebas de referencia más 46 nuevas. Compileall y `git diff --check` correctos, incluida comprobación de whitespace de archivos no rastreados. Se verifica por bytes que las cinco fuentes del snapshot probado coinciden con las finales. La configuración privada temporal se retiró al terminar. Las advertencias corresponden a dependencias/serialización y fixtures existentes; no hay fallos ni casos desactivados.

## 16. Identidad de artefactos protegidos

Cinco escenarios consolidados; comparación estricta de bytes de artefacto público (incluye workouts, calendario, orden, carga, duración y fingerprints), política temporal, elegibilidad de fuerza, diagnóstico 6.3A y evolución 6.3B. Resultados y tiempos 6.4 van en archivos separados, sin sobrescribir evidencias anteriores. La auditoría reconstruye la elegibilidad y exige 468 partial, cero elegibles y cero autorizaciones de activación.

Cada reporte experimental declara su propio contexto y ámbito; los reportes de todos los pases se mantienen separados del último artefacto efectivo. No se incorpora un dato experimental a un fingerprint protegido.

## 17. Limitaciones

No se importa calendario persistente, UUID plan-actividad, bloqueo manual o entrenamiento realizado. Las referencias son de snapshot, no una identidad persistente inventada; filas contractualmente idénticas conservan ocurrencias, sin prueba de identidad deportiva adicional. El origen declarado debe ser suministrado por un productor confiable del ámbito indicado.

Se coordina la lista ya colocada: no se reconstruyen intents omitidos ni se amplían sesiones. La capacidad del presupuesto semanal específico y las reglas upstream siguen fuera de esta comprobación local. No hay horarios, desplazamientos, bricks, estimación fisiológica o fuerza temporal activa. Duración desconocida bloquea certificación, incluso si una suma legacy permitiría dibujar fechas.

La pasada única no demuestra óptimo global y la conservación estricta ante fronteras parciales puede rechazar una propuesta útil pero no certificable. Los conflictos reportados por intento corresponden al snapshot de ese intento; los conflictos finales se recalculan aparte sobre el horizonte candidato. Ningún fallo prueba imposibilidad de todos los planes reales.

## 18. Archivos

Modificados: `backend/app/domains/planning/weekly_distribution.py` y `backend/app/domains/planning/session_planning.py`. Creados: `backend/app/domains/planning/calendar_coordination.py`, `backend/tests/test_calendar_coordination.py`, `backend/scripts/audit_calendar_coordination.py` y este informe. En la consolidación se incorpora también `backend/scripts/audit_calendar_coordination_synthetic.py`, versión reproducible del helper de comparación sintética, sin datos privados ni dependencia de backups.

Evidencias privadas nuevas: `informe/block6-4-*`, copia aislada final `backups/block6-4-final-validation` y ensayo anterior `backups/block6-4-validation`. El helper sintético de comparación y sus salidas se conservan como auditoría local, sin datos reales o escrituras DB. No contienen una propuesta de publicar capturas o credenciales. API, schemas, DB, migraciones, frontend y restantes fuentes se conservan.

## 19. Repositorio

Se mantiene la rama y HEAD de partida. Índice vacío; sin staging, commit, push o cambios de rama. Se preservan cuatro modificaciones frontend ajenas, 36 archivos históricos y evidencias privadas. El manifiesto de inicio permite comprobar los archivos preexistentes excluyendo únicamente las dos fuentes de dominio modificadas deliberadamente.

Comprobación de conservación: **675 archivos preexistentes**, de los cuales **673 mantienen sus bytes** fuera de las dos fuentes modificadas. El wrapper legacy, el adaptador estructural, el refresco de warnings y la función de poda residual conservan sus AST; las modificaciones del núcleo están condicionadas al contexto privado nuevo. Los diagnósticos protegidos se verifican además byte a byte en los cinco replays.

## 20. Dictamen de cierre

El 6.4 queda técnicamente cerrado dentro del alcance experimental autorizado: fijos, ocupación, fronteras y una pasada de reparación en el núcleo existente, contratos de cobertura, oráculos pequeños sin falsos descartes, 2.159 pruebas superadas y cinco replays íntegros. No implica activación global ni aceptación de un plan. Hay mejoras sintéticas demostradas y ocho propuestas privadas con mejor score en las capturas, manteniendo explícito que los cinco horizontes completos no se certifican por sus extremos desconocidos. No se exige una mejora artificial ni se oculta esa limitación.

## 21. Siguiente subbloque exacto

**6.5 — Validación del calendario y entrega a 7/8**: auditores/suites reutilizables para certificar alcance, completitud y estado de búsqueda, conservar reconciliación actual y documentar rendimiento/fronteras/fallbacks. No crear el evaluador completo del producto ni activar la arquitectura. Los bloques 7 y 8 conservan evaluación unificada y comparación/activación global respectivamente. No se implementa 6.5 en esta entrega.
