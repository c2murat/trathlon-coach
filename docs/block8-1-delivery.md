# Bloque 8.1 — Full-Horizon Offline Comparison

## 1. Alcance original recuperado

Fuente normativa: `coherent-weekly-planning-engine-design.md`, sección M: bloque 8, **Comparación de horizonte**, «Shadow del plan completo y diff por fase/semana; activar por versión/flag solo tras revisión». Salida original: invariantes completos, costes de búsqueda aceptables y efectos de cada política separados. Se contrastan preparación del 8, cierre/documentación 7.5 y consolidación, diseño/cierre del 6 y cierre 4B. Este incremento implementa únicamente la comparación offline; no autoriza una activación ni añade un planificador/evaluador de dominio.

## 2. Inventario de rutas

| Ruta/componente | Estado real y punto de entrada | Autoridad y límites |
|---|---|---|
| Preview efectivo | `planning_preview.planning_outputs` → `build_session_plan_with_intent(..., coherent_volume=True)` | Ruta actual: contexto/temporada/presupuesto, contenido, distribución, adaptación numérica existente y artefacto. No se modifica |
| Legacy / target NULL | Adaptación observacional del calendario legado; construcción final por builder cuando no hay estructura explícita | NULL no significa target seis ni frecuencia incumplida por definición |
| Weekly/Session Intent | Implementados y utilizados como autoridad estructural para target explícito; adaptación legacy para NULL | Seis entrenamientos TOTAL, incluida fuerza; competición aparte, consume capacidad |
| Volume Intent | Ruta coherent_volume ya usada para resistencia; trazas/proyección existentes | No hay un envelope top-down independiente universal de minutos; unknown no se completa con el resultado |
| Strength Intent / contenido | Catálogo/builder vigentes; descripción estructural y timing shadow | La duración efectiva sigue legacy |
| Distribución efectiva | `distribute_week` / kernel existente, sin observador de evolución | Devuelve la referencia; compatibilidad/capacidad/reglas actuales |
| Semillas/poda | Segundo kernel mediante captura explícita de evolución | Experimental; `distribute_week` conserva su resultado de referencia, no selecciona el candidato observado |
| Coordinación/reparación | Captura de horizonte y `coordinate_week` | Barrido acotado, fijos/fronteras; candidato privado y aceptación de scope, no activación |
| Validación de candidatos | Validador 6.5 y captura explícita | Integridad, hard, cobertura, score y fallback propios; aptitud para revisión no es plan completo elegible |
| Evaluación/intención/carga/avisos 7.1–7.4 | Consumidores puros, exclusivamente shadow | Ningún consumidor productivo; no se llama a calculadores para generar avisos |
| Strength Timing | Infraestructura 4B exclusivamente shadow, no elegible en las capturas | 468 partial, cero elegibles/activaciones; no se usa el subtotal como duración o carga |

La captura de diagnóstico de búsqueda 6.2 que ya existe en preview no activa semillas, coordinación o selección global. Las funciones de construcción también admiten rutas explícitas/coherent_volume desactivado; comparar ese cambio de política con coherent_volume activado exige su propia equivalencia. Este informe no declara mejores a los escenarios target6 frente a NULL: sus preferencias son distintas.

## 3. Metodología comparativa

El auditor nuevo `backend/scripts/audit_full_horizon.py` envuelve el replay integrado 7.5, conservando los workers 6/7 y sus resultados. Captura referencia, todas las propuestas, calendario retenido, contexto/configuración y traza del horizonte completo. Selecciona exclusivamente el contexto final del artefacto tras adaptaciones ya existentes; no mezcla pasadas de contextos diferentes.

La referencia se exige idéntica a las semanas del artefacto. Atleta/contexto, objetivos mediante sus asociaciones, rango, disponibilidad, preferencias, rendimiento, historia y política son los del mismo snapshot; cada validación debe enlazar los fingerprints exactos de sus semanas. Se rechazan scope ajeno, recibo obsoleto, longitud/endpoints incorrectos, huecos/solapamientos o cambios de contenido/fijos. No hay matching nuevo por deporte/minutos o fechas aproximadas.

Se comparan fechas ligadas a las referencias de ocurrencia existentes del 6.4, no posiciones de una lista ordenada por fecha: dos entrenamientos pueden intercambiar días sin cambiar el vector ordenado de fechas. Una prueba metamórfica protege este caso. Se distinguen cambios reales de asignación de simples diferencias representacionales. No se alteró una regla productiva para corregir ese detalle del comparador nuevo.

Los datos históricos y planning_date permanecen congelados. Las semanas adyacentes futuras son prescripciones prospectivas conocidas en el mismo plan, no actividades observadas futuras. No se introducen observaciones posteriores, entrenamiento realizado, nuevos objetivos o semanas exteriores vacías.

## 4. Escenarios

Cinco escenarios protegidos, comparados individualmente con sus mismas entradas: current-null (47 semanas), current-target6 (47), reference-target6 (49), reference-race-cap (49) y double-target6 (47). Total: 239 vistas efectivas y ocho propuestas cambiadas previamente evaluadas; 1.390 construidas/1.389 asignadas, una natación construida/no asignada. No son deportistas independientes ni sesiones físicas para sumar entre escenarios solapados.

Se añaden seis fixtures sintéticos de horizonte corto completo para triatlón, duatlón, acuatlón, carrera, ciclismo y natación. Derivan del fixture multideporte consolidado con referencias válidas y el catálogo actual, conservando iguales entradas entre captura desactivada/activada dentro de cada modalidad. No se comparan modalidades diferentes como si fueran tratamientos equivalentes. Su alcance no cubre todas las distancias, niveles, historias o calendarios de cada formato.

## 5. Comparación de horizontes completos

Cada propuesta se compara en el marco del horizonte propuesto completo, reutilizando validaciones 6.5 ya calculadas, no sumando scores de marcos incompatibles o eligiendo semanas de manera independiente. El baseline efectivo y sus fingerprints se protegen. Se verifica además una generación sin captura experimental sobre el mismo contexto final: plan y todos sus drafts deben coincidir con la referencia; se reconstruye contenido únicamente para esa comprobación de reproducibilidad, sin recalcular la carga ya disponible.

La suma de scores no se inventa como nuevo score global. El informe conserva por semana términos/ties, mejor/igual/peor y horizonte listo o no para revisión acotada. Las cinco mejoras y tres empeoramientos se interpretan con sus vecinos, no como mejora fisiológica neta.

| Escenario | Semanas | Igual | Mejor score | Peor score | Semanas con fechas de sesión cambiadas | Horizonte apto |
|---|---:|---:|---:|---:|---:|---|
| current-null | 47 | 45 | 2 | 0 | 2 | No |
| current-target6 | 47 | 45 | 1 | 1 | 2 | No |
| reference-target6 | 49 | 48 | 1 | 0 | 1 | No |
| reference-race-cap | 49 | 48 | 1 | 0 | 1 | No |
| double-target6 | 47 | 45 | 0 | 2 | 2 | No |
| Total de vistas | **239** | **231** | **5** | **3** | **8** | **0** |

En estas capturas no se detecta eliminación de un conflicto hard efectivo por las ocho propuestas: su beneficio/daño reside en costes existentes de colocación. Los casos sintéticos sí muestran mejoras de regla comprobadas (sección 20). No hay diferencias meramente representacionales detectadas en la cohorte protegida. Los cinco calendarios retenidos y los planes generados sin captura coinciden con la referencia.

## 6. Diferencias por fase

Se agrupa por `WeeklyTrainingBudget.dominant_phase` y se conserva `phase_exposure` para semanas mixtas. Solo se usan PREPARATION, BASE, BUILD, SPECIFIC, MAINTENANCE, TAPER, COMPETITION y RECOVERY si están efectivamente presentes; no se fabrican fases ausentes. Descarga se identifica por el ajuste DELOAD vigente, no por una nueva regla porcentual.

La matriz por fase contiene semanas, descargas, comparaciones/cambios, frecuencia por disciplina, minutos prescritos y conteos de claves, prioritarias, largos, recuperación, fuerza, competición y dobles, por referencia/propuesta. `phase_load_projection` suma presupuestos/asignación y estimaciones de referencia completas de semanas disjuntas; la estimación de propuesta permanece desconocida. Los objetivos/asociaciones permanecen vinculados en la matriz semanal. No se reparten artificialmente cargas de una semana mixta entre sus fases.

| Fase dominante | Semanas protegidas | Días de exposición a esa fase, incluidos mixtos |
|---|---:|---:|
| BASE | 199 | 1.383 |
| BUILD | 20 | 140 |
| MAINTENANCE | 5 | 30 |
| SPECIFIC | 5 | 40 |
| TAPER | 10 | 70 |
| COMPETITION | 0 | 5 |

Son vistas solapadas, no días de atletas independientes. Hay cinco marcadores de competición aunque ninguna semana tenga dominante COMPETITION. No aparecen PREPARATION o RECOVERY en los horizontes protegidos; cada fixture multideporte añade dos semanas dominantes RECOVERY y usa las demás denominaciones existentes. Se conservan 11 semanas con ajuste DELOAD por escenario protegido (55 vistas), sin progresión nueva. Frecuencias, minutos nominales y carga asignada por fase son iguales entre referencia/propuesta: solo cambia colocación diaria. Las estimaciones de referencia conservan calidad LOW; las de candidatos no se heredan.

Los valores detallados de carga/minutos por fase y cada escenario están en los JSON privados, no se incorporan datos personales al repositorio. La coincidencia de asignación no significa coincidencia con el presupuesto o equivalencia fisiológica.

## 7. Diferencias por semana

Por semana se conservan ordinal, fase/exposición, descarga, objetivos asociados, disciplinas/roles, minutos totales/por deporte, carga asignada, largos/claves/prioritarias/recuperación/fuerza, competición/fijos, días y dobles. Por día: roles, disciplinas, minutos conocidos, completitud, disponibilidad, capacidad existente, compatibilidad, claves y preferencia de día libre. No se deduce duración desconocida como cero.

La proyección referencia enlaza las cantidades 7.1, comparaciones/satisfacción y unassigned 7.2, medidas/comparaciones/residuos 7.3 y códigos/limitaciones 7.4 ya calculados. Mantiene sus fuentes/identidades. La propuesta tiene sus prescripciones de calendario y las ocho evaluaciones propias disponibles; no recibe construcción, carga estimada o warnings del efectivo. Las semanas sin modificación no se convierten artificialmente en nuevos candidatos evaluados.

## 8. Validación multideporte

Los seis horizontes sintéticos incluyen el objetivo/segmentos correctos, fuerza existente, capacidad y referencias válidas para construir. La observación experimental debe conservar idénticos los artefactos efectivos frente a captura desactivada. El comparador conserva sesiones/roles/objetivos/fijos y no añade una política de especificidad por categoría. La evidencia de cada modo se registra separadamente, incluida cualquier propuesta peor o no apta.

Las modalidades de los escenarios protegidos no se extrapolan a toda la aplicación. Los fixtures cortos justifican soporte de integración y reglas actuales, no preparación competitiva óptima. Distancias/atletas adicionales y validación práctica con entrenador siguen pendientes donde falte evidencia.

| Fixture | Semanas | Igual | Mejor score | Peor score | Semanas con cambios | Efectivo idéntico |
|---|---:|---:|---:|---:|---:|---|
| Triatlón | 7 | 4 | 3 | 0 | 3 | Sí |
| Duatlón | 7 | 4 | 3 | 0 | 3 | Sí |
| Acuatlón | 7 | 3 | 4 | 0 | 4 | Sí |
| Carrera | 7 | 2 | 4 | 1 | 5 | Sí |
| Ciclismo | 7 | 4 | 3 | 0 | 3 | Sí |
| Natación | 7 | 1 | 6 | 0 | 6 | Sí |

Los seis horizontes completos conservan cero conflictos hard comprobados antes/después, pero ninguno resulta listo como horizonte completo por su cobertura. En total son 42 semanas sintéticas adicionales, separadas de las 239 protegidas. La recuperación añade 12 semanas dominantes RECOVERY en esta batería. Las pasadas sin captura tardaron entre 1,53–1,78 s y las observadas entre 3,95–5,84 s: una llamada por modo, orden fijo, sin estadística de rendimiento o promesa de latencia.

## 9. Dobles sesiones y bricks

Se reutilizan `daily_capacity`, `pair_cost` y los hard actuales. Natación/fuerza y bici/carrera son sesiones distintas y se admiten donde las reglas/objetivos lo permiten; acuatlón conserva swim/run si procede. Suma de minutos, máximo diario/global, disponibilidad y claves no se cambian. Las dobles solo aparecen por la colocación vigente, no como una obligación añadida.

No existe SessionType combinado brick en este dominio. El contador explícito es cero por ese alcance, no por haber inspeccionado y descartado una fisiología de transición. Dos sesiones bici/run coincidentes no se renombran brick. Las pruebas nuevas verifican dos ocurrencias, 60 minutos nominales y compatibilidad en tres modalidades; las suites existentes cubren capacidad insuficiente, máximo uno, separación de claves y preservar día libre.

Días con dobles en los horizontes protegidos, referencia/propuesta: current-null 0/0; current-target6 3/4; reference-target6 3/4; reference-race-cap 2/3; double-target6 49/49. Son conteos de días por vista, no sesiones nuevas. Aumentar una doble en una propuesta no basta para recomendarla; los ocho candidatos siguen sin elegibilidad global.

## 10. Evaluación de candidatos

Las ocho propuestas protegidas conservan integridad, objetivos, multiconjunto de prescripciones, anclas de contenido y fijos mediante el validador actual. Se reutilizan sus scores y cobertura del horizonte común. Mejor score, mejora de una regla verificable, igualdad, empeoramiento, falta de datos y no elegibilidad son dimensiones distintas.

El campo `rule_backed_benefit` es conservador: eliminación comprobada de conflictos hard existentes sin introducir otros; los términos blandos se muestran sin llamarlos calidad fisiológica. Un score lexicográficamente mejor puede empeorar términos de menor precedencia. No se elimina información para fabricar una mejora. Las propuestas permanecen privadas y sin activación.

## 11. Cobertura y linajes

`generated_boundaries` reutiliza las semanas del mismo horizonte para fronteras interiores. `coverage` de 6.5 distingue KNOWN_SESSIONS, KNOWN_EMPTY, PARTIAL y UNKNOWN y su suficiencia para reglas concretas. Ausencia de actividades importadas no es descanso. No se declaran conocidas semanas posteriores o anteriores al plan por falta de datos.

La información interior ya era utilizada por 6.5; reunir el horizonte no convierte por sí solo las fronteras exteriores insuficientes en completas. La historia agregada del contexto no aporta una agenda diaria exterior íntegra. Las ocho propuestas conservan 44 linajes UNKNOWN: los checks de igualdad del builder de 6.5 no son un inventario inmutable de construcción de candidato con intent/resultado vinculados. No se promueven esos booleanos ni los workouts efectivos a evidencia nueva de construcción. Recuperar tal evidencia requeriría su propio recibo válido, no una copia del baseline.

Resultado: 463 snapshots interiores KNOWN_SESSIONS y cinco PARTIAL (la frontera derecha de la penúltima semana, porque la semana final no cubre los siete días pedidos). Las diez fronteras exteriores son UNKNOWN. No aparece KNOWN_EMPTY en esta cohorte; su semántica se cubre en los tests/sintéticos existentes, sin fabricar vacío real. Se mantienen 88 semanas aptas para revisión acotada 6.5, cero horizontes completos aptos y las ocho propuestas cambiadas con fallback. La cobertura interior ya disponible no resuelve los límites exteriores que aún importan.

## 12. Reconciliación de intención

Se reutilizan íntegramente 7.1/7.2. Previsto, construido, asignado, no construido, no asignado, adicional, ambiguo y unknown permanecen separados. Una frecuencia global coincidente no oculta diferencias por disciplina; un motivo HARD_CAP_PROVEN prueba que no cabe añadir una sesión sin sustituir otra en esa semana, no inviabilidad global.

La natación no asignada conserva intención/draft, motivo de ocupación incluyendo competición, recibo de carga ya obtenido y un único SESSION_UNASSIGNED con referencias originales. No se compensa, elimina, sustituye o coloca de nuevo. Los candidatos no heredan satisfacción prescriptiva del efectivo. No hay otro evaluador global ni nuevos cálculos para producir avisos.

## 13. Reconciliación de carga

Se reutilizan PrescribedLoad y 7.3, distinguiendo presupuesto, targets, asignación, estimación, construidas y construidas/no asignadas. Las referencias tienen cobertura COMPLETE pero calidad LOW en estas capturas; las magnitudes no son medición fisiológica. Los intervalos/métodos y residuos se conservan, sin nuevo midpoint, conversión, tolerancia, compensación o ajuste para cerrar el presupuesto.

La propuesta permite conocer carga objetivo asignada y duración nominal de sus propias prescripciones; eso no demuestra la carga estimada de un workout candidato. Esta última sigue desconocida donde falta recibo. Las 7.170 comparaciones completas y 5.975 residuos cero efectivos previos no se reinterpretan como éxito deportivo; los candidatos conservan 80 comparaciones completas, 160 no disponibles y 120 relaciones desconocidas. El residuo cero acredita aritmética, no causalidad de la natación sobre toda la diferencia semanal.

## 14. Matriz de invariantes

| Invariante existente | Evidencia y comprobación | Tipo / límite |
|---|---|---|
| Atleta/contexto/objetivos | Contexto final del frame = artefacto; validación enlaza atleta/contexto/semana/fingerprints; asociaciones en contenido | Obligatorio; hash vincula snapshot, no autenticidad empírica externa |
| Horizonte íntegro | Misma lista/rangos, endpoints, sin huecos o solapamientos, todas las semanas incluidas | Obligatorio; escenarios diferentes no se mezclan |
| Identidad y no duplicación | Referencias de ocurrencia 6.4 y multiconjunto de contenido; linajes 7.1/7.2 preservados | Obligatorio dentro del binding soportado; no UUID persistente universal inventado |
| Fijos/workouts/intención | `validate_candidate_identity`, fijos inmutables, ancla existente, checks de contenido previos y reproducción de drafts | Obligatorio; candidato sin inventario sigue UNKNOWN |
| Disponibilidad/capacidad/compatibilidad | `checked_conflicts` y validación 6.5 con fronteras propias, límites globales/slot, minutos, competición y claves | Hard actuales; no pueden compensarse con score |
| Frecuencia | Cantidades/partición y comparaciones 7; seis total incluida fuerza, competición consume capacidad | Intención explícita y cap diferenciados; perder una colocación no se llama éxito |
| Duración/volumen/carga | Prescripciones conocidas, unknown explícito, unidades/métodos/coverage y residuos existentes | Sin convertir estimaciones en observación o subtotal en total |
| Cobertura | Interior generado conocido, límites exteriores y suficiencia de cada regla | Unknown no es descanso ni prueba de cumplimiento |
| Referencia/fallback/guard | Identidad byte a byte; candidatos privados; consumidor productivo ausente | Obligatorio; no aceptación o persistencia real |
| Determinismo/aislamiento | Pruebas heredadas y nuevas, replays/probes 7.5, restauración de hooks/contextos | El tiempo/RSS del auditor no integra fingerprints ni decisiones |
| Preferencias | Días libres, largos y costes existentes del score, con términos/ties visibles | Blandas; no nuevos hard, fisiología o excepciones brick |

Los checks valen para las reglas y entradas declaradas. Un alcance no evaluable no pasa como invariante deportivo satisfecho. Los tests existentes cubren escenarios negativos de hard, snapshots ajenos, contenido/fijos alterados, búsqueda limitada y reparación fallida. No se crean restricciones deportivas adicionales.

## 15. Costes de ejecución

Se registran por separado generación instrumentada inclusiva, kernel de distribución de referencia, kernel de semillas/poda, kernel de coordinación, coordinación/reparación, validación de candidato y cada etapa 7.1–7.4. Un stack de temporizadores registra valores inclusivos y exclusivos: no se suman inclusivos anidados como si fueran costes disjuntos. El worker integral incluye además lectura/validación/serialización, captura y comprobaciones del auditor.

Se mide otra generación del contexto final sin captura experimental: plan + drafts reproducidos, sin nueva estimación de carga. Es una pasada de generación final, no el servicio completo de preview con IO/adaptaciones/aceptación. La generación instrumentada puede incluir más de una pasada de adaptación existente; no se calcula un ratio artificial frente a una sola pasada final.

Los snapshots por escenario usan procesos separados. Se documentan versión Python/plataforma/arquitectura, número de llamadas, mediana, p95 descriptivo solo con al menos 20 observaciones, primer registro y tiempo agregado. Las semanas/sesiones son heterogéneas; sus percentiles no son inferencia estadística o benchmark de cargas idénticas. La primera llamada registrada se diferencia de la reproducción posterior caliente; no se certifica frío de sistema operativo, importaciones o caché de disco. Las pruebas concurrentes comparten CPU.

Medición observada: Windows AMD64, Python 3.13.14; cinco subprocesses, con regresión concurrente. Tiempos en segundos:

| Etapa | Llamadas | Total inclusivo | Total exclusivo | Mediana por llamada | p95 descriptivo |
|---|---:|---:|---:|---:|---:|
| Kernel referencia | 239 | 44,69 | 44,69 | 0,24533 | 0,29458 |
| Kernel semillas/poda | 239 | 50,16 | 50,16 | 0,27161 | 0,33254 |
| Kernel coordinación | 239 | 60,39 | 60,39 | 0,34052 | 0,41375 |
| Coordinación/reparación, incluyendo kernel | 239 | 61,20 | 0,82 | 0,34363 | 0,41731 |
| Validación de candidatos | 239 | 0,56 | 0,56 | 0,00220 | 0,00358 |
| Generación instrumentada | 5 | 185,03 | 28,42 | 49,23127 | No muestra suficiente |
| Unified Evaluation | 252 | 97,27 | 97,27 | 0,38465 | 0,50512 |
| Intent Outcome | 252 | 64,48 | 64,48 | 0,25891 | 0,35464 |
| Load Outcome | 252 | 60,96 | 60,96 | 0,24813 | 0,32984 |
| Unified Diagnostics | 252 | 100,22 | 100,22 | 0,39755 | 0,52008 |
| Generación final sin captura, plan + drafts | 5 | 43,05 | 43,05 | 12,02642 | No muestra suficiente |

Los 252 usos por etapa 7 incluyen 247 evaluaciones ordinarias y cinco repeticiones de validación; estas últimas no son evaluaciones nuevas. Los cuatro totales puros suman 322,93 s, incluidas las sondas. El worker integral suma 582,67 s con IO, comprobaciones, reproducción y serialización. La generación instrumentada mide el constructor con observadores y la reproducción sin captura incluye también finalizar drafts; el orden fijo/caliente y las diferencias de scope impiden un ratio causal simple o una equivalencia con la latencia del servicio.

La coordinación final explora 1.976.644 estados en conjunto; hay 1.060 eventos de corte, en 144 intentos semanales limitados (no 1.060 semanas). Se aceptan 224 resultados scoped, sin alterar los calendarios retenidos: no equivalen a 224 mejoras o candidatos productivamente aptos. Los costes de retención y hashing de fuentes completas requieren validación en el punto real de integración. No se declara cumplido un presupuesto operativo no acordado.

Nodos, semillas/poda, propuestas, reparaciones y cortes se conservan desde las trazas existentes; no se vuelve a buscar para generar avisos. Las sondas de reproducibilidad 7.5 se identifican como llamadas adicionales de validación. No hay un SLA previo aprobado; los datos permiten revisar presupuesto operativo posterior, no declararlo superado por un umbral inventado. No se implementan optimizaciones especulativas.

## 16. Consumo de memoria

En Windows se usa GetProcessMemoryInfo sobre el proceso propio, sin dependencias externas: working set antes/después de etapas y máximo de vida del worker. Los deltas incluyen retención del allocator, GC y efectos del conjunto de capturas; pueden ser negativos y no son el máximo transitorio de una función. Los picos del proceso no se suman entre subprocesses como memoria simultánea de producción.

La referencia de RSS se toma tras importar módulos, no es una medición de coste total de arranque. El worker conserva snapshots/resultados de auditoría que una futura integración no necesariamente retendría. El pico incluye Python/nativo, pero no memoria del servidor PostgreSQL u otros procesos. No se atribuye el crecimiento completo a una etapa por diferencia de dos puntos. Si la API no está disponible se registra ausencia, nunca cero supuesto.

| Escenario | Working set inicial MiB | Final MiB | Pico del proceso MiB |
|---|---:|---:|---:|
| current-null | 41,55 | 122,98 | 133,03 |
| current-target6 | 39,93 | 141,77 | 159,30 |
| reference-target6 | 39,95 | 143,25 | 161,56 |
| reference-race-cap | 39,75 | 143,55 | 164,42 |
| double-target6 | 39,88 | 140,80 | 160,97 |

Son picos medidos de procesos de auditoría, no estimaciones de memoria del evaluador aislado en producción. El crecimiento retenido observado requiere revisar qué fuentes/salidas retener y cuánto tiempo en una integración real. La instrumentación y el replay completos no deben trasladarse como tales al camino síncrono. No se modifica la gestión de memoria en este incremento.

## 17. Fallback

La ruta efectiva sigue devolviendo referencia aunque se capture evolución/semillas. La coordinación devuelve un candidato privado y `repair_accepted`, no un plan públicamente seleccionado. El barrido retiene internamente referencia cuando no acepta un scope; 6.5 informa `fallback_required` para contexto, hard, integridad, límite/no testigo o score peor. Esas señales no constituyen una nueva política productiva implementada.

En los cinco escenarios se comprueba que la lista retenida permanece igual a la referencia y que el horizonte completo no está aceptado. El baseline sin captura debe reproducir plan y drafts; todos los artefactos públicos permanecen protegidos. Los cuatro oráculos sintéticos existentes contrastan fijos, separación blanda, caso sin diferencias y capacidad insuficiente. Las suites vigentes protegen identidad inconsistente, reparación inválida, búsqueda limitada e información ausente. No se afirma que un candidato rechazado por cada causa haya ocurrido en esta cohorte si solo existe cobertura de test negativo.

## 18. Estado real del rollback

Existe aislamiento experimental por context managers, restauración de hooks en finally, referencia efectiva conservada y recuperación local Git/bundle del desarrollo previo. Esto permite retirar la instrumentación offline sin modificar planes. No equivale a rollback productivo del nuevo motor: no existe aquí una versión/flag activa, un selector global habilitado o una migración de planes a revertir.

Recuperación mediante versión/flag de un despliegue futuro, rollout por cohortes, reversión de selección y tratamiento de planes persistidos siguen como requisitos, no capacidades implementadas. No se crean flags, no se cambian planes activos y no se ejecuta una aceptación real para simular rollback. Antes de activar un selector deberá ensayarse su retorno al resultado anterior en entorno aislado con la misma identidad y contrato público.

## 19. Matriz de elegibilidad por componente

Costes: G = generación final de plan/contenido sin captura (incluye varios componentes, no se atribuye un tiempo aislado inventado); S = kernels y traza; C = coordinación/reparación; V = validador; U/I/L/D = etapas 7.1/7.2/7.3/7.4. Todos los componentes se someten a los invariantes de la sección 14 pertinentes. Efectivo significa autoridad vigente, no autorización nueva de este informe.

| Componente / estado | Evidencia y beneficio verificable | Cobertura y riesgos | Coste / dependencias / fallback | Integración independiente y recomendación |
|---|---|---|---|---|
| Weekly Intent — ya efectivo para explícito | Conteo TOTAL y razones, 239 vistas/fixtures; NULL observacional | Volumen independiente no universal, contexto válido necesario | G; presupuesto/reglas actuales; NULL legacy | Compatible con ruta actual; conservar autoridad, no reactivarla como novedad |
| Session Intent — ya efectivo para explícito | Roles, prioridad, ordinal y anclas; contenido se conserva | Vínculos repetidos/ambiguos no se certifican | G; Weekly Intent/builder; sin sustitución automática | Mantener ruta existente; bindings adicionales solo con evidencia |
| Volume Intent — efectivo en coherent_volume de resistencia | Duraciones prescriptivas y trazas existentes | No inventa envelope top-down; no tiempo de fuerza independiente | G; reglas/historia/caps; NULL legado | Independiente del tiempo de fuerza; conservar límites de autoridad |
| Frecuencias — ya efectivas | Target seis incluye fuerza; pérdida por cap identificada | Competición/capacidad y cambios de fase declarados | G/S; preferencias/objetivo; motivo explícito | Conservar sin rebajar target para silenciar avisos |
| Dobles — ya efectivas cuando se permiten | Parejas compatibles, capacidad y días libres en tests/escenario propio | No brick, no dos claves coincidentes, no obligación | S/G; slots/pair_cost; referencia sin doble si no aporta | No necesitan activar calendario global ni fuerza temporal |
| Calendario global — no elegible con esta evidencia | Cinco mejores/tres peores en marco común, fijos preservados | Exterior insuficiente, candidatos sin construcción propia suficiente | S/C/V; misma intención/contenido; referencia conservada | Mantener shadow; no seleccionar por score/menos avisos |
| Semillas y poda — necesita validación adicional | Testigos/prunes/nodos y oráculos acotados, sin cambiar efectivo | Modelo acotado y límites; sin prueba universal de óptimo | S; kernel/reglas; baseline devuelto | Política separable de coordinación, pero requiere revisión y rollout propio |
| Coordinación — necesita validación adicional | Fronteras interiores y fijos; beneficios sintéticos verificables | Exterior desconocido no se completa | C/S; snapshots; retención acotada | Mantener experimental hasta elegibilidad del horizonte necesario |
| Reparación — shadow / no elegible globalmente | Barrido acotado y estados explícitos, caso negativo de capacidad | Reparación local válida no certifica el conjunto | C/S/V; reglas y fijos; aceptación scoped o referencia | No habilitar una reparación productiva sin fallback/rollback probado |
| Validación de candidatos — preparado para estudiar integración observacional | Integridad/hard/cobertura/mismo frame, detecta empeoramientos | Readiness 6.5 no completa intención/carga | V; datos propios 6/7; rechazo explícito | Puede validar sin seleccionar; no es autorización de candidato |
| Unified Evaluation — preparado para estudiar integración observacional | Snapshots/identidad y desconocidos, 239 + ocho | Coste de hashing/retención; productor confiable | U; captura válida; fallo no debe cambiar referencia | Independiente de calendario/fuerza; medir latencia/memoria en punto real |
| Intent Outcome — preparado para estudiar integración observacional | Intención/final y motivos, sin rematching nuevo | Satisfacción prescriptiva no actividad completada | I; U + fuentes; unknown conservado | Puede incorporarse a observación, no selección automática |
| Load Outcome — preparado para estudiar integración observacional | Particiones disjuntas, cobertura y residuos | LOW y métodos no equivalen a confianza bloqueante | L; U/I + estimaciones existentes; sin compensación | Independiente de cambios en guard; no nuevos gates |
| Unified Diagnostics — necesita revisión de presentación | Un único aviso principal y deduplicación con fuentes | Muchos registros son internos; gravedad solo original | D; U/I/L + fuentes; warnings públicos actuales intactos | Auditoría reutilizable; exposición/sustitución pública requiere diseño propio |
| Strength Timing — no elegible, exclusivamente shadow | Infraestructura y 468 partial | Datos temporales independientes insuficientes | Policy 4B; datos/revisión de intervalos; legacy | No activar; su carencia no bloquea observación, frecuencia o dobles con legacy |

Las recomendaciones son decisiones de preparación por componente, no autorizaciones de activación. No todos deben avanzar juntos. No se llama apto a un candidato por tener mejor score o menos diagnósticos; tampoco se bloquean mejoras observacionales independientes por falta de tiempo de fuerza.

## 20. Ejemplos prácticos

El detalle privado permite seleccionar por ordinal/fase una semana EQUAL, una BETTER, una WORSE, cobertura insuficiente, competición y dobles. Los calendarios diarios muestran roles/deportes y minutos/capacidad; no se publican IDs, fechas, localizaciones o historia personal. Si una modalidad/caso no contiene una mejora de regla comprobada, se informa esa ausencia.

Los cuatro ejemplos sintéticos existentes añaden evidencia concreta: coordinación conserva un fijo y elimina TRAINING_SLOT_UNAVAILABLE; otro caso elimina un conflicto blando de separación entre claves; all_flexible conserva validez; insufficient_capacity no acepta reparación. Ninguno prueba preparación óptima de una temporada real.

Ejemplos protegidos anonimizados (ordinal local, sin fechas/IDs):

- **Sin diferencias:** current-target6, semana 1 BASE: martes fuerza, miércoles bici tempo, jueves técnica de natación, viernes carrera larga, sábado fuerza y domingo bici larga. Seis sesiones, lunes libre, sin doble y mismo contenido/score en ambas proyecciones.
- **Mejor score con concesión:** current-null, semana 46 TAPER. Referencia: martes fuerza, miércoles bici endurance, sábado natación, domingo carrera fácil. Propuesta: martes bici, miércoles natación, jueves fuerza, viernes carrera. `same_type_spacing` baja 24→8, pero `concentration` empeora 276→293; gana la precedencia lexicográfica existente. No prueba mejora fisiológica y mantiene cobertura insuficiente/fallback.
- **Peor:** current-target6, semana 47 TAPER. Martes bici recovery+carrera fácil, miércoles fuerza+natación, jueves bici endurance+carrera recovery; competición fija el sábado. La propuesta intercambia las parejas de martes/jueves: mismos seis entrenamientos y tres dobles, pero `same_type_spacing` sube 4→11 en el horizonte común. No se acepta por parecer una semana aislada mejor.
- **Información insuficiente:** current-null, semana 1 BASE, score igual y cinco entrenamientos legacy; el límite anterior permanece UNKNOWN. NULL no es un target seis incumplido y se conserva la falta de partición unplaced.
- **Competición:** current-null, semana 47 TAPER, cuatro entrenamientos más marcador fijo de competición. El candidato conserva evento y contenido; mejorar costes no completa el exterior.
- **Dobles:** double-target6 mantiene 49 días con doble en su horizonte y seis entrenamientos totales donde la intención lo prescribe. También el ejemplo anterior muestra bici/run y swim/fuerza como sesiones separadas; no se crean bricks ni sesiones extra.

## 21. Resultados de pruebas

13 pruebas nuevas, sin mínimo artificial: horizonte/fases completo y determinista, integridad de entradas, cambio real de fechas ligado a sesión aunque la lista siga ordenada, contexto/atleta ajeno, horizonte truncado, recibos obsoletos/ajenos, contenido cambiado, frontera exterior desconocida, tres pares multideporte como sesiones distintas, duración desconocida y percentiles sin falsa muestra suficiente, y ausencia de importación productiva.

La validación final de la copia exacta incluye backend completo (referencia 2.339 + 13), 345 dirigidas + 13 nuevas, cinco replays, seis horizontes sintéticos, cuatro oráculos comparativos existentes, mediciones, compileall y diff-check. Las ejecuciones preparatorias y el ajuste del comparador no sustituyen los resultados finales. No se modifican tests anteriores o sus listas de consumidores.

Resultados finales sobre copia aislada de HEAD más los dos archivos Python definitivos:

- Backend: **2.352 passed, 8 warnings, 400,91 s**: 2.339 anteriores + 13 nuevas. Sin fallos, skips o casos desactivados.
- Dirigidas: **358 passed, 1 warning, 70,14 s**: 345 anteriores + 13 nuevas.
- Cinco horizontes protegidos (239 semanas), seis sintéticos (42 semanas), cuatro oráculos comparativos y probes/determinismo correctos.
- Mediciones de tiempo/RSS disponibles; compileall, UTF-8/whitespace, privacidad, aislamiento y diff-check verificados al cierre.

Los warnings son los existentes de dependencias, serialización y fixtures. La configuración privada temporal PostgreSQL se retira al terminar. Frontend/build no se repiten porque no cambian API pública, schemas, dependencias o interfaz; se conserva la referencia consolidada 390 y build correcto. Los cuatro cambios frontend ajenos permanecen fuera del alcance. Las ejecuciones preparatorias se conservan aparte; el resultado final corresponde a los bytes definitivos, con la prueba de intercambio de días y agregación de fases.

## 22. Identidad de artefactos protegidos

La comprobación repite los 70 pares protegidos de los cinco escenarios: artefactos públicos completos (incluidos workouts, calendarios, fingerprints y warnings), diagnósticos del calendario 6, informes temporales/elegibilidad, 7.1, 7.2, 7.3/recibos y 7.4. Los resultados nuevos usan prefijo block8-1 dentro de la copia privada; no se sobrescriben las capturas fuente.

Un manifiesto previo protege 2.378 archivos anteriores, incluidas fuentes consolidadas, cambios ajenos y evidencias privadas. Se comprueba identidad del código Python entregado con la copia final, HEAD/rama/índice, whitespace/UTF-8, privacidad y ausencia de consumidores productivos. La medición de tiempo/RSS no se incorpora en ningún formato protegido.

Resultado final: **70 pares idénticos, 2.378 archivos previos sin cambios y cero regresiones de referencia**. El código Python coincide con los bytes de la copia final validada. Se mantienen 468 partial, cero elegibles/activaciones, duración legacy y el único aviso principal de natación; cero cálculos nuevos del generador de avisos. Evidencia privada de cierre: `backups/block8-1-validation/final-validation.json`.

Matrices privadas: `candidate3/informe/block8-1-comparison.json` (resumen de horizontes/fases/costes), `block8-1-*-horizon.json` (todas las semanas, distribución diaria, referencias 7 y medidas), y `block8-1-modalities.json` (seis fixtures). `--summarize` agrega vistas/medidas ya existentes sin relanzar el planificador o estimadores. Las salidas medidas no sustituyen ningún informe protegido.

## 23. Limitaciones

No hay medición fisiológica, nuevo objetivo de minutos, actividad observada ni calibración estadística de LOW. Las fronteras exteriores no se inventan; los linajes incompletos no se rescatan copiando el efectivo. Los estados de integridad/scoped review no son certificados deportivos o elegibilidad del plan completo.

Las seis modalidades cortas no representan todas las distancias/material/niveles/disponibilidades. Los cinco escenarios protegidos se solapan y cubren contextos concretos. Los tiempos se miden con otras validaciones concurrentes y memoria de auditoría retenida; no se promete una latencia productiva ni se decide un umbral arbitrario. La validación práctica con entrenador y datos autorizados representativos sigue siendo necesaria antes de publicar o aceptar planes.

## 24. Archivos modificados

Solo nuevos: `backend/scripts/audit_full_horizon.py`, `backend/tests/test_full_horizon_offline.py` y este documento. No se modifica dominio, API, schemas públicos, frontend, migraciones, reglas deportivas, políticas temporales, guard, tests anteriores, artefactos o fingerprints existentes. Copias/runners/mediciones y datos detallados permanecen privados en `backups/block8-1-validation/`.

## 25. Estado del repositorio

Rama sprint-0.8a-authentication; HEAD de partida a913c30e186f1ffc534757019588c4af299832ea. Índice vacío. Cuatro cambios frontend ajenos, 36 históricos y evidencias privadas preservados. Sin staging, commit, push o cambio de rama. Las pruebas backend usan PostgreSQL local verificado y bases desechables de fixtures; no datos reales, planes activos o aceptaciones reales.

## 26. Dictamen sobre preparación para integración

**8.1 queda cerrado en su alcance offline**, con comparación completa por fases/semanas, igualdad/mejora/empeoramiento, límites y mediciones verificables. No hay regresión de referencia o cambio productivo. Los componentes observacionales 7.1–7.3 y la validación pueden estudiarse de forma independiente, con un uso concreto y presupuesto operativo; los diagnósticos requieren revisión antes de exposición. Calendario/propuestas sin cobertura suficiente y Strength Timing permanecen sin elegibilidad para activación. No se exige que todos los componentes avancen ni se fabrica una mejora favorable.

## 27. Siguiente incremento mínimo recomendado

Tras revisar esta evidencia, estudiar una integración observacional acotada de evaluación/intención/carga en un punto de captura fiable, con presupuesto operativo acordado, retención de snapshots y ensayo de aislamiento de fallos. Puede hacerse sin activar calendario, fuerza o warnings públicos. Si el objetivo prioritario es seleccionar calendarios, antes hacen falta fuentes propias del candidato y cobertura exterior pertinente o un scope limitado explícitamente revisado, junto con fallback/rollback real y comparación práctica de alternativas.

No se propone otra cadena diagnóstica ni un nuevo planificador. La decisión siguiente debe elegir un uso concreto y validar su utilidad/coste antes de habilitar una versión/flag. No se implementa ese paso, selección productiva, publicación o aceptación en 8.1.
