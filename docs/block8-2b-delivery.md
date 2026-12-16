# Bloque 8.2B — Validación real y correcciones de planificación

## Resultado y límites

Se implementan frecuencias habituales personalizadas, conservación de evidencia de generación, mejoras de presentación y una corrección reproducible de natación corta/sin CSS. Las rutas protegidas conservan sus resultados. En las tres pruebas originales se conservan sesiones, fechas, minutos y cargas; P1 corrige únicamente avisos de fechas finales en previews nuevos. Los casos defectuosos de construcción tienen cambios intencionados. No se recortan duraciones prescritas ni se aumenta el presupuesto para hacer desaparecer discrepancias.

**La discrepancia numérica de carga sigue existiendo.** El defecto corregido es su tratamiento informativo y la pérdida de evidencia consultable; no se afirma haber creado una conciliación deportiva nueva. Convertir presupuesto histórico en límites de minutos por disciplina requiere una política respaldada que hoy no existe. No se inventa esa decisión.

El usuario confirmó la validación manual del 8.2. Para el diseño nuevo del 8.2B, el intento de acceso volvió a devolver `The browser access host is unavailable`, sin navegadores controlables. No se declara superada su validación visual. Hay pruebas DOM, API real con fixture en memoria e instrucciones de reproducción, diferenciadas de una comprobación visual.

Rama `sprint-0.8a-authentication`; HEAD `a913c30e186f1ffc534757019588c4af299832ea`. Se mantienen pendientes 8.1/8.2 y cambios ajenos. Sin staging, commit o push. No se desarrolla 8.3. No se aceptan planes reales, se modifican planes activos ni se guardan preferencias reales durante las pruebas.

## Fuentes y reproducción de las tres pruebas

Se revisaron las entregas 8.1/8.2, preparación del 8, cierres 6/7, contratos e implementación de Weekly/Session/Volume/Strength Intent, Prescribed Load, builder, distribución, preferencias, preview/API, aceptación e integración observacional.

Las lecturas reales se hicieron con `REPEATABLE READ READ ONLY`, verificación de `transaction_read_only=on` y rollback. Las capturas permanecen privadas en `backups/block8-2b-validation`. No se llamó a generate/accept contra esa base. Se contrastaron versiones guardadas anteriores a cada preview y se reconstruyó el contexto con el payload que usa el frontend: horizonte automático, no un horizonte explícito deducido del resultado. **Los tres contextos coinciden en fingerprint con sus previews**; no se da por probado el payload solo por proximidad temporal de las preferencias.

| Caso | Frecuencia efectiva | Máximo semanal/diario | Fuerza | Largos carrera/bici | Horizonte | Entrenamientos asignados |
|---|---|---|---:|---|---:|---:|
| P1 | NULL, automática | 6 / 2 | 2 | viernes / domingo | 45 semanas | 228 |
| P2 | 6 explícitas | 7 / 2 | 1 | viernes / domingo | 26 semanas | 155 |
| P3 | 9 explícitas | 10 / 2 | 2 | sábado / domingo | 26 semanas | 231 |

Los tres tienen lunes preferido libre. Los totales excluyen competición: hay además un marcador competitivo por horizonte. P1 y P2/P3 no son un experimento donde cambie solo la frecuencia: difieren también el conjunto/horizonte de objetivos y los topes de largos. Se reprodujo primero el contenido completo de los tres artefactos con la ruta histórica en memoria, con igualdad de JSON canónico y fingerprints. Después se verificó la corrección autorizada de avisos de nueva generación: solo P1 cambia sus avisos y el fingerprint del nuevo artefacto; todas las sesiones, fechas, workouts, cargas y fingerprint de receta permanecen iguales. P2 y P3 conservan también el artefacto completo. Ningún preview real existente se reescribe. El orden de claves de JSONB no se presenta como diferencia funcional ni como identidad de una serialización no normalizada.

## Rutas realmente activas y cobertura

- **P1 NULL:** `_frequency` legacy resuelve las necesidades antes de colocarlas. Weekly/Session Intent sí se generan como observación; no son autoridad estructural. No se conserva `structural_planning` en el artefacto. Coherent Volume no toma autoridad en esta rama. El informe de intención antes existente se perdía al terminar la solicitud.
- **P2/P3 explícitos:** Weekly/Session Intent son autoridad estructural, se construyen workouts por intent y Volume Intent tiene autoridad sobre duración de resistencia. La composición e intenciones se conservan en `structural_planning`.
- El adaptador 8.2 ya recuperaba seis previstas/construidas/asignadas y cero no asignadas en la semana de P2. En P3 recuperaba nueve previstas/asignadas y cero no asignadas, pero no podía certificar construidas por la ambigüedad entre varias bicis equivalentes. No todos los previews tenían la misma ausencia de información.
- No existe un target universal independiente de minutos top-down. El Volume Intent actual proyecta las reglas previas de duración desde abajo; no convierte cuotas de puntos en cuotas de minutos. Fuerza conserva duración legacy y timing shadow.

La integración nueva captura evidencia solo durante generación, con los contratos existentes del bloque 7. Un preview anterior sin esa captura mantiene sus limitaciones; no se reconstruye retrospectivamente una intención ficticia.

## Traza de carga y causas demostradas

El presupuesto parte de bandas históricas no solapadas de las ventanas 7/28/42/90 días. En estos contextos el baseline es **206,46 puntos combinados**, mediana robusta de muestras 39,18; 194,40; 218,51; 412,15, con confianza histórica MEDIUM. El presupuesto usa progresión/fase, descarga, horizonte parcial y capacidad existentes. No depende directamente de elegir cinco, seis o nueve sesiones. `robust_load_per_minute` es **desconocido**: no hay una conversión independiente respaldada desde ese presupuesto a minutos.

Las cuotas de disciplina proceden de tiempos relativos de segmentos, prioridad/proximidad de objetivos y ajuste acotado por frecuencia histórica; fuerza usa su reserva histórica. Para P3, semana 14–20/12: carrera 58,98; bici 95,39; natación 24,50; fuerza 33,78, total **212,65**. Dentro de cada deporte se reparte con los pesos existentes: largo 1,35; tempo/umbral/intervalo 1,10; resto 1,00, con redondeo residual conservando el total.

Las duraciones siguen historial, valores por rol, progresión de largos, topes de objetivo, suelo y reglas de fase/disponibilidad. Las sesiones adicionales de bici heredan 60 minutos del rol; no se acortan al dividir su asignación de puntos. Carrera tempo conserva 45, natación técnica 35 y fuerza legacy 35. Los largos de P3 están limitados a 94 y 166 minutos por las reglas existentes. En P1 el tope de carrera es 120 y la traza produce 110: no debe atribuirse esa diferencia únicamente a frecuencia.

El builder materializa esas prescripciones. Prescribed Load recorre hojas y repeticiones una sola vez con calculadores existentes: potencia/FTP, ritmo/umbral, CSS y fuerza/esfuerzo percibido. Los intervalos/métodos y las duraciones estimadas de algunos bloques degradan calidad a LOW aunque su cobertura temporal sea COMPLETE. En las tres pruebas originales no se encontró doble contabilización ni error de unidad en ese estimador. El caso adicional sin CSS sí reveló una confusión de unidades en construcción, descrita a continuación; no se cambian las fórmulas de carga.

Presupuesto histórico y estimación usan el agregado existente de puntos; mezclar métodos deportivos no demuestra equivalencia fisiológica entre disciplinas. Las diferencias son diagnósticas. La calidad LOW no permite certificar el 15 %, sobrecarga real o una compensación automática. El guard de aceptación existente permanece intacto.

## Comparación individual de P3, 14–20 de diciembre

| Sesión independiente | Minutos | Asignación | Estimación existente | Diferencia |
|---|---:|---:|---:|---:|
| Bici resistencia 1 | 60 | 21,93 | 40,55 | +18,62 |
| Carrera tempo | 45 | 26,48 | 52,65 | +26,17 |
| Fuerza 1 | 35 | 16,89 | 35,00 | +18,11 |
| Natación técnica | 35 | 24,50 | 40,00 | +15,50 |
| Bici resistencia 2 | 60 | 21,93 | 40,55 | +18,62 |
| Fuerza 2 | 35 | 16,89 | 35,00 | +18,11 |
| Bici resistencia 3 | 60 | 21,93 | 40,55 | +18,62 |
| Carrera larga | 94 | 32,50 | 108,87 | +76,37 |
| Bici larga | 166 | 29,60 | 114,91 | +85,31 |
| **Total** | **590** | **212,65** | **508,08** | **+295,43 (+138,93 %)** |

Los tres entrenamientos de resistencia son sesiones distintas, no copias contadas dos veces. El agregado por deporte explica la diferencia: bici +141,17; carrera +102,54; fuerza +36,22; natación +15,50. Son identidades aritméticas del estimador, no atribuciones causales fisiológicas.

Los dos largos ya suman 223,78 puntos estimados; con las dos fuerzas, 293,78, frente a 212,65 de presupuesto. Con esos minutos, targets y métodos fijos, redistribuir la asignación o mover fechas no puede cerrar la igualdad del estimador. Identifica el conflicto entre esos resultados prescritos y presupuesto; no demuestra una imposibilidad fisiológica ni autoriza a eliminar o acortar sesiones sin una política respaldada.

## Selección automática y variedad

La composición 1 natación / 4 bici / 2 carrera / 2 fuerza procede del algoritmo explícito: reserva fuerza, siembra cada deporte activo y asigna extras por `share/(count+1)`, con desempates estables por cuota y nombre. Las cuotas aproximadas de P3 son 0,45 bici, 0,28 carrera, 0,12 natación y 0,15 fuerza. No se demostró un sesgo por el orden de plantillas; por ello no se altera automáticamente esa política ni se la presenta como una prescripción deportiva ideal para todos los triatletas.

La repetición de sesiones BASE se explica por la familia/rol disponible, el tipo de fase, historial y duraciones habituales de roles adicionales. Sí existen progresión, descarga, taper y variantes del builder; no se añade variedad meramente estética. Queda pendiente decidir si las cuotas de carga deben seguir determinando frecuencia automática: cambiarlo necesita una política deportiva respaldada, no otra distribución fija inventada.

La separación de claves también se comprueba: largos sábado y domingo quedan contiguos y activan la regla blanda existente. Mantener ambos días preferidos no elimina esa incompatibilidad de preferencias. No se borra el aviso ni se modifica su separación. Se conserva la independencia de bici/carrera, sin convertirlas en brick, y las dobles compatibles, capacidad en minutos y máximo diario.

## Defecto adicional demostrado: natación corta y CSS ausente

La generación completa de un atleta sintético sin referencias devolvía 422. Se reprodujo una hoja con `seconds=-100`: el catálogo imponía al menos dos repeticiones aunque no cupieran. Además, una rama SPECIFIC de SWIM_AEROBIC podía usar `threshold_target.minimum` como multiplicador de ritmo aun cuando el target era RPE, y anunciar series CSS sin tener esa referencia. Es un error técnico de unidades, no una política deportiva que haya que inventar.

Ahora las series CSS requieren una referencia CSS positiva y un target porcentual compatible. Sin ella se reutiliza el fallback de natación ya existente. Si el catálogo no cabe, se reutiliza `_quality_steps`, la política de ajuste temporal ya utilizada para sesiones cortas, conservando el target resuelto y el total prescrito. Se conserva el aviso existente `WORKOUT_TEMPLATE_MINIMUM_CONSTRAINT` y las decisiones de ajuste. No se convierte RPE en ritmo, se crean tiempos desde el presupuesto o se alarga la sesión para forzar series.

La validación añade 36 combinaciones de cuatro roles, tres duraciones y CSS ausente/110/180, más un caso que comprueba que no se anuncia una serie CSS sin referencia. Las hojas son positivas, la duración coincide exactamente con la prescrita y el resultado es determinista. Las sesiones cuyo catálogo ya cabía no toman este fallback. Esta corrección no modifica fuerza, sus tiempos legacy o el distribuidor.

## Frecuencias personalizadas

Campo opcional del contrato existente: `PlanningPreferences.discipline_sessions_per_week`. Ausencia/NULL conserva el comportamiento y la identidad canónica anteriores. El modo automático continúa siendo el predeterminado.

La composición debe sumar la frecuencia total, respetar el máximo semanal y coincidir con la preferencia de fuerza. Se rechazan negativos, fracciones, deportes no soportados o incompatibles con el objetivo. Se mantiene la obligación previa de incluir deportes activos en semanas completas. Los controles se adaptan a los segmentos del objetivo (triatlón, duatlón, acuatlón y modalidades simples soportadas).

Son preferencias habituales, no límites hard nuevos. Una semana BASE completa viable conserva exactamente la composición. Para horizontes parciales se mantiene el total prorrateado existente y se reparte mediante restos mayores sobre las cantidades solicitadas; no se redondea cada disciplina independientemente creando sesiones adicionales. En taper se conserva el límite existente de fuerza y se resuelve el resto de la composición, con trazas por deporte. No se inventa una nueva periodización, regla de recuperación o política fisiológica.

Los límites de capacidad no reescriben silenciosamente el intent: se conservan sesiones construidas/no colocadas y avisos cuando no caben. La interfaz distingue frecuencia habitual, máximos, disponibilidad, descansos y largos. El total personalizado se calcula desde los campos; los botones y campos reciben estilos coherentes y foco visible.

**Referencia solicitada:** con la copia autorizada del contexto de P3, la semana BASE completa obtiene 2 natación, 2 bici, 3 carrera y 2 fuerza: nueve sesiones, lunes libre, largos sábado/domingo, máximo dos al día. Volumen **553 min**, presupuesto/asignación **212,65**, estimación **524,15 LOW**, desviación **+146,48 %**. Se cumplen composición y colocación; sigue sin certificarse coherencia con presupuesto bajo los métodos actuales. Menos minutos no implica necesariamente menos puntos al cambiar deportes/roles. El aviso de claves se conserva.

## Evidencia mínima y persistencia

Diseño previo en `block8-2b-storage-design.md`. Migración aditiva **0029**, probada solo en PostgreSQL desechable. **No se ha aplicado sobre la base real.**

- `planning_preference_frequencies`: composición por versión de preferencias; idempotencia, vuelta a automático y FK con cascada.
- `planning_preview_evidence`: informe de intención capturado por el productor y referencias intent/workout; FK al preview. Vinculación por atleta, contexto, plan, artefacto y fingerprint del snapshot. Los asignados se referencian por índice y fingerprint; solo los construidos no asignados requieren contenido adicional.

No se introduce evidencia en el artefacto protegido. Se reutilizan PlanningIntentShadowReport, IntentBuildSnapshot y los cuatro evaluadores. Se validan ámbito, horizonte, referencia de workout, partición y conteos. Un snapshot incorrecto devuelve error informativo; no afecta al preview o aceptación. La captura usa savepoint y registra únicamente clase de error si falla.

Antes de aplicar la migración, automático y previews anteriores siguen operativos. Guardar composición personalizada sin tabla devuelve conflicto explícito; generar un preview con preferencias en el request sigue disponible. La conservación durable de evidencia nueva necesita la tabla. No se ejecuta DDL al arrancar. La retención sigue la vida de la versión/preview; no hay caché nueva, reconstrucción de contexto o almacenamiento de actividad adicional.

Con la tabla instalada se captura evidencia al generar previews nuevos, también si el panel está desactivado, para permitir una consulta posterior. No se ejecutan evaluadores durante esa captura. Desactivar el flag no elimina preferencias/snapshots ni deshabilita la captura; este efecto de almacenamiento forma parte del diseño pendiente de revisión antes de migrar la base real.

## Presentación y cobertura recuperada

La prueba de generación legacy sin historial mostró otra pérdida concreta: `exclude_none=True` omitía campos anulables de reconciliación que después se exigían al leer el preview. Se corrigen sus defaults a `None`; no se rellenan con cero, no se cambian fórmulas o contenido, ni se escribe un backfill. Una regresión comprueba la ida y vuelta del JSON legacy, el presupuesto/asignación desconocidos y el fingerprint conservado. La verificación de lectura/aceptación sigue reconstruyendo la conciliación desde los workouts y presupuesto verificados.

El panel separa horizonte, semana, disciplinas, duración/volumen, carga, observaciones y limitaciones. Usa tarjetas, bordes deportivos, campos/botones propios, responsive y etiquetas accesibles. Agrupa la explicación del símbolo «—»: desconocido o sin objetivo comparable, nunca cero. La semana informa fase, días de horizonte y frecuencia habitual. La carga muestra calidad, unidad y explicación desplegable de métodos y límites de comparabilidad.

En previews **nuevos con captura**, P1 recupera las cinco previstas/construidas y cero no asignadas de la semana de referencia; P3 recupera nueve construidas sin confundir sus roles repetidos. Los totales de los tres horizontes se vinculan a las intenciones capturadas. Los previews reales antiguos no se modifican ni reciben esa captura retrospectiva. P1 antiguo conserva sus unknowns; P2 mantiene la evidencia ya válida; P3 antiguo conserva la ambigüedad de construcción donde corresponda.

Autenticación, capabilities y aislamiento multiatleta siguen siendo los existentes; se comprueba propiedad antes de consultar evidencia. No hay un endpoint público para escribir snapshots. El flag `TC_PLANNING_EVALUATION_ENABLED` conserva su función observacional y su default false; el opt-in manual del usuario no se modifica.

## Validación final

- **2.431 backend**, ocho advertencias previas: referencia 2.366 + 64 pruebas nuevas de integración y límites + una migración aislada. Pasada final: 2.431 superadas en 441,54 s (7 min 21 s).
- **436 dirigidas**: las 372 anteriores y las 64 nuevas, superadas en 100,79 s; la migración adicional se ejecuta en la suite completa con PostgreSQL aislado.
- **412 frontend**: 407 anteriores + cuatro de preferencias + una de explicación de métodos. Build TypeScript/Vite correcto, 117 módulos.
- Cinco escenarios, **239 semanas**, **70 pares protegidos idénticos byte a byte**, 231 EQUAL, cinco BETTER, tres WORSE; cero activaciones.
- Seis modalidades sintéticas y 42 semanas; cuatro comparaciones/oráculos existentes correctos; oráculos exhaustivos incluidos en las pruebas dirigidas.
- Cohorte protegida de fuerza: **468 partial, cero elegibles, cero activaciones y duración legacy intacta**.
- `compileall`, UTF-8 y `git diff --check` correctos. Índice vacío y HEAD conservado.

Se preservan las rutas anteriores sin personalización y todos los artefactos protegidos. Las diferencias intencionadas son: composición cuando se solicita la opción nueva; información observacional con evidencia válida; avisos finales de nuevos previews NULL; ajuste de bloques de natación corta/sin CSS que no cabían en la duración prescrita; lectura correcta de valores legacy desconocidos; metadatos/explicaciones y estilos. No se actualizan snapshots protegidos para acomodar cambios arbitrarios.

Las pasadas preparatorias detectaron el inventario de las dos tablas nuevas y una parametrización SQL incorrecta del fixture de migración, corregidos antes de la suite final. Un fallo de AppShell no se reprodujo al ejecutar sus 24 pruebas aisladas; la suite frontend final pasa sin modificar ese archivo. Una suspensión larga del equipo invalida el tiempo de una pasada dirigida preparatoria: no se usa como rendimiento productivo.

La API local real con fixture sintético en memoria confirma nueve previstas/construidas/asignadas, cero no asignadas, cero planes creados y preview pendiente idéntico. No equivale a validación visual. No se obtuvieron capturas nuevas.

También se generaron mediante POST y se consultaron mediante GET las tres variantes automáticas en la aplicación sintética: devuelven 201, conservan evidencia y asignan 5/6/9 entrenamientos en una semana BASE completa. Las preferencias guardadas del fixture no cambian: se pasan en el request. No se aceptaron planes y no se accedió a la base real para estas peticiones.

## Cómo arrancar y repetir las pruebas

### Aplicación habitual

Conserva tu configuración local y el flag que ya habilitaste. Reinicia backend para cargar el código actualizado. Desde `backend`:

```powershell
$env:TC_PLANNING_EVALUATION_ENABLED = "true"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En otra terminal, desde `frontend`:

```powershell
$env:VITE_API_BASE_URL = "http://127.0.0.1:8000"
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Reinicia los procesos existentes si ocupan esos puertos. En Calendario → Planificación verás el selector Automático/Personalizado, objetivos, límites y días preferidos. Abre previews reales existentes para comparar sus cifras; **no hace falta aceptar planes**. Generar previews o guardar preferencias en la cuenta real sí escribe datos y no se hizo durante esta validación.

La migración 0029 es necesaria para guardar composiciones y conservar la evidencia de previews nuevos. Revisa primero su diseño. Su aplicación a una base real requiere un paso autorizado separado; no se ejecutó aquí. Para una copia aislada verificada, el comando a revisar es `alembic upgrade 0029_planning_observation` usando exclusivamente su `TC_DATABASE_URL`. No lo ejecutes sobre la base habitual como parte de esta prueba.

### Prueba sin tocar la base real

Se entrega un lanzador privado de fixture en memoria en este workspace. No carga la configuración real ni conecta a PostgreSQL; usa la aplicación y rutas existentes, una identidad de desarrollo sintética y schema en memoria. Desde la raíz:

```powershell
backend\.venv\Scripts\python.exe -m uvicorn demo_app:app --app-dir backups/block8-2b-validation --host 127.0.0.1 --port 8128
```

En otra terminal, desde `frontend`:

```powershell
$env:VITE_API_BASE_URL = "http://127.0.0.1:8128"
npm.cmd run dev -- --host 127.0.0.1 --port 5188 --strictPort
```

En la raíz puedes obtener la URL efímera del preview:

```powershell
$fixtureId = (Get-Content backups/block8-2b-validation/demo.json -Raw | ConvertFrom-Json).preview_id
"http://127.0.0.1:5188/calendar/planning/previews/" + $fixtureId
```

Abre esa URL, pulsa Ver evaluación del plan y Consultar semana. Hay un preview sintético de nueve sesiones con evidencia vinculada; sus datos no son las cargas reales de las tres pruebas. En `/calendar/planning/new` puedes probar los cuatro campos personalizados y guardar preferencias **solo en esta base en memoria**. Para reproducir las tres configuraciones usa automático/NULL + máximo seis + fuerza dos; automático + total seis + máximo siete + fuerza una; automático + total nueve + máximo diez + fuerza dos. Después prueba personalizado 2/2/3/2, máximo diez, diario dos, lunes descanso y largos sábado/domingo. Revisa semanas completas, parciales y taper; no pulses Aceptar plan.

Detén ambos procesos con Ctrl+C. La base del fixture desaparece; los UUID cambian al reiniciar. Este servidor de prueba está limitado a loopback y no debe usarse como servidor real. Para volver a la aplicación habitual, reinicia frontend apuntando de nuevo a su API en 8000. Para ocultar evaluación, establece el flag en false, reinicia backend y recarga; no se eliminan planes o sesiones. Volver a Automático limpia la composición opcional en una nueva versión de preferencias; no requiere borrar versiones anteriores.

## Pendientes

Quedan: validación visual del diseño nuevo; revisión/aplicación separada de 0029 donde se autorice; y decisión deportiva/arquitectónica respaldada sobre presupuesto top-down, frecuencia, mínimos de rol y estimadores multideporte. No se oculta la discrepancia actual ni se promete cumplir simultáneamente condiciones cuya compatibilidad deportiva no está demostrada. Calendario experimental y Strength Timing permanecen desactivados.

## Corrección de avisos de fechas finales

En P1, la semana del 14/12 conservaba un aviso de separación para el sábado y otro de viernes preferido no disponible, aunque la carrera larga final estaba el viernes y la bici larga el domingo: cumplen los dos días de separación existentes. `refresh_generated_preview_warnings`, en la aplicación de generación, reutiliza `refresh_explicit_date_warnings` después de la distribución definitiva para la ruta NULL. No mueve sesiones ni cambia umbrales. La ruta explícita ya normalizaba sus avisos y se conserva. P3 mantiene el aviso real por largos sábado/domingo.

La comparación permite únicamente diferencias en avisos globales/semanales y en el fingerprint del nuevo artefacto P1, que incluye esos avisos. Todos los demás campos son idénticos. Los artefactos almacenados no se modifican. Dos pruebas verifican eliminación de avisos provisionales, conservación de otros diagnósticos, identidad de sesiones/receta y conservación de avisos reales. Los cinco replays protegidos ejercitan el núcleo histórico, sin esta normalización exclusiva de nueva generación en la aplicación; sus 70 pares siguen idénticos.

## Comparación semanal antes y después de la ruta automática

Los importes siguientes se verificaron en las capturas y sus replays. Antes y después son iguales: en estos tres contextos no cambian el estimador, el presupuesto ni el contenido automático. El primer intervalo es parcial. Puntos diagnósticos de calidad LOW, no carga fisiológica medida.

| Inicio | Presupuesto | P1 antes = después | P2 antes = después | P3 antes = después | Minutos P1 / P2 / P3 |
|---|---:|---:|---:|---:|---|
| 09/12/2026 | 147.47 | 327.28 | 325.23 | 400.78 | 354 / 373 / 468 |
| 14/12/2026 | 212.65 | 355.67 | 381.76 | 508.08 | 384 / 450 / 590 |
| 21/12/2026 | 218.85 | 387.90 | 394.46 | 519.18 | 413 / 453 / 593 |
| 28/12/2026 | 180.03 | 349.34 | 343.50 | 473.72 | 373 / 410 / 550 |
| 04/01/2027 | 229.79 | 377.46 | 368.63 | 493.75 | 403 / 435 / 575 |
| 11/01/2027 | 237.43 | 408.40 | 394.46 | 519.59 | 428 / 453 / 593 |
| 18/01/2027 | 243.62 | 397.33 | 379.24 | 503.48 | 424 / 450 / 590 |

## Rendimiento observado

TestClient local con copia autorizada de 26 semanas y SQLite en memoria; cinco solicitudes temporizadas por caso, más una sonda de memoria separada. CPU compartida con verificaciones, orden fijo y proceso caliente: no son SLA ni medidas de red o producción. Las cifras de memoria siguientes corresponden a esta integración, no al auditor offline.

| Caso | Mediana ms | Bytes de respuesta | Pico adicional trazado MiB | RSS antes / después MiB |
|---|---:|---:|---:|---|
| disabled | 28.567 | 118 | 9.36 | 170.10 / 170.36 |
| preview_disabled | 227.617 | 2309274 | 24.31 | 191.57 / 198.21 |
| enabled_discovery_no_evaluation | 27.85 | 116 | 9.36 | 197.27 / 197.28 |
| preview_enabled_no_evaluation | 256.114 | 2309274 | 24.40 | 196.76 / 202.05 |
| summary | 198.042 | 734 | 24.60 | 197.73 / 193.44 |
| selected_week_without_evidence | 1078.024 | 2291 | 30.75 | 191.93 / 202.36 |
| summary_with_evidence | 344.222 | 734 | 30.87 | 203.10 / 211.68 |
| selected_week_with_evidence | 1226.375 | 2276 | 41.67 | 208.15 / 224.41 |
| controlled_failure | 194.204 | 155 | 25.15 | 217.66 / 219.70 |

Disponibilidad y resumen no llaman a los cuatro evaluadores. Cada consulta semanal hace una llamada a cada etapa existente; repetir vuelve a evaluar porque no se introduce caché. Cargar el recurso separado repite la verificación existente del artefacto; conservar esa integridad tiene coste y se reconoce esa duplicidad. Con evidencia se validan también el informe y sus referencias. El fallo controlado devuelve ERROR tras verificar el preview, sin crear planes. Las aserciones HTTP comprueban que la semana repetida pasa de construidas desconocidas a nueve al disponer de captura válida.

El payload vinculado de P3 ocupa 1118916 bytes; en las tres capturas va de aproximadamente 818 a 1093 KiB. No se incluye en la respuesta pública. Dos solicitudes concurrentes al adaptador puro tardaron 2113.798 ms de pared, con salidas iguales y artefacto intacto. Es una prueba de dos hilos sobre evidencia inmutable, no throughput HTTP con una base compartida. RSS incluye intérprete, cliente, ORM y fixtures; el pico trazado es de una solicitud adicional excluida de latencia. No se deduce una fuga ni una confianza estadística de esos valores. La escritura PostgreSQL de captura no se ha medido como latencia productiva; solo se validaron funcionalmente sus transacciones en bases aisladas.

## Archivos cambiados respecto al inicio del 8.2B

Modificados:

- `backend/app/api/v1/routes/planning_preferences.py`
- `backend/app/api/v1/routes/planning_previews.py`
- `backend/app/api/v1/schemas/preview_evaluation.py`
- `backend/app/application/planning_preferences.py`
- `backend/app/application/planning_preview.py`
- `backend/app/application/preview_evaluation.py`
- `backend/app/db/models/__init__.py`
- `backend/app/domains/planning/contracts.py`
- `backend/app/domains/planning/prescribed_load.py`
- `backend/app/domains/planning/session_planning.py`
- `backend/app/domains/planning/workout_builder.py`
- `backend/tests/test_models.py`
- `frontend/src/features/calendar/PlanningEvaluationPanel.test.tsx`
- `frontend/src/features/calendar/PlanningEvaluationPanel.tsx`
- `frontend/src/features/calendar/PlanningFlowPages.tsx`
- `frontend/src/features/calendar/PlanningPreferencesForm.tsx`
- `frontend/src/features/calendar/planningEvaluation.css`
- `frontend/src/features/calendar/planningFormat.ts`
- `frontend/src/types/planning.ts`
- `frontend/src/types/previewEvaluation.ts`

Nuevos:

- `backend/alembic/versions/0029_planning_observation.py`
- `backend/app/application/planning_observation_storage.py`
- `backend/app/db/models/planning_observation.py`
- `backend/tests/test_planning_observation_migration.py`
- `backend/tests/test_planning_quality_integration.py`
- `docs/block8-2b-delivery.md`
- `docs/block8-2b-storage-design.md`
- `frontend/src/features/calendar/PlanningPreferencesCustom.test.tsx`

Los informes y fuentes anteriores 8.1/8.2, index.html, MonthlyCalendar y PlanningFlowPages.test.tsx se preservan. En PlanningFlowPages se conservan los cambios ajenos y el panel previo; solo se amplían validación y disciplinas del formulario. El inventario de modelos se amplia exactamente con las dos tablas, sin relajar sus demás aserciones. Los archivos privados de capturas, fixture y logs quedan fuera de esta lista de código/documentacion entregable.

Verificacion READ ONLY final: 12 previews reales conservan contenido y fingerprints, la base real sigue en 0028 y no contiene las dos tablas nuevas. El flag manual sigue habilitado. Ninguna escritura o aceptacion real fue ejecutada.

Cierre de preservación: 2.554 de los 2.574 archivos inventariados al inicio permanecen idénticos; las 20 modificaciones autorizadas y los ocho archivos nuevos se enumeran arriba. Se comprobó por reversión en memoria de las dos inserciones propias que los cambios ajenos de PlanningFlowPages se conservan byte a byte. El código backend entregado coincide con la copia que superó la suite completa. El servidor sintético temporal se cerró; no se detuvo el backend habitual.
