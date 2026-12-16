# 8.2B — Migración controlada y preparación de prueba local

Fecha: 11/12/2026, Europe/Madrid. Migración autorizada por el usuario tras verificar backup y ensayo aislado. No se modifican políticas de carga/volumen ni se implementa 8.3.

## Resultado de la intervención

- Destino efectivo confirmado por configuración y conexión: `localhost:5432/triathlon_coach`, PostgreSQL 18.4, servidor loopback IPv6. Nunca se imprimió la URL efectiva con autenticación ni se incluyeron credenciales en comandos de conexión o informes.
- Antes: `0028_frequency_intent`. Único head y único paso pendiente: `0029_planning_observation`.
- Después: `0029_planning_observation`; ninguna migración adicional pendiente en el árbol revisado.
- Dos tablas nuevas, vacías; sin backfill, modificación de columnas anteriores ni reescritura de previews.
- No se generaron ni aceptaron planes, no se guardaron preferencias y no se modificaron planes activos.
- No se activaron el calendario experimental o Strength Timing. Sin cambios de código de producto, staging, commit o push. HEAD sigue siendo `a913c30e186f1ffc534757019588c4af299832ea`; índice vacío.

Se revisaron la entrega 8.2B, revisión 0029, env/configuración Alembic, modelos auxiliares, settings, API, productor de evidencia, formulario y panel. `env.py` toma la conexión de Settings y no debe considerarse que el valor de ejemplo de `alembic.ini` determina el destino. La operación utilizó la conexión efectiva comprobada.

## Alcance exacto del esquema

| Tabla | Columnas | Vínculo |
|---|---|---|
| `planning_preference_frequencies` | `preference_version_id UUID PRIMARY KEY`, `frequencies JSONB NOT NULL` | FK a `athlete_planning_preference_versions.id`, `ON DELETE CASCADE` |
| `planning_preview_evidence` | `preview_id UUID PRIMARY KEY`, `payload JSONB NOT NULL` | FK a `training_plan_previews.id`, `ON DELETE CASCADE` |

No se añaden defaults artificiales, datos históricos ni índices adicionales fuera de los correspondientes a las claves primarias. Las cascadas eliminan únicamente la fila auxiliar cuando se elimina su padre; crear las tablas no elimina nada.

La migración **no es necesaria para arrancar** el backend actualizado o consultar previews antiguos. La detección de tablas permite esas rutas anteriores. Sí es necesaria para persistir la composición personalizada y conservar evidencia para evaluaciones posteriores. Sin tabla, guardar esa composición devuelve conflicto explícito; no se descarta silenciosamente.

La evidencia se captura durante generación, se vincula a atleta/contexto/plan/artefacto y valida sus referencias. No entra en el artefacto fingerprinted, no alimenta planificación o aceptación y no reconstruye intenciones históricas. Se utiliza savepoint para aislar fallos. Con la tabla instalada se captura también si el panel está desactivado; el flag controla la consulta observacional, no la retención del snapshot. Los previews anteriores no se enriquecen retrospectivamente.

## Copia privada y verificación

Ubicación fuera del repositorio, con ACL Windows restringida a la identidad actual:

```text
%USERPROFILE%\.codex\private-backups\tricoach-8-2b-20261211T154703Z
```

| Archivo | Bytes | SHA-256 |
|---|---:|---|
| `triathlon_coach.dump` | 2176232 | `<huella-privada>` |
| `cluster-globals.sql` | 979 | `<huella-privada>` |

El dump custom incluye esquema y datos completos de la base; el archivo de globals conserva los objetos globales de roles. Estos archivos contienen información privada y permanecen fuera de Git. No se reproduce su contenido. `backup-manifest.json`, `archive-toc.txt`, `before.json`, `after.json`, `rehearsal.json` y `migration-result.json` documentan el procedimiento y resultados. Las copias preparatorias no verificadas no se presentan como punto de recuperación; el directorio indicado es el verificado.

Se exportó un snapshot PostgreSQL de lectura repetible para que el dump y las comprobaciones correspondieran al mismo estado. Se verificó el catálogo del archivo con `pg_restore --list` y se restauró con salida estricta y transacción única sobre una base temporal de nombre exclusivo. Se compararon todos los registros de las 36 tablas públicas mediante hashes ordenados de su representación completa, sus recuentos, columnas, defaults, claves, checks e índices. Se comprobaron también los 12 previews congelados. La base temporal se eliminó al terminar.

PostgreSQL 18 reescribe al restaurar ciertos casts de arrays varchar→text, tanto en checks como en predicados de índices parciales. Se identificaron las expresiones concretas; el verificador de restauración normaliza exclusivamente ese cambio sintáctico equivalente. No se ignoran constraints. Se conserva además un hash bruto independiente del esquema para exigir identidad estricta antes/después de la migración real.

En la copia restaurada se ensayó la secuencia **upgrade 0029 → downgrade 0028 → upgrade 0029** usando el mismo env y comandos Alembic. Se conservaron todos los registros y las estructuras originales, y se verificó la creación/eliminación exacta de las dos tablas auxiliares.

La aplicación real se realizó en una transacción externa, con bloqueo de escritura de las tablas anteriores, timeout de bloqueo y de sentencia. El env Alembic se vinculó a esa conexión ya verificada; se ejecutó el comando de upgrade con destino explícito 0029. Se exigió igualdad con la copia antes de ejecutar DDL y se verificó la integridad antes del commit. Cualquier fallo en esa transacción habría revertido tanto DDL como la revisión. Hubo una segunda comprobación READ ONLY tras el commit.

### Recuperación

No se ejecutó recuperación sobre la base habitual. El procedimiento completo está también en `RECOVERY-CMD.txt` dentro del directorio privado.

1. Detener backend, importadores y cualquier escritor antes de recuperar. Verificar los SHA-256 con `certutil -hashfile`.
2. Restaurar primero en **otra base**, creada desde `template0`, usando `pg_restore --single-transaction --exit-on-error`. Repetir las comprobaciones contra `before.json` y comprobar revisión 0028 y previews. Solo después decidir el cambio de conexión o sustitución controlada. No sobrescribir ni borrar automáticamente la base habitual.
3. El ensayo usó `--no-owner --no-privileges` para la base aislada. El archivo conserva propietarios y ACL: recuperarlos requiere los roles adecuados y revisar esa política; no ejecutar `cluster-globals.sql` indiscriminadamente sobre un clúster ya configurado.
4. Para deshacer exclusivamente el esquema auxiliar existe `python -m alembic downgrade 0028_frequency_intent` desde backend. Elimina las dos tablas y cualquier evidencia/composición que se haya guardado en ellas después de esta intervención. No restaura cambios posteriores de negocio ni sustituye el backup completo. No se ejecutó sobre la base real.

## Integridad posterior

Todas las filas y estructuras anteriores son idénticas a la copia, salvo el contenido esperado de `alembic_version`. Se incluyen cuentas, credenciales almacenadas, pertenencias, actividades, vínculos, preferencias, workouts, planes y previews. Los hashes se calcularon sin imprimir registros.

| Entidad | Recuento antes = después |
|---|---:|
| Usuarios | 4 |
| Deportistas | 3 |
| Pertenencias usuario/deportista | 7 |
| Actividades completadas | 1955 |
| Versiones de preferencias | 15 |
| Planes, incluidos sus estados | 2 |
| Sesiones planificadas | 273 |
| Workouts estructurados | 273 |
| Vínculos con actividad | 8 |
| Vínculos con fuerza manual | 1 |
| Previews almacenados | 34 |

Los **12 previews reales de referencia** conservan contenido y fingerprints. Además se leyeron los 12 mediante el loader del backend actualizado, en transacción READ ONLY. La evaluación resumida sigue siendo parcial donde no se conserva evidencia histórica; no se sustituyeron unknowns por cero. Las dos tablas auxiliares siguen vacías al finalizar.

## Backend, frontend y pruebas

- `TC_PLANNING_EVALUATION_ENABLED=true` confirmado; configuración real sin modificar.
- Backend existente en `http://127.0.0.1:8000`: `/health` y `/openapi.json` devuelven 200; el contrato servido contiene `discipline_sessions_per_week`.
- Frontend existente en `http://127.0.0.1:5173/`: HTTP 200. No se detuvieron ni reiniciaron los procesos del usuario.
- Smoke test adicional de la aplicación actual: health/OpenAPI 200 y las 12 lecturas verificadas. Su estado OAuth efímero se separó del estado real. No se hicieron POST de negocio.
- Reejecutadas ahora: **15 pruebas DOM** de composición personalizada y panel, todas correctas. El primer intento fue bloqueado por el sandbox al iniciar esbuild; el reintento con permiso de ejecución local pasó.
- La referencia automatizada 8.2B continúa siendo 2431 backend, 436 dirigidas, 412 frontend, build y compileall correctos, 70 pares protegidos idénticos. No se afirma haber repetido esas suites completas en esta intervención: no cambió código de producto.
- `git diff --check` correcto; HEAD e índice intactos.

La validación visual nueva **no está realizada**. Una respuesta HTTP y las pruebas DOM no sustituyen esa comprobación.

## Arranque desde CMD

Los puertos ya estaban ocupados por los servicios habituales. Si se desea reiniciar para asegurar recarga de configuración y módulos, usar Ctrl+C en sus terminales, no iniciar instancias duplicadas ni finalizar procesos ajenos.

Backend, primera ventana CMD:

```bat
cd /d "%USERPROFILE%\Documents\New project\trathlon-coach\backend"
set "TC_PLANNING_EVALUATION_ENABLED=true"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Frontend, segunda ventana CMD:

```bat
cd /d "%USERPROFILE%\Documents\New project\trathlon-coach\frontend"
set "VITE_API_BASE_URL=http://127.0.0.1:8000"
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

No hace falta volver a ejecutar Alembic. Mantener el modo de autenticación y las demás variables existentes; no se facilitan ni cambian credenciales.

## Prueba manual preparada

1. Abrir `http://127.0.0.1:5173`, iniciar sesión con la cuenta habitual y seleccionar el deportista correcto.
2. Ir a **Calendario** (`/calendar`) → **Generar plan de entrenamiento** (`/calendar/planning/new`). Seleccionar Infinitri Burriana, **05/06/2027**, comprobando sus segmentos 1,9 km / 84 km / 21,1 km.
3. En **Modo de planificación**, elegir **Frecuencias personalizadas**: Natación 2, Ciclismo 2, Carrera 3, Fuerza 2. El total habitual se calcula como **9**, incluida la fuerza. Total y fuerza del resumen quedan de solo lectura y se editan desde los campos por disciplina.
4. Establecer máximo semanal 10 y máximo por día 2. Revisar disponibilidad en minutos y el máximo de sesiones de **cada día**: un máximo global de dos no permite dobles en una franja diaria limitada a una. Debe haber capacidad suficiente para los largos y para la suma de las sesiones dobles.
5. Marcar lunes en **Días preferidos de descanso**. **Día de tirada larga: Sábado**. **Día de bici larga: Domingo**. No son restricciones hard nuevas. Los largos consecutivos pueden conservar el aviso legítimo de separación.
6. Confirmar **He revisado estas preferencias y quiero usarlas para este preview** y pulsar **Generar vista previa**. No es necesario pulsar Guardar preferencias para probar: el request puede transportar la composición. Guardar preferencias sería una acción manual real separada.
7. En la previsualización, comprobar una semana BASE completa —por ejemplo 14–20/12/2026 si pertenece al horizonte—, composición, lunes libre, largos y capacidad. No confundir la primera semana parcial o taper con una semana BASE completa. La evidencia nueva debe permitir previstas/construidas/asignadas/no asignadas cuando sea válida.
8. En **Evaluación del plan**, pulsar **Ver evaluación del plan**, elegir semana y **Consultar semana**. Distinguir resumen del horizonte y datos semanales, calidad LOW, limitaciones y desviaciones. No pulsar Aceptar plan.

El formulario permite introducir todos estos valores; está confirmado por inspección y pruebas DOM 2/2/3/2. En la copia de referencia 8.2B esa configuración fue viable con nueve sesiones y lunes libre. La nueva generación usa el contexto actual: no se promete reproducir exactamente minutos o carga si han cambiado historial, disponibilidad o fecha. Si no cabe, debe mostrar el conflicto, no una reducción silenciosa. Generar el preview manualmente sí crea un nuevo registro y, ahora, su evidencia auxiliar; no acepta un plan ni convierte sesiones individuales bici/carrera en brick.

## Discrepancia de carga: causas y decisiones pendientes

### Lo demostrado

El presupuesto histórico se estima desde bandas no solapadas de 7/28/42/90 días, con baseline robusto, fase, progresión, descarga y capacidad. En los contextos analizados el baseline era 206,46 puntos combinados; no había `robust_load_per_minute` respaldado. Cambiar frecuencia no recalcula ese baseline ni crea una conversión independiente a minutos.

La asignación reparte el mismo presupuesto por cuotas y pesos de roles; dividir puntos entre más sesiones no reduce automáticamente sus duraciones. Los minutos siguen historial, rol, fase, topes y progresión de largos. Los extras de bici tenían 60 minutos, tempo 45, natación 35 y fuerza legacy 35. El Volume Intent explícito materializa esas reglas previas: **no es un objetivo top-down independiente de minutos obtenido del presupuesto**. En NULL observa y conserva la ruta legacy; en explícito tiene autoridad sobre duración de resistencia.

El estimador recorre hojas y repeticiones una sola vez. Usa potencia relativa a FTP en bici; ritmo relativo al umbral en carrera; ritmo relativo a CSS en natación; esfuerzo percibido prescrito en fuerza cuando es válido; y los fallbacks de duración existentes si falta referencia compatible. Agrega límites y el valor representativo existente. Tiempos inferidos de distancia y esfuerzo prescrito degradan calidad. Compartir la etiqueta puntos no acredita equivalencia fisiológica entre deportes y métodos ni certeza para imponer el 15 %.

P3 original, 14–20/12: presupuesto/asignación **212,65**, 590 minutos, estimación **508,08**, diferencia **+295,43 / +138,93 %**, LOW. Los largos solos sumaban 223,78; con dos fuerzas, 293,78. Con esos workouts y estimadores fijos, mover fechas o repartir de otra manera los mismos puntos no cierra la igualdad. No se encontró doble contabilización ni error de unidad en esos tres casos. No se demuestra sobrecarga fisiológica real.

La selección automática predominante de bici procede de cuotas y `share/(count+1)`, no de un sesgo accidental probado por orden de plantillas. Cambiarla universalmente tampoco resuelve por sí solo el presupuesto: la referencia personalizada 2/2/3/2 obtuvo 553 minutos y 524,15 puntos LOW, frente a 212,65. Menos minutos no garantiza menos puntos al cambiar deportes, roles y métodos.

### Defectos corregidos en 8.2B

- Natación corta que producía bloques negativos o no cabía en la prescripción: ajuste con mecanismos existentes, sin alterar el total prescrito. Se evita interpretar RPE como referencia CSS cuando no hay CSS.
- Campos legacy anulables omitidos en JSON que impedían leer ciertos previews sin historial: defaults desconocidos `None`, sin convertirlos en cero.
- Avisos NULL heredados de una fecha provisional: se recalculan en previews nuevos usando la regla existente y fechas finales. P1 viernes/domingo deja de anunciar el sábado provisional; P3 sábado/domingo conserva su aviso legítimo.
- Evidencia generada pero no conservada o referencias ambiguas: almacenamiento auxiliar vinculado para previews futuros, sin backfill ficticio.
- Presentación de unidad, calidad, métodos, ausencia de objetivos comparables y conflictos; sin ocultar desviaciones ni cambiar el guard de aceptación.

Estas correcciones no aportan la política deportiva que falta entre presupuesto histórico, frecuencia y volúmenes. La discrepancia numérica permanece, documentada y visible.

### Alternativas a decidir, sin implementación ahora

| Alternativa | Ventaja | Limitación / decisión necesaria |
|---|---|---|
| Mantener presupuesto como referencia diagnóstica y prescripción por frecuencia/volumen | Conserva intención deportiva y evita simular precisión con estimadores LOW | No garantiza igualdad con el presupuesto; decidir explícitamente autoridad y significado del conflicto, sin debilitar automáticamente aceptación |
| Presupuesto como límite de diseño, con conversión validada por disciplina y ajustes mediante Volume/Session Intent | Permite buscar una prescripción que respete un límite de carga respaldado | Faltan calibración y conversiones; puede ser inviable con frecuencia, largos y mínimos. Requiere prioridades y salida explícita de inviabilidad; no recortes globales arbitrarios |
| Objetivos de volumen independientes por deporte/fase como autoridad y carga como verificación | Minutos/distancia y progresión resultan trazables sin convertir puntos heterogéneos directamente | Hay que definir y validar esos objetivos; no garantiza el presupuesto histórico. No significa aumentar el presupuesto para hacerlo coincidir |
| Política jerárquica híbrida: mínimos/objetivos de volumen, carga calibrada y prioridades de sesiones | Explicita compromisos y conflictos entre frecuencia, largos, capacidad y carga | Mayor complejidad; requiere elegir qué es hard, qué es preferencia y cuándo se permite ajuste. Sin pesos o fisiología inventados |

La decisión pendiente es **qué magnitud tiene autoridad y con qué evidencia comparable se permite modificar una sesión**. Después podrán contrastarse opciones con los contratos existentes y casos de referencia, antes de activar cambios. No se ha aumentado presupuesto, reducido duraciones o cambiado política en esta intervención.
