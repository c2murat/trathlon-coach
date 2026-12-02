# Bloque 6.3B — Search Seeds and Safe Pruning

Nota de publicación: documento histórico de diseño/implementación, previo a la consolidación Git autorizada. Los estados de HEAD, índice y ausencia de commits descritos aquí corresponden a aquella entrega. Las evidencias locales mencionadas no se incorporan al repositorio; no contienen enlaces públicos a capturas privadas.

## 1. Alcance original recuperado

El diseño aprobado (`block6-implementation-design.md`, secciones 8 y 13) sitúa en 6.3 las semillas completas, MRV/identidades, poda admisible y score verificable, con comparación observacional antes de seleccionar otra salida. 6.3A aportó contexto, referencias y política de score nombrada. Esta entrega completa su evolución de semillas y poda dentro del distribuidor existente, sin activación productiva. La coordinación de fijos/fronteras sigue en 6.4; evaluación unificada/activación global, en 7/8.

Se revisaron diseño, entregas 6.2/6.3A, contexto, diagnósticos, distribuidor, aplicación, auditores, Weekly/Session Intent, disponibilidad/frecuencia, compatibilidad y pruebas. Referencia inicial: 2.086 pruebas backend. Se congelan las fuentes y hashes de archivos anteriores en `informe/block6-3b-baseline/`.

## 2. Semillas existentes

Existía una sola semilla: vector de fechas original si `feasible(original)` lo admitía. Una semilla original inválida dejaba al DFS sin testigo inicial. La representación asigna una fecha por índice de prescripción; no aporta horarios, IDs persistentes propios ni brick. MRV usa tamaño de dominio y desempate estable de entrada; en target explícito prioriza largos preferidos y claves. La prioridad deportiva ya está seleccionada aguas arriba; no se crea otra ponderación.

Dependencia de orden: índices y desempate por fechas de la tupla de entrada. El diseño admite IDs/ordinal estable; sin un binding persistente adicional en la prescripción no se inventa otro matching. Las sesiones del mismo rol siguen siendo distintas. Una permutación de entrada no se declara automáticamente equivalente.

## 3. Poda existente

Dominios: día disponible, exclusión de fijo/evento, duración individual, fuerza preevento y separación del mismo largo vecino. Ramas: máximo diario, suma de minutos y compatibilidad explícita. Estados parciales: vector asignado, profundidad/orden, contadores de sesiones/minutos y ocupantes por día. Score lexicográfico y desempate por fechas; límite 12.000 entradas DFS por llamada. El adaptador puede ejecutar intento completo y subconjunto, sin presupuesto semanal compartido.

El corte puede impedir encontrar una solución existente. Un greedy incompleto tampoco demuestra inviabilidad. El fallback conserva la entrada si no obtiene testigo; los unplaced y su clasificación permanecen bajo el adaptador actual. Datos unknown, bloqueo conservador de fijos, límites de representación y fronteras parciales se distinguen de restricciones reales y deportivas. No se corrigen esas carencias con una semilla.

## 4. Semillas introducidas

En modo experimental se proponen **cuatro** estrategias en total:

1. `original`: calendario original, conservado si es factible en el modelo.
2. `restricted_preferred`: construcción de una pasada en el MRV vigente, usando dominios y preferencias de fecha actuales.
3. `reverse_restricted`: orden inverso, alternativa acotada para evitar depender de una sola construcción greedy.
4. `compatible_double`: mismo MRV, ordenando opciones por descanso, largo preferido y ocupación compatible, para ofrecer una doble que preserve días libres.

Cada propuesta completa pasa por **el mismo `feasible`** del distribuidor antes de puntuarse. Una propuesta fallida se registra incompleta; no elimina ninguna rama DFS ni demuestra inviabilidad. La alternativa con doble no obliga a agrupar: solo puede mejorar la semilla incumbente por el score vigente. No crea una sesión ni modifica contenido, carga o minutos.

Identidad de semilla: vector completo de fechas vinculado a los índices de **esa misma entrada**. Solo se deduplican vectores idénticos, con referencia a la propuesta anterior. Cambiar la asignación de dos sesiones distintas conserva dos vectores aunque compartan rol. No se mezclan semillas de atletas, semanas o intentos.

## 5. Poda nueva y justificación

Se aplica tras admitir un estado DFS no terminal, antes de recorrer sus ramas:

| Motivo | Condición necesaria que falla |
|---|---|
| `EMPTY_RESIDUAL_DOMAIN` | Alguna pendiente no tiene fecha de su dominio que admita su sesión con los ocupantes actuales, capacidad/minutos conocidos y pareja aplicable |
| `INSUFFICIENT_RESIDUAL_SESSION_CAPACITY` | La suma de plazas residuales de la unión de fechas utilizables es menor que el número de pendientes |
| `INSUFFICIENT_RESIDUAL_MINUTES` | Con todas las duraciones movibles conocidas, los minutos pendientes exceden los minutos residuales de esa unión |

La unión sobreestima capacidad utilizable conjunta: por tanto, que no alcance es una condición necesaria suficiente para descartar **esa extensión**, no para certificar inviabilidad global. La compatibilidad entre pendientes puede restringir más, pero nunca se usa una estimación no demostrada para podar. Se conserva el primer motivo por estado; no se pretende sumar todas sus posibles causas.

## 6. Garantías de seguridad

Las asignaciones ya hechas no se deshacen dentro de una extensión del estado actual: plazas/minutos ocupados y parejas existentes no pueden mejorar al añadir sesiones. Una solución completa necesita una fecha admisible por pendiente, una plaza por sesión y sus minutos conocidos. Estas propiedades justifican las tres podas. Los predicados individuales, capacidad y matriz de parejas son los existentes; no hay nueva tabla deportiva.

No se poda por descanso, largo preferido, concentración, prioridad blanda o puntuación. **No hay branch-and-bound de score**, dominancia ni memoización de estados. El diseño exige demostrar admisibilidad antes de introducirlos; las condiciones necesarias de capacidad/dominio completan aquí la primera poda segura sin eliminar soluciones factibles por su coste. Se evita afirmar equivalencias basadas solo en minutos libres o disciplina.

Con duración desconocida no se ejecuta la prueba agregada de imposibilidad temporal. Las sumas legacy para construir/comprobar candidatos se conservan y el diagnóstico sigue `INSUFFICIENT`; no certifican tiempo real. Frontera unknown no se convierte en descanso. Fijos conservan bloqueo completo del día: no se comparte capacidad ni se evalúa interferencia nueva.

## 7. Limitaciones

Las semillas son heurísticas acotadas, sin garantía de éxito; sus fallos no son descartes de ramas. El DFS mantiene el límite existente, así que puede seguir incompleto. No se promete mejora universal de tiempo ni optimalidad con corte. Un óptimo exhaustivo lo es solo dentro del modelo comprobado.

No se incorpora horario, margen de transporte, identidad plan-actividad, calendario real completo ni semántica de brick. La cobertura y las limitaciones de 6.3A permanecen iguales; su etiqueta de ausencia de nuevas semillas describe el contrato/contexto protegido anterior, no la política experimental versionada del 6.3B. No se importa información de base de datos.

Para vecinos no replayables (iteradores) se omite la comparación, con diagnóstico explícito: repetirlos podría cambiar su consumo. Sin movibles tampoco se ejecuta candidato. No se interpreta ninguno como fallo de factibilidad.

## 8. Oráculo exhaustivo sintético

El oráculo existe **solo en tests**: producto finito de todas las fechas y comprobación de grupos diarios, capacidad, minutos y parejas. Se recoge en pruebas el conjunto de asignaciones completas puntuadas por la ruta anterior y por la experimental, incluyendo semillas, y se exige igualdad exacta con ese oráculo. No solo se compara el mejor resultado.

Ejemplo medido adicional: tres sesiones para dos días de capacidad uno, baseline 5 estados frente a candidato 1 estado y una poda `INSUFFICIENT_RESIDUAL_SESSION_CAPACITY`; ambos sin testigo en ese modelo. La poda evita recorrer el conflicto, sin concluir imposibilidad del calendario real.

Casos: 1–4 sesiones, 1–3 días, capacidad 1/2, sesiones del mismo rol distintas, dobles triatlón/duatlón, pareja incompatible y deportes individuales. No hay falsos descartes observados en estos casos exhaustivos. No se extrapola exhaustividad al horizonte anual ni se introduce un segundo planificador de producción.

## 9. Comparación interna

`capture_calendar_search_evolution()` es el único opt-in interno. El wrapper `distribute_week` ejecuta la ruta consolidada, conserva su resultado/callback y, dentro de esa captura, llama al mismo núcleo `_distribute_week` con semillas/poda. El calendario candidato no se devuelve al coordinador ni sustituye el efectivo. La aplicación no activa la captura.

`CalendarSearchEvolution` vincula baseline y candidato al mismo contexto validado, con semillas, contadores y calidad (`BETTER`, `EQUAL`, `WORSE`, `NEW_WITNESS`, `NO_CANDIDATE`). La comparación usa exactamente términos de score y fechas de desempate; no equivale a mejora fisiológica. No se selecciona por cantidad de candidatos.

Con límite sintético de un nodo y semilla original inválida, una semilla completa experimental encuentra testigo mientras baseline no; ambos admiten un nodo DFS. El retorno efectivo continúa idéntico al baseline. La generación de semillas tiene trabajo propio contado aparte; no se presenta ese caso como una comparación de esfuerzo total idéntico.

## 10. Matriz de escenarios

| Escenario | Evidencia |
|---|---|
| Triatlón swim+strength, duatlón bike+run | Oráculos y replays; siguen siendo dos sesiones |
| Pareja swim+bike no admitida | Oráculo negativo, sin cambiar política |
| Carrera, ciclismo, natación individuales | Producto exhaustivo pequeño |
| Frecuencias 1–4, disponibilidad estrecha | Igualdad de conjuntos, no solo testigo |
| Largos/prioridades/descanso | Trazas de semillas y conservación de preferencias blandas |
| Capacidad, dominio vacío, minutos insuficientes | Motivo de poda necesario, contador por estado |
| Mismo rol, distintas posiciones | Se conservan todas las permutaciones factibles |
| Límite 1/2/3 | Cortes explícitos; no inviabilidad global |
| Unknown temporal/vecino | No prueba temporal agregada ni consumo extra de iterador |
| Fijo y fuerza legacy24 | Fecha/duración preservadas; sin compartir capacidad |
| NULL, target6 actual/referencia, race-cap, dobles | Cinco replays protegidos, candidato separado |

## 11. Rendimiento

El límite sigue 12.000 nodos **por ejecución del núcleo**, con dos ejecuciones solo al activar la comparación. Las propuestas son cuatro como máximo; tres greedy examinan como máximo la suma de tamaños de dominio cada una. `seed_option_probes` registra ese trabajo adicional, fuera de los nodos DFS. No se aumenta el presupuesto para aparentar mejora.

Coste adicional de la ruta experimental: inspección residual de pendientes/dominios y parejas de ocupantes por estado. Puede costar más por nodo aunque reduzca nodos; no se exige aceleración universal. Memoria: cuatro vectores de semillas, contadores acotados y opciones residuales temporales; no se almacenan todos los estados ni hojas. La captura de auditoría conserva informes por intento/pase, no recetas de candidatos.

Las mediciones externas del replay quedan en `informe/block6-3b-validation.json`: llamadas con la misma entrada, baseline primero y candidato después, ambos con diagnóstico, una sola ejecución y sin confianza estadística. Los tiempos nunca entran en decisiones, hashes o informes deterministas. La suite concurrente puede influir: no se declara benchmark aislado ni se compara su pared con mediciones históricas.

Resultado de los cinco replays: **239 comparaciones**, 956 propuestas de semillas, 761 semillas válidas únicas y 6.221 opciones examinadas para construcción. Calidad `EQUAL` en los 239 casos, tanto score como desempate. Ambas rutas admiten **1.972.492 estados**, puntúan **1.625.611 hojas**, registran **1.327 cortes** y **144 llamadas limitadas**, con testigo en las 239. Se observan 72 podas `EMPTY_RESIDUAL_DOMAIN`; en estas capturas sustituyen estados sin hijos aceptables y no reducen nodos/hojas. No se fuerza otra mejora para cerrar el bloque.

Tiempo acumulado observado del núcleo: baseline **46,887551 s**, candidato **51,768176 s**, aproximadamente **+10,4 %**. No son muestras independientes: se ejecutaron en el mismo proceso por escenario, con posibles efectos de caché/orden y competencia con pytest. El coste de mirar dominios residuales puede superar el ahorro cuando las entradas ya están bien colocadas. No se ha medido RSS o pico adicional; se documenta su estructura acotada y no se presenta una estimación como medición.

## 12. Diagnósticos y unidades

No se añade un campo a los informes protegidos del 6.2/6.3A. El informe de evolución tiene versión privada `0.8G.2E.1-calendar-search-evolution-6.3b`, captura `ContextVar` anidable/restaurada ante error y reutiliza `FrozenModel`, `SearchCount` y `CalendarSearchDiagnostics`.

`len(seeds)` cuenta propuestas; `complete` distingue greedy fallido; `valid_in_model` exige `feasible`; `duplicate_of` refiere una propuesta previa con el mismo vector. `unique_valid_seeds` cuenta vectores validados puntuados una vez como semillas. `seed_option_probes` cuenta opciones examinadas al construir las tres propuestas greedy. No incluye el chequeo original ni pretende medir instrucciones CPU.

`safe_prunes` cuenta estados admitidos sin extensión posible, una razón por estado; no es un contador de distribuciones eliminadas. `heuristic_discards=0` y `score_prunes=0`. Los contadores DFS conservan su unidad 6.2: raíz/hojas incluidas, semilla fuera de hojas, cortes como entradas no admitidas. Las particiones anteriores siguen validadas. Se valida también correspondencia de contexto baseline/candidato, referencias de duplicados, únicos y cota de podas por estados.

Asignadas/unplaced se refieren a la entrada del intento y a la presencia de testigo completo; no se reescriben los resultados estructurales efectivos. Testigos semilla y hojas son unidades distintas y pueden repetir la misma asignación: no se suman como soluciones únicas. El alcance global sigue `NOT_EVALUATED`.

## 13. Pruebas

Selección dirigida sobre las fuentes finales: **79 passed, 1 warning, 13,92 s**, incluidas 27 nuevas y las 52 del 6.2/6.3A. Registro `informe/block6-3b-directed.log`. La suite backend completa, compileall, diff-check, conservación e identidad de fuentes probadas se registran al cierre en `informe/block6-3b-final-checks.json` y `informe/block6-3b-backend.log`.

Resultado final: **2.113 passed, 8 warnings** — las 2.086 de referencia más 27 nuevas. Pytest reportó **12.857,88 s (3:34:17)**; se registra literalmente ese tiempo de ejecución completa y no se utiliza como benchmark del distribuidor ni se atribuye su duración a una causa no comprobada. Las advertencias son de dependencias/serialización y fixtures existentes. Compileall y diff-check pasan; se verifica identidad de las fuentes del snapshot probado con las finales.

La suite completa usa snapshot aislado de HEAD más las fuentes pendientes 6.2/6.3A/6.3B, PostgreSQL local y bases de fixtures desechables, con configuración temporal retirada y salida filtrada. No utiliza datos reales de atletas ni acepta planes. No se desactiva ninguna prueba. Frontend/build no procede: no hay dependencia afectada.

## 14. Identidad protegida

`audit_calendar_search_evolution.py` reutiliza el replay offline, sin sobrescribir evidencia anterior. Con la evaluación opt-in activada exige bytes iguales a 4B.5 para artefactos e informes de fuerza, y a 6.3A para diagnósticos finales completos. De ese modo quedan protegidos calendarios, sesiones, orden, workouts, carga, duración y fingerprints públicos. Los resultados experimentales van en archivos separados bajo `informe/block6-3b-replay/`.

El informe de evolución de auditoría incluye **todos los pases**, también previos a la adaptación numérica; los diagnósticos protegidos siguen publicando solo el último. Cada comparación queda ligada a su propia semana de entrada; los conteos no se presentan como semanas únicas ni cohortes independientes.

Los cinco escenarios pasan las tres comparaciones byte a byte: artefacto efectivo, informe temporal de fuerza y diagnóstico 6.3A completo. No se ha añadido contenido experimental a ningún archivo protegido.

## 15. Archivos

Modificados respecto al inicio: `backend/app/domains/planning/weekly_distribution.py` y `backend/app/domains/planning/calendar_search_diagnostics.py`. Creados: `backend/tests/test_calendar_search_evolution.py`, `backend/scripts/audit_calendar_search_evolution.py` y este documento. El contexto 6.3A y la aplicación permanecen intactos. Evidencias privadas locales nuevas bajo `informe/block6-3b-*` y `backups/block6-3b-validation/`.

## 16. Estado del repositorio

Rama `sprint-0.8a-authentication`, HEAD consolidado `7308e4a64fdeb4087330f27f75238ad9a8ebde35`. Sin staging, commit, push, cambio de rama, migraciones, aceptaciones o cambios en datos reales. Se preservan los cambios frontend ajenos, 6.2/6.3A, informes históricos y capturas privadas. El manifiesto inicial permite comprobar todo archivo preexistente fuera de las dos fuentes modificadas. El working tree conserva las entregas pendientes y el trabajo previo.

Cierre comprobado: **670 archivos** congelados inicialmente; **668 preservados** byte a byte fuera de las dos fuentes de esta entrega. HEAD sin cambios, índice vacío y configuración temporal de pruebas retirada. El DFS legacy coincide por AST al eliminar únicamente el guard experimental; sus predicados, `feasible`, score y helpers estructurales/warnings coinciden íntegramente por AST con el estado inicial.

## 17. Dictamen de cierre del 6.3

La combinación 6.3A/6.3B aporta contexto y score identificado, semillas completas trazables, poda residual necesaria, oráculo de seguridad y comparación observacional dentro del mismo distribuidor. El cierre técnico queda sustentado en las pruebas y replays de esta entrega; **no autoriza activación de la búsqueda experimental**. No se presenta como pendiente obligatorio introducir dominancia, simetrías o branch-and-bound sin una justificación adicional: se conserva deliberadamente todo el conjunto factible en las podas comprobadas.

Permanece el límite de referencias por índice de entrada y la cobertura del modelo actual. Resolver identidad persistente/ocupación real no se simula dentro del solver. Strength Timing sigue exclusivamente shadow; fuerza mantiene legacy incluso si una semilla nueva mejoraría fechas.

## 18. Siguiente bloque 6.4

Conforme al diseño: **Coordinación con fijos y fronteras**, extendiendo el coordinador existente y las mismas reglas a vecinos/fijos, dobles y costes de recuperación vigentes; reparación solo acotada si procede. Caracterizar cobertura conocida/desconocida, capacidad compartida con fijos y resultado final entre semanas, conservando frecuencia e identidades. Sin bricks ni nuevas reglas fisiológicas; mantener la política efectiva anterior hasta revisar resultados. No se implementa 6.4, reconciliación 7 o activación 8 en esta entrega.
