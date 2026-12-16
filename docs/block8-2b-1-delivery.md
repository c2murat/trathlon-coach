# 8.2B.1 — Resolución de conflictos y reemplazo seguro

## Resultado

Se incorpora una revisión explícita de conflictos dentro de la aceptación del preview. El usuario puede cancelar sin cambios, archivar los planes conflictivos completos y aceptar el snapshot nuevo en una única transacción, o volver al generador para crear otro preview. Los planes archivados se pueden restaurar explícitamente como borradores si no hay solapamientos.

No se implementa sustitución de un tramo: la arquitectura actual selecciona la visibilidad por estado del plan entero. Ofrecer un recorte manteniendo la misma vigencia implicaría cambiar esa arquitectura y sus consumidores. El diálogo explica la limitación; no propone una operación ficticia ni elimina sesiones para simularla.

No se ha archivado el borrador real ni aceptado ningún preview real. La consulta real final se hizo con `REPEATABLE READ READ ONLY` y rollback. Revisión real 0029 conservada; no hay migración nueva. No se modifican carga, volumen, frecuencia, progresión, workout builders ni artefactos protegidos. Calendario experimental y Strength Timing no se activan. Sin staging, commit, push o desarrollo de 8.2C.

## Auditoría y arquitectura

Se revisaron TrainingPlan y su ciclo de vida, aceptación/verificación de fingerprints, consultas del calendario, vínculos de actividad/fuerza manual, reprogramación, evidencia de cumplimiento, permisos multiatleta, cliente HTTP y vistas frontend.

La aceptación anterior rechazaba correctamente cualquier solapamiento con `draft` o `active`. El calendario consume esos mismos dos estados: permite revisar entrenamientos de un plan aceptado como borrador antes de activarlo. Se mantiene esta política para todos sus consumidores, incluidos mensual, anual y lista. Un preview pendiente no es un plan y no aporta sesiones a esa consulta.

Se amplía el servicio existente `TrainingPlanLifecycleApplication`, sin crear otro gestor de planes:

- `overlapping`: búsqueda de planes visibles del mismo deportista.
- `conflict_details`: descripción autorizada y token de la revisión.
- `stage_archive`: mismas reglas del ciclo de vida, sin commit, para participar en la transacción de aceptación.
- Acción `restore`: `archived → draft`, con protección contra nuevos solapamientos. No activa el plan automáticamente.

`PlanningPreviewApplication` sigue siendo el único responsable de materializar el snapshot aceptado. No llama al generador de sesiones, al builder de workouts o a una ruta legacy de regeneración. La verificación del artefacto conserva sus mecanismos anteriores. Se copian las mismas prescripciones y definiciones de workouts del preview verificado.

## Contratos y API

Nuevo GET autenticado `GET /planning/previews/{id}/conflicts`, protegido con la capability existente de generación/aceptación y comprobación de propiedad del deportista. Devuelve preview, fingerprint, estado, soporte de sustitución parcial y todos los planes conflictivos del ámbito autorizado.

Cada conflicto incluye ID, título, estado, fechas del plan y coincidencia, sesiones totales/afectadas/anteriores/posteriores, sesiones con vínculos y vínculos dentro del periodo, opciones disponibles y `review_token`. El token es un hash determinista del estado revisado: plan, calendario de sesiones, estados/duraciones, workouts y vínculos. No es un permiso ni reemplaza la autorización. No se exponen datos de otros deportistas.

Se conserva HTTP 409 `training_plan_overlap` en la aceptación normal. Sus campos previos permanecen y se añade la lista de conflictos. Se conserva la prueba anterior de esos campos y se amplía únicamente para validar la nueva información.

El body existente de aceptación admite un campo opcional:

```json
{
  "expected_fingerprint": "<fingerprint del preview revisado>",
  "archive_conflicts": [
    {
      "plan_id": "<ID revisado>",
      "review_token": "<token recibido del servidor>",
      "acknowledge_full_archive": true,
      "acknowledge_outside_horizon": true
    }
  ]
}
```

La resolución exige fingerprint explícito, conjunto exacto de planes conflictivos, sin duplicados, token vigente y confirmación de archivado completo. Si hay sesiones fuera del horizonte, exige además su confirmación específica. No permite archivar un ID arbitrario ni omitir un nuevo conflicto. Un cambio requiere HTTP 409 `planning_conflict_review_changed` y nueva revisión, nunca una sustitución automática.

Nuevo `POST /training-plans/{id}/restore`: usa los mismos permisos y servicio de ciclo de vida. Rechaza una restauración que se solape con un borrador o plan activo mediante 409 `training_plan_restore_conflict`. El archivado previo y restauración posterior son decisiones explícitas del usuario; no se encadenan automáticamente.

## Atomicidad, concurrencia e idempotencia

La aceptación y el ciclo de vida utilizan el orden de bloqueo **deportista → preview/plan**, alineado con reprogramación. Se recargan las entidades consultadas para no usar estados obsoletos del identity map de SQLAlchemy.

Dentro de la transacción se verifican propiedad, fingerprint, estado pending, objetivos válidos, conflictos actuales y sus confirmaciones. Después de validar el guard de carga anterior, se archivan los conflictos sin commit, se hace flush, se vuelve a comprobar ausencia de solapamientos y se persisten plan/sesiones/workouts del snapshot. El único commit incluye esos cambios y el estado accepted del preview. Un fallo revierte también los archivados.

El retry de un preview ya aceptado devuelve su plan original sin volver a archivar nada. Dos peticiones simultáneas sobre el mismo preview obtienen el mismo plan; dos previews distintos que pretenden reemplazar el mismo plan no pueden aceptarse ambos: la segunda revisión queda obsoleta. La protección se verificó con PostgreSQL real desechable y sesiones concurrentes, además de las pruebas SQLite.

El frontend añade bloqueo síncrono mediante ref contra dobles clics y descarta respuestas de otra generación/deportista. Un fallo o conflicto renovado borra las confirmaciones y exige revisarlas otra vez. Cancelar no llama a la aceptación.

## Conservación de información y reversibilidad

Archivar modifica únicamente el estado del plan y su timestamp habitual. No borra, cancela, reprograma o modifica sesiones, workouts, actividades de Strava, fuerza manual, vínculos, métricas o registros de reprogramación. Los endpoints de consulta del plan archivado y las relaciones conservan el contenido. La evidencia de ejecución se deriva de las sesiones/actividades conservadas y no se reescribe al archivar.

Sí hay una consecuencia deliberada: **todas** las sesiones del plan archivado dejan de formar parte del calendario que filtra draft/active. También las anteriores y posteriores al nuevo horizonte. El diálogo muestra esos recuentos, permite revisar el plan y exige autorización separada cuando hay sesiones fuera. No se promete conservar esas sesiones visibles en el calendario ni transferirlas al nuevo plan. El historial sigue consultable desde el plan archivado.

Para revertir una decisión posterior: revisar y archivar explícitamente el nuevo plan, después abrir el anterior y pulsar **Restaurar como borrador**. La restauración se bloquea si quedan solapamientos; no borra el plan nuevo ni cambia automáticamente su estado. Restaurar no devuelve por sí solo un estado activo anterior: la activación requiere la decisión y validación existentes.

No se añade una tabla de auditoría nueva. Se mantienen previews inmutables, relación `source_preview_id`, estados/timestamps y registros previos de modificaciones. Si se necesita una cronología persistente de cada archivado/restauración con actor y motivo, requiere un contrato de auditoría específico futuro; no se inventa una migración aquí.

## Interfaz y actualización del calendario

Nuevo componente `PreviewAcceptance`, integrado en la página existente. El diálogo muestra cada conflicto y sus consecuencias, confirmaciones independientes, cancelación, acceso al plan y regeneración explícita. Incluye etiquetas accesibles, foco inicial/restauración, Escape y contención de Tab, estilos del tema y adaptación a pantallas estrechas. La sustitución parcial se explica como no disponible.

La página diferencia preview pendiente y preview aceptado. La ficha del plan muestra su estado real: borrador, activo, archivado o completado. Aceptar no se presenta como activar.

El generador expone fecha de inicio y fecha final opcionales, reutilizando `start_date` y `horizon_end_date` del contrato existente. Vacías conservan el inicio en hoy y el horizonte automático anteriores. Cambiar fechas exige revisar de nuevo la confirmación; un periodo invertido o un inicio anterior a hoy se rechazan antes del request. Estos controles permiten generar explícitamente otro preview con un periodo distinto, sin editar el snapshot anterior o un plan persistido. No garantizan que cambiar fechas resuelva el solapamiento: el servidor vuelve a comprobarlo.

Tras éxito se utiliza el `training_plan_id` devuelto, se emite un evento de planificación con ámbito de deportista y se navega a su ficha. Calendario mensual, anual y lista vuelven a consultar sus datos al recibir el evento; al volver a montar la página también se carga el rango actual. El evento de otro deportista se ignora. Archivado/restauración y las transiciones anteriores también notifican el cambio. No se introduce una caché de planes ni se modifica el cálculo de las sesiones.

## Validación

Suite backend completa: **2454 pruebas superadas**, ocho advertencias previas, en 509,98 s. Las regresiones protegidas de horizonte completo se verifican además por separado. Las pruebas utilizan SQLite en memoria o bases PostgreSQL temporales bajo una conexión administrativa local verificada; nunca llaman a aceptar/archivar sobre `triathlon_coach`.

- 71 pruebas específicas de backend: aceptación previa, conflicto draft/active, confirmaciones y revisiones obsoletas, rollback inyectado, conservación de sesiones y vínculo Strava, registro de modificación, restauración, API, aislamiento y concurrencia.
- 457 dirigidas, todas superadas: las 436 anteriores más las 21 nuevas de resolución/API; las dos nuevas de concurrencia se incluyen en la suite completa y las específicas PostgreSQL.
- 428 frontend, todas superadas: las 412 anteriores más diez de aceptación, cuatro de refresco/restauración y dos del periodo explícito.
- Build TypeScript/Vite correcto: 120 módulos.
- Cinco replays protegidos de horizonte completo: **239 semanas**, **70 pares idénticos byte a byte**, sin activaciones. Seis horizontes sintéticos de modalidades adicionales conservan los mismos resultados efectivos.
- Fuerza protegida: **468 partial, cero elegibles y cero activaciones**, sin cambiar duración legacy. Compileall y `git diff --check` correctos.
- Ensayo HTTP completo contra el fixture sintético en 8128: 409 sin resolución, aceptación transaccional 200 como draft, semana de nueve sesiones 2/2/3/2, mismos IDs en consulta de calendario y plan, tres sesiones anteriores conservadas, restauración bloqueada con solapamiento y restauración explícita posterior correcta.

La prueba visual **no se declara superada**. La herramienta detectó la ventana de Chrome pero detuvo Computer Use al no poder determinar la URL actual con suficiente confianza para aplicar su política. No se continuó con acciones de navegador ni se capturaron pantallas privadas. DOM, API y build no sustituyen esa validación.

Los servicios temporales de prueba se cierran al finalizar. Los servicios habituales del usuario no se reinician o detienen automáticamente. Los logs, fixtures y evidencias privadas están en `backups/block8-2b-1-validation`, fuera de los archivos de código/documentación a consolidar en un futuro.

## Cómo resolver personalmente el conflicto real

1. Reiniciar el backend habitual para cargar las rutas nuevas y recargar el frontend. No ejecutar Alembic: sigue siendo suficiente la 0029 ya aplicada. Mantener la configuración local y el flag de evaluación.
2. Abrir **el preview de nueve sesiones**, no los posteriores de ocho:

   `http://127.0.0.1:5173/calendar/planning/previews/<identificador-privado>`

   Fingerprint verificado: `<huella-privada>`.

3. Revisar la semana 21–27/12/2026: 2 natación, 2 bici, 3 carrera, 2 fuerza, tres dobles y fuerza de 40 minutos. El snapshot no se regenera al aceptarlo.
4. Pulsar **Aceptar plan**. Primero se consulta el conflicto; con el estado real verificado aparece el borrador `<identificador-privado>`, periodo 07/11/2026–16/10/2027.
5. Leer las consecuencias. La lectura real final contó **250 sesiones**, de las cuales **124** están dentro del nuevo horizonte, **27 antes y 99 después**; hay **3 sesiones vinculadas**, ninguna dentro de ese horizonte. Los recuentos se recalculan al abrir el diálogo y podrían variar si el usuario modifica sus datos.
6. Si se quieren mantener visibles las 99 sesiones posteriores y las 27 anteriores en el calendario, elegir **Mantener el plan anterior y cancelar**. Este incremento no soporta reemplazo parcial; no confirmar archivado completo esperando un recorte.
7. Solo si se desea archivar todo el borrador, marcar las dos autorizaciones y pulsar **Archivar y aceptar como borrador**. Esta es una operación manual real del usuario; no se ha ejecutado durante la implementación.
8. La ficha resultante mostrará estado **Borrador**. Volver a Calendario y comprobar Mes/Año/Lista, especialmente 21–27/12. No hace falta activarlo para que sus sesiones aparezcan con la política actual. El plan activo antiguo de septiembre–octubre sigue existiendo; cualquier activación posterior mantiene su guard de conflicto existente.
9. Si el servidor informa de cambios, revisar los nuevos datos y confirmar otra vez. No se archiva nada como paso separado antes de aceptar.

Si se necesita arrancar desde CMD:

```bat
cd /d "%USERPROFILE%\Documents\New project\trathlon-coach\backend"
set "TC_PLANNING_EVALUATION_ENABLED=true"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En otra ventana, tras detener la instancia habitual anterior si ocupa 5173:

```bat
cd /d "%USERPROFILE%\Documents\New project\trathlon-coach\frontend"
set "VITE_API_BASE_URL=http://127.0.0.1:8000"
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

## Archivos

Backend modificado: schemas y rutas de `planning_previews`, `application/planning_preview.py`, `application/training_plan_lifecycle.py`, prueba anterior `test_planning_preview_api.py` ampliada para el detalle 409. Nuevas pruebas: `test_plan_conflict_resolution.py`, `test_plan_conflict_api.py`, `test_plan_conflict_concurrency.py`.

Frontend modificado: `types/planning.ts`, `services/apiClient.ts`, `PlanningFlowPages.tsx`, `TrainingPlanPage.tsx`, `CalendarPage.tsx`, `planningFormat.ts`. Nuevos: `PreviewAcceptance.tsx`, `previewAcceptance.css`, `planningEvents.ts`, `PreviewAcceptance.test.tsx`, `PlanningRefresh.test.tsx`, `PlanningPeriod.test.tsx`.

Se conserva el trabajo pendiente de 8.1/8.2/8.2B y los cambios ajenos. El diff propio de `PlanningFlowPages` sustituye el control de aceptación, identifica correctamente el estado y expone las dos fechas opcionales del contrato existente; no reescribe el trabajo anterior de preferencias. La comprobación de preservación revierte en memoria exactamente esas adiciones del generador y los listeners propios del calendario para verificar el contenido anterior. No hay migraciones ni cambios en dominios deportivos.

Cierre verificado: 705 de los 716 archivos inventariados permanecen idénticos. Las 11 modificaciones autorizadas y los diez archivos nuevos se enumeran arriba. El backend coincide byte a byte con la copia que superó la suite completa; se restauraron los metadatos de compilación generados. HEAD conservado e índice vacío. La lectura real final mantiene el preview correcto en pending y el plan bloqueante en draft. Los servicios sintéticos se cerraron y los habituales no se tocaron.
