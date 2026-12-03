# Cierre del bloque 6 — Global Weekly Calendar

Consolidación autorizada el 03/12/2026 en `sprint-0.8a-authentication`, desde `b09fcce703490291f93edd50878a00e9c14088eb`. Cierre funcional **experimental**, sin activación de calendario o fuerza temporal, aceptación de planes ni modificación de datos reales.

## Desarrollo 6.1–6.5 y pruebas

| Etapa | Capacidad | Backend de la entrega |
|---|---|---:|
| 6.1 | Auditoría y arquitectura, sin runtime nuevo | 2.034 de referencia |
| 6.2 | Diagnósticos deterministas, contadores y scopes | 2.064 (+30) |
| 6.3A | Contratos mínimos de contexto/restricciones | 2.086 (+22) |
| 6.3B | Semillas completas y poda residual segura opt-in | 2.113 (+27) |
| 6.4 | Fijos, fronteras y pasada de reparación acotada | 2.159 (+46) |
| 6.5 | Integridad, cobertura relevante, score y aptitud para revisión | 2.187 (+28) |

Las 153 pruebas específicas acumuladas son parte del total, no un sumando adicional. Se reutilizan oráculos exhaustivos pequeños y cinco replays privados. Las entregas históricas conservan sus condiciones de medición; no son promesas de tiempos idénticos o cohortes independientes.

## Arquitectura definitiva

Un distribuidor existente y un núcleo `_distribute_week`. Weekly/Session Intent definen las mismas sesiones; Volume Intent aplica la autoridad vigente de resistencia antes de construir; `IntentWorkoutBuild` conserva contenido y ancla al colocar. La ruta efectiva usa la política consolidada. Las capturas internas comparan candidatos y devuelven informes efímeros sin sustituir el calendario público.

El score se reutiliza sin nuevos pesos. Los estados de búsqueda distinguen testigo, agotamiento del modelo y corte; ninguno prueba por sí solo viabilidad/óptimo global. No se almacenan todos los candidatos ni se introduce un segundo generador o solver productivo.

## Diagnósticos, semillas y poda

6.2 aporta particiones verificables de consultas de dominio, ramas, estados, hojas y cortes. El umbral 12.000 es por llamada, no por horizonte. La semilla se cuenta aparte de hojas. El adaptador puede intentar lista completa y subconjunto, conservando unplaced y sus causas.

6.3A separa hard, soft, contexto y no evaluable. 6.3B conserva la semilla original y tres alternativas greedy deterministas, con deduplicación del vector completo ligado a la entrada. Poda necesaria por dominios vacíos, plazas y minutos residuales conocidos. No hay dominancia de estados ni poda por preferencias; unknown no es prueba de incompatibilidad.

## Fijos, fronteras y reparación

Fijo significa competición o flexibilidad explícitamente desactivada; preferencia, fecha previa u origen humano no crean un bloqueo nuevo. La evaluación 6.4 puede compartir capacidad conocida con un fijo compatible, contándolo una vez. Conserva prescripciones fijas completas. Competición mantiene exclusividad y capacidad adicional cero sin estimar su duración.

Fronteras conocidas con sesiones, conocidas vacías, parciales y desconocidas llevan atleta/contexto, ámbito y procedencia. Un vacío no declarado no es descanso. Se aplican las mismas reglas a anclas conocidas y se reevalúa el horizonte candidato al terminar una sola pasada de reparación, con movimientos dentro de semana y límites existentes. Sin certificación suficiente se conserva fallback; ninguna propuesta se publica.

## Candidatos y las ocho propuestas

6.5 valida multiconjunto, frecuencia/roles, duración/carga, fijos, ancla de workout, hard, cobertura y comparabilidad. Reutiliza el cuerpo del score directamente, sin relanzar búsqueda. La aptitud para revisión de reconciliación tiene `activation_authorized=False` y no equivale a plan coherente, carga conciliada, aceptación u óptimo global.

Las ocho mejoras locales 6.4 estaban en extremos parciales/desconocidos y ninguna fue aceptada. En un marco común del horizonte propuesto, **cinco mantienen mejor score y tres pasan a peor score** por interacción entre vecinos. No hay pérdida/cambio de contenido o conflicto hard comprobado; tampoco prueba de ausencia de conflictos en el exterior desconocido. Las ocho mantienen fallback. Los detalles de calendarios/targets/contextos permanecen privados; el informe 6.5 presenta el análisis saneado.

Los cinco replays previos abarcan 239 semanas: 231 scores iguales, 5 mejores y 3 peores; 88 aptas para revisión acotada, 15 con cobertura relevante insuficiente y 144 con límite, con causas solapadas. **Cero horizontes completos aptos**. No se fuerza una mejora algorítmica/deportiva ni se presenta el score heurístico como fisiología demostrada.

## Cobertura, fallback y futura activación

Solo se exige exterior relevante para condiciones realmente evaluadas. Unknown permanece unknown incluso si no es necesario para una regla local. Un periodo parcialmente conocido no se completa por inferencia. Las ventanas que exceden el snapshot, la identidad persistente no disponible, horarios, traslados y actividad real no importada siguen como límites explícitos.

Una futura activación requiere, como mínimo, evaluación unificada del bloque 7, datos/procedencia y cobertura suficientes, invariantes y comparaciones de horizonte del 8, revisión explícita de política/versionado y un fallback probado. No basta con mejor score, un testigo o elegibilidad sintética. El cierre de este bloque no concede esa autorización.

## Riesgos y deuda técnica

Orden de semanas y snapshots contrafactuales, matching de roles repetidos, UUID/vínculos de actividad ausentes, cobertura exterior, diferencias entre magnitudes de carga/tiempo, costes de diagnóstico y confianza no calibrada. Los oráculos prueban casos acotados, no todos los horizontes reales. Los scopes de calendario no sustituyen completitud de intención o cumplimiento fisiológico. No hay nueva política numérica para resolver envelopes independientes desconocidos.

Weekly/Session Intent, frecuencia total y Volume Intent siguen como autoridades previas, con competición/capacidad diferenciadas. La reconciliación existente y su guard se conservan; el 7 debe consumirlos sin calibrar el objetivo con el resultado. **Strength Timing sigue exclusivamente shadow**, duración efectiva legacy; 468 evaluaciones partial, cero elegibles y cero activaciones en los replays protegidos.

## Consolidación y validación

Se mantienen dos commits sin dependencia futura:

- `23e8f89e60fc902729a1399c4dadfbb49984096c` — `feat(planning): coordinate fixed sessions and weekly boundaries with bounded repair`: siete archivos, +928/−7; 217 pruebas, compileall, diff staged check y cuatro comparaciones sintéticas correctos.
- Commit que incorpora este cierre — `feat(planning): validate calendar candidates and horizon coverage`: ocho archivos; 245 pruebas individuales, compileall y diff staged check correctos, sobre el candidato exacto aislado.

La recuperación local verificada conserva 683 archivos, parche binario, índice original, bundle del HEAD inicial y hashes de 771 evidencias privadas. No se incorporan backups, `.env`, bases, capturas, tokens o datos personales. Solo se publica el helper sintético reproducible revisado; los runners con configuración privada permanecen excluidos.

Los snapshots intermedios separan el 6.4 completo del score/hook 6.5 sin sobrescribir el código final del working tree. Las exportaciones usan `git -c core.autocrlf=false archive` y se verifican contra los blobs exactos del índice; no se cambia configuración Git persistente. Las notas históricas se escriben en UTF-8. No hay cambios funcionales para consolidar.

Validación global repetida después de crear ambos commits, sobre el contenido consolidado aislado:

- Backend completo: **2.187 passed**, ocho warnings de dependencias/fixtures existentes, en 396,16 s. Sin pruebas omitidas. La configuración privada temporal de pruebas se retiró al terminar.
- Bloque 6: **153 passed**; frontend de referencia: **390 passed en 47 archivos** y build correcto. Compileall de aplicación/scripts y diff-check correctos.
- Cinco replays: identidad byte a byte de artefactos, workouts, fingerprints, política/elegibilidad temporal y diagnósticos protegidos 6.3A/6.3B/6.4; también informes nuevos 6.5 y detalles de las ocho propuestas idénticos a la evidencia previa. Cuatro comparaciones sintéticas reproducibles correctas.
- 239 semanas: 231 scores iguales, cinco mejores y tres peores; 88 aptas para revisión acotada, cero horizontes completos aptos y cero activaciones. Las ocho propuestas conservan fallback por cobertura insuficiente.
- Fuerza: **468 partial, cero elegibles, cero activaciones y cero cambios de duración legacy**. Los replays no leen bases de datos, no escriben datos reales ni aceptan planes. Tiempo externo de validación 6.5: 7,27 s; suma de workers: 205,69 s, con otras pruebas concurrentes, sin equivalencia de benchmark.

La revisión final conserva 681 archivos originales sin cambios, además de las dos entregas con notas de publicación explícitas, y las 771 evidencias privadas. Quedan fuera cuatro cambios de interfaz, 36 archivos históricos pendientes y todas las evidencias/backups privados. No se incorporan secretos ni datos personales. Solo se añade este resultado documental al último commit local aún no publicado; se verifica que todo el código coincide con el candidato probado. El hash definitivo y la igualdad local/remoto se comunican al cerrar, sin introducir un hash autorreferente en este archivo.

## Dictamen y continuación

El bloque 6 queda funcionalmente cerrado en su alcance experimental: búsqueda/diagnóstico, fijos/fronteras/reparación y validación/handoff sobre las mismas sesiones, con ruta efectiva y artefactos protegidos. No es una certificación universal de los horizontes ni una activación de producto.

La fase siguiente es el **bloque 7 original — Evaluación única (reconciliación global)**, únicamente preparado en [block7-planning-preparation.md](block7-planning-preparation.md). El primer incremento recomendado es auditoría de fuentes y contrato mínimo de reconciliación intención/final en shadow. El 8 conserva comparación/activación tras revisión. Ninguno se implementa en este cierre.
