# Bloque 8.2 — Integración observacional controlada

## Estado

Implementado y desactivado por defecto. Validación automática superada; **la validación visual en navegador queda pendiente por bloqueo de las herramientas de acceso**. No se declara cerrado el criterio U/Z.

Se revisaron el diseño original (`coherent-weekly-planning-engine-design.md`, M), preparación del 8, entrega 8.1, cierres 6/7, generación/consulta/aceptación, autenticación, capabilities, selección multiatleta y frontend. Se mantiene la separación entre exposición de información y decisiones del motor.

Rama `sprint-0.8a-authentication`; HEAD `a913c30e186f1ffc534757019588c4af299832ea`. Índice vacío. Sin staging, commit ni push. Los archivos pendientes de 8.1 y los cambios anteriores permanecen preservados. No se desarrolla 8.3.

## Arquitectura y contrato

Recurso separado y opcional: `GET /planning/previews/{preview_id}/evaluation`.

- Sin parámetros: resumen de metadatos estructurales persistidos y sesiones efectivas. No recorre el horizonte con los evaluadores.
- `availability_only=true`: comprueba disponibilidad, existencia y pertenencia. No valida el modelo del artefacto ni ejecuta evaluadores; el ORM sí carga la fila y deserializa su JSON.
- `week_start=AAAA-MM-DD`: evalúa solo esa semana, tras verificar el artefacto con el servicio existente.
- Estados: `DISABLED`, `AVAILABLE`, `PARTIAL`, `UNAVAILABLE`, `ERROR`. Semana fuera del horizonte: `UNAVAILABLE`; preview inexistente: 404; pertenencia incorrecta: 403; parámetros inválidos: validación HTTP existente.
- DTO independiente con fingerprint de referencia, resumen, semana, disciplinas, carga, diferencias, avisos y limitaciones. Desconocidos `null`, nunca cero. Decimales con serialización existente.

Flag: `Settings.planning_evaluation_enabled`, entorno **`TC_PLANNING_EVALUATION_ENABLED`**, predeterminado **false**. Reutiliza Settings; no hay sistema general de flags, migraciones o persistencia adicional. No activa calendario experimental, candidatos, coordinación, reparación o Strength Timing.

El adaptador de aplicación llama una vez por consulta semanal a las cuatro etapas existentes: `assemble_week_evaluation` → `reconcile_intent_outcome` → `reconcile_load` → `generate_unified_diagnostics`. No crea evaluadores, estimadores, builders o reglas deportivas. No reconstruye PlanningContext ni genera un calendario experimental.

La lectura verificada existente reconstruye el artefacto y su conciliación de carga. El adaptador reutiliza esa evidencia sin volver a estimarla. Pedir el nuevo recurso después del preview supone otra verificación en otra solicitud: esa duplicidad se reconoce y se mide. No se evita suprimiendo integridad ni reteniendo contexto privado indefinidamente.

Los contratos de generación, consulta y aceptación anteriores siguen intactos. El resultado observacional no se incorpora al artefacto, sus fingerprints o las decisiones efectivas.

## Cobertura y presentación

El resumen muestra semanas, fases de las prescripciones, previstas, construidas según `generated_workout_count` cuando existe en todas las semanas, asignadas y no asignadas. Ese contador agregado no sustituye un inventario vinculado de construcción semanal; el detalle puede mostrar construidas «Sin datos» aunque exista contador global. El resumen se declara parcial y no promete un inventario global de avisos sin evaluar todas las semanas.

Se usa únicamente evidencia persistida. No se fabrican correspondencias, targets independientes, inventarios de construcción o snapshots de búsqueda ausentes. El detalle muestra frecuencia por disciplina, totales, duración prescrita conocida, volumen comparable en minutos con cobertura completa y presupuesto/asignación/estimación de carga. Las diferencias no válidas son «No evaluable». No se suman distancias entre disciplinas. Los subtotales parciales no se publican como estimación total ni actividad realizada. No hay porcentaje global de calidad ni compensación automática.

Se filtran avisos útiles de Unified Diagnostics: no asignación, falta de construcción, diferencia de frecuencia y día libre preferido incumplido. Se agrupan equivalentes. Solo se indica restricción respaldada cuando la evidencia existente confirma `HARD_CAP_PROVEN`; no se infiere inviabilidad global. Las categorías se distinguen en texto. Se conserva la gravedad existente en el DTO, sin inventar severidades o bloqueos. Los warnings públicos permanecen en su lugar original; los diagnósticos con esa misma procedencia no se duplican en el panel. No se vuelcan avisos técnicos de Strength Timing.

El panel aparece en «Revisa tu plan», sin menú nuevo, conservando calendario, sesiones, navegación, estilos y aceptación. Primero consulta disponibilidad y se oculta si está desactivado. «Ver evaluación del plan» recupera el resumen; el selector y «Consultar semana», el detalle. Hay carga, error con reintento, cobertura parcial y datos desconocidos. Controles etiquetados, tablas con caption/encabezados, contenedor desplazable y diseño adaptable.

Se evita duplicar solicitudes simultáneas desde el mismo panel. Cambiar atleta, preview o fingerprint invalida el resultado mostrado; las respuestas antiguas se ignoran y se comprueba la huella antes de mostrar la evaluación.

## Seguridad, fallos y retención

Se reutiliza `READ_TRAINING_PLANNING`, autenticación, membership, coach y selección autorizada de atleta. Se comprueba primero la propiedad del preview, incluso desactivado, y después la del artefacto verificado. No se confía en un athlete_id arbitrario del cliente. Pruebas reales de sesión cubren falta de login, selector no autorizado y acceso desde otra cuenta con su atleta válido.

Un fallo observacional devuelve `ERROR` informativo, sin bloquear generación, calendario, sesiones o aceptación. El log de desarrollo registra un código fijo y clase de excepción, sin mensaje crudo, identificadores, artefactos o datos personales. No se confunde fallo técnico con cobertura válida. Las pruebas de aceptación se realizan únicamente en fixtures desechables; no se aceptó ningún plan real ni el preview de demostración.

Sin caché de servidor, tablas diagnósticas, escrituras nuevas o retención de PlanningContext. El resultado vive durante la solicitud; React mantiene solo resumen/detalle actual hasta desmontaje o cambio de identidad. No se usa storage del navegador. Reiniciar elimina ese estado. La configuración existente está cacheada y exige reinicio del backend al cambiar el flag.

Evidencias privadas en `backups/block8-2-validation`, separadas del código entregable. No se incorporan .env, tokens, credenciales, bases reales, capturas privadas o datos personales al código/documentación nuevos.

## Validación automática y conservación

- Backend completo: **2.366 passed, 8 warnings**, 471,03 s: referencia 2.352 + 14 nuevas.
- Dirigidas: **372 passed, 1 warning**, 114,01 s: 358 anteriores + 14 nuevas.
- Frontend completo: **407 pruebas**: referencia 390 + siete casos anteriores ajenos preservados + diez del panel. Build TypeScript/Vite correcto, 117 módulos.
- `compileall` de aplicación y scripts y `git diff --check` correctos.
- Cinco replays completos: **239 semanas**, 231 EQUAL, cinco BETTER, tres WORSE, cero activaciones.
- Seis modalidades sintéticas: **42 semanas** con artefactos efectivos idénticos. Cuatro comparaciones/oráculos sintéticos existentes correctos; oráculos exhaustivos de búsqueda/restricciones incluidos en las pruebas dirigidas.
- **70 pares protegidos** idénticos byte a byte: artefactos, políticas, timing/eligibilidad, búsqueda/coordinación/validación y reportes 7.1–7.4.
- Con la integración activa, las pruebas HTTP conservan respuesta efectiva y aceptación de fixtures; comprobación adicional de las semanas de los cinco artefactos verifica ausencia de mutación y validez del DTO.
- Fuerza: **468 partial, cero elegibles, cero activaciones; duración legacy intacta**. Resistencia, frecuencia, carga efectiva, fechas, capacidad, dobles, bricks, fijos, contenido y fallback permanecen sin cambios.

Las ocho advertencias backend son las anteriores, incluyendo deprecación de TestClient y serialización del catálogo, sin nuevos fallos. PostgreSQL se utiliza únicamente mediante el arnés existente de bases temporales, conexión administrativa local verificada y eliminación de configuración temporal al finalizar. Los replays consumen capturas previas autorizadas en una copia aislada.

## Validación práctica local pendiente

Se prepararon FastAPI y Vite reales en puertos separados, usando exclusivamente un atleta y preview sintéticos de 13 semanas en SQLite **en memoria**, con membership de prueba. El estado API permanece pending, cero TrainingPlan y fingerprint sin cambios. No se creó un preview persistente en la cuenta real ni se pulsó aceptar.

El servicio de navegador devolvió «The browser access host is unavailable», con inventario sin navegadores controlables. El intento alternativo de seleccionar una ventana Chrome mediante la herramienta admitida finalizó con «Computer Use app approval timed out». No se realizaron acciones visuales ni capturas. No se presentan pruebas DOM o HTTP como validación visual real. Quedan pendientes los nueve pasos de U, incluidos avisos, responsive y reversión en navegador. No es necesario autorizar persistencia en datos reales: la estrategia de prueba usa un fixture en memoria.

## Cómo puede el usuario ver y probar la nueva funcionalidad en su aplicación local.

1. Establece **`TC_PLANNING_EVALUATION_ENABLED=true`** en el entorno habitual del backend. Alternativamente, en PowerShell antes de arrancarlo: `$env:TC_PLANNING_EVALUATION_ENABLED="true"`. Este desarrollo no modifica su .env real.
2. **Reinicia backend**, porque Settings está cacheado. Usa el comando habitual; por ejemplo, desde `backend`: `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Reinicia el proceso existente si ya usa ese puerto. No hace falta reiniciar frontend por el flag, aunque sí servir el código actualizado. **Recarga la página** para repetir la detección.
3. En **Calendario → Planificación**, abre un preview existente del atleta autorizado: `/calendar/planning/previews/<id>`. Para probar sin persistencia real, utiliza fixtures en un entorno aislado. Crear un preview nuevo en una cuenta real sí persiste y no forma parte de esta validación.
4. En «Revisa tu plan», pulsa **Ver evaluación del plan**. Revisa semanas, fases y cantidades; el calendario continúa debajo.
5. Selecciona una **Semana de evaluación**, pulsa **Consultar semana**, revisa disciplinas, no asignadas, duración prescrita, carga y diferencias; cambia de semana. Los avisos aparecen solo cuando la evidencia los respalda. **No pulses Aceptar plan durante la prueba.**
6. Espera cobertura parcial en previews actuales: faltan inventarios de construcción y algunos targets independientes. «Sin datos» no significa cero o falta de construcción. No aparece un porcentaje de calidad, estimación completa desde subtotales parciales o nuevo tiempo de fuerza.
7. Para desactivar, usa **`TC_PLANNING_EVALUATION_ENABLED=false`**, reinicia backend y recarga la página. El panel desaparece y no ejecuta evaluadores. No requiere restaurar planes, sesiones, bases o fingerprints ni recompilar frontend. Eliminar la variable también devuelve false si ninguna otra configuración la activa.

## Archivos

Modificados: `backend/app/core/settings.py`, `backend/app/api/v1/routes/planning_previews.py`, `backend/scripts/audit_unified_planning_closure.py`, `backend/tests/test_unified_evaluation.py`, `frontend/src/services/apiClient.ts`, `frontend/src/features/calendar/PlanningFlowPages.tsx`.

Nuevos: `backend/app/application/preview_evaluation.py`, `backend/app/api/v1/schemas/preview_evaluation.py`, `backend/tests/test_preview_evaluation.py`, `frontend/src/types/previewEvaluation.ts`, `frontend/src/features/calendar/PlanningEvaluationPanel.tsx`, `frontend/src/features/calendar/PlanningEvaluationPanel.test.tsx`, `frontend/src/features/calendar/planningEvaluation.css`, `docs/block8-2-delivery.md`.

Las listas no incorporan 8.1 ni el resto de trabajo ajeno. PlanningFlowPages solo añade importación e inserción del panel sobre los bytes originales. index.html, MonthlyCalendar y PlanningFlowPages.test.tsx se preservan byte a byte. Los cambios de allowlist permiten únicamente el consumidor observacional concreto; se conserva la prohibición de alimentar decisiones efectivas.

## Siguiente paso

Completar la validación visual en un navegador controlable con el fixture en memoria, sin aceptar planes. Revisar la utilidad de la presentación y el coste medido. No activar calendario o Strength Timing, sustituir warnings, añadir persistencia o avanzar a 8.3 en este cierre.

## Rendimiento medido

TestClient local, fixture SQLite en memoria, horizonte de 49 semanas; cinco solicitudes por caso, proceso caliente y orden fijo. Seis llamadas contabilizadas por etapa semanal: cinco temporizadas y una sonda de memoria separada. No es un SLA, una prueba de red o una comparativa causal de diferencias pequenas. RSS actual del proceso de esta integracion, no picos del auditor offline.

Esta medición comparte CPU con verificaciones locales. Una pasada anterior midió 1,56 s de mediana para la semana; la tabla conserva la última pasada, 3,74 s, sin seleccionar el resultado más favorable. Esa variación impide atribuir una diferencia pequeña al flag. El trabajo semanal es bajo demanda y puede tardar varios segundos en horizontes largos.

| Caso | Mediana ms | Rango ms | Bytes respuesta | Pico adicional trazado MiB | RSS antes/despues MiB |
|---|---:|---|---:|---:|---|
| Desactivada | 34.207 | 33.747 - 74.296 | 118 | 12.98 | 177.45 / 179.14 |
| GET preview desactivada | 459.166 | 347.506 - 478.787 | 3175762 | 33.85 | 206.66 / 216.89 |
| Activa, solo disponibilidad | 36.239 | 34.82 - 38.435 | 116 | 12.97 | 211.15 / 211.16 |
| GET preview activa sin evaluacion | 446.007 | 342.542 - 526.3 | 3175762 | 33.85 | 211.69 / 216.82 |
| Resumen | 271.737 | 268.477 - 417.782 | 1033 | 33.84 | 212.65 / 210.33 |
| Semana seleccionada | 3743.631 | 3515.437 - 3851.63 | 2070 | 42.63 | 207.01 / 222.16 |
| Fallo controlado | 299.662 | 279.097 - 446.214 | 155 | 33.84 | 218.77 / 220.98 |

Solo la consulta semanal ejecuta las cuatro etapas; desactivacion, disponibilidad, preview y resumen no las ejecutan. El fallo inyectado ocurre antes de ellas, despues de verificar el artefacto. El JSON grande del preview y su verificacion explican parte del coste incluso en el recurso pequeno. Se reutiliza la conciliacion ya verificada; no hay cache y repetir una semana la vuelve a evaluar. Los picos trazados proceden de una solicitud adicional con tracemalloc, excluida de la latencia. RSS incluye interprete, cliente, ORM, fixture y memoria del arnes; no mide memoria exclusiva retenida por usuario ni demuestra una fuga. No hay cache adicional que crezca por atleta o horizonte.

Dos consultas concurrentes al adaptador puro: 2505.55 ms de pared, resultados iguales y sin mutar el artefacto. Son dos hilos sobre evidencia inmutable, no concurrencia HTTP con base compartida ni throughput productivo. La lectura efectiva del preview es identica con flag false/true; cero planes creados. La generacion efectiva no consulta este flag: se verifica por aislamiento y replays, sin atribuirle una mejora de latencia no medida.
