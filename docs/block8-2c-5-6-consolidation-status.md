# Cierre técnico de 8.2C.5 y 8.2C.6

Validación del 27/12/2026, base `590a504`, rama `sprint-0.8a-authentication`. Los resultados de esta revisión sustituyen las limitaciones de build y de ejecución de pruebas de la entrega inicial de 8.2C.6. Sin push, sin migraciones sobre la base de aplicación y sin modificar preferencias, previews ni planes reales.

## Build y regresión

- Node 24.18.0, npm 11.16.0, Vite 6.4.3 y Vitest 3.2.7. Copia de fuentes sin .env, con el lockfile y node_modules existentes. Se excluyeron los cambios locales ajenos de index.html, MonthlyCalendar, PlanningFlowPages y su prueba.
- Dentro del sandbox, TypeScript alcanzó la fase Vite y el subproceso de esbuild falló con spawn EPERM. Los plazos agotados en la entrega previa eran de la revisión de permisos. En la copia autorizada fuera del sandbox, `npm.cmd run build` ejecutó `tsc -b && vite build` con configuración estándar y minificación. Transformó 122 módulos. JS 479,97 kB, 138,75 kB gzip. Sin cambios de dependencias, scripts de build o configuración. No se usó el build alternativo anterior.
- En la primera separación se incluyó una etiqueta local de presupuesto sin su prueba. Falló una de 436 pruebas. Se recuperó en la copia la etiqueta original de HEAD, sin tocar las dos ediciones del usuario. Se repitieron el build y la suite completa. Resultado final de `npm.cmd test`, 436 de 436 en 54 archivos. Las siete pruebas locales adicionales de objetivos futuros no forman parte de los dos commits.
- Backend completo, **2535 pruebas únicas aprobadas** en cuatro grupos disjuntos de 881, 970, 678 y 6. Ninguna repetición en esta validación. Los seis casos de configuración se ejecutaron sin TC_DATABASE_URL para comprobar su propia precedencia. Los demás utilizaron autenticación development, URL sin base de aplicación y bases PostgreSQL de prueba. Se suministró un tmp_path único de trabajo por prueba por las restricciones de Windows. Sin cambios en las aserciones. Compileall de app y scripts y diff-check correctos.
- Cinco replays protegidos, 239 semanas y **70 pares idénticos byte a byte**. En la comparación histórica de 6.5 hubo 231 iguales, cinco mejores y tres peores. Ningún horizonte activado. Se conservaron los 468 casos parciales de fuerza sin elegibilidad temporal.
- Seis modalidades sintéticas, siete semanas cada una, cero pares exigentes próximos antes y después y cero bricks. Triatlón, duatlón, acuatlón, carrera, ciclismo y natación conservaron respectivamente 1674, 1603, 1225, 1090, 1171 y 647 minutos. En todas se mantuvieron las siete omisiones originales y las cinco semanas LOW y dos UNAVAILABLE.

## Validación de fechas

Se reconstruyó el corte del 26/12/2026 con transacción repetible de solo lectura y comprobación de huellas de contexto y artefacto del caso personalizado. Las variantes se calcularon en memoria. Cada comparación abarca 24 semanas. La propuesta solo es una simulación.

| Escenario | Pares V5 → propuesta | Días dobles | Pico diario min | Días dobles con largo V5 → propuesta | Sin asignar V5 | Bricks | Semanas con corte |
|---|---:|---:|---:|---:|---:|---:|---:|
| Burriana 9 | 22 → 2 | 70 | 118 | 22 → 2 | 0 | 0 | 22 |
| Hellín B + Burriana A, siete automáticas | 20 → 1 | 25 | 85 | 0 → 0 | 1 | 1 | 20 |
| Misma pareja, 1/2/2/2 | 20 → 1 | 26 | 85 | 0 → 0 | 0 | 1 | 20 |
| Jueves a domingo | 20 → 20 | 66 | 117 | 20 → 20 | 4 | 2 | 0 |

No hubo nuevos fallos duros, de identidad o de recuperación. Ninguna semana aumentó el máximo diario de minutos o la cantidad de dobles. Máximo dos sesiones, sin dos claves el mismo día. Cero pares exigentes cruzando las fronteras observadas. Se mantuvieron roles, frecuencias y minutos semanales. La cobertura por horizonte fue de 44 lados conocidos, dos parciales y dos desconocidos. Se conservaron cuatro semanas originales por cobertura incompleta. No se puede certificar el exterior. El límite es de 12 000 nodos por llamada. El criterio histórico empeora en 20, 19, 19 y 19 semanas respectivamente. No se autoriza el candidato por su score ni por el descenso de avisos.

La semana limitada conserva tres claves en cuatro días consecutivos. Solo caben dos claves con separación de dos días. El conflicto cambia de pareja al separar los largos. No hay ganancia global. En el caso personalizado, los 20 avisos originales correspondían a los dos largos contiguos. Se desplazan 19 carreras largas fuera de su día preferido. El calendario efectivo no cambia.

## Revisión visual y bricks

Se inspeccionó una captura de escritorio de 1100 × 1350 del componente DistributionCalendar renderizado con el informe semanal y CSS del build estándar. Es una reproducción local estática del panel. No se validó una navegación autenticada completa ni un dispositivo móvil.

| 4–10 enero 2027 | V5 | Propuesta |
|---|---|---|
| Lunes | Descanso | Descanso |
| Martes | Fuerza + series de natación | Fuerza |
| Miércoles | Bici de resistencia | Series de natación |
| Jueves | Carrera suave | 1. Carrera suave → 2. Bici de resistencia |
| Viernes | Fuerza | Tirada larga |
| Sábado | Tirada larga | Fuerza |
| Domingo | Bici larga | Bici larga |

El largo del sábado pasa al viernes para separar las claves del fin de semana. El panel muestra las dos fechas, el incumplimiento del día preferido, el motivo general, el corte y la permanencia de V5. La fecha preferida es flexible. Un evento o una sesión con flexible=false se mantiene fijo. La interfaz aún no atribuye la causa individual a cada fila. El recuadro numerado comunica el orden del brick, aunque la tabla lista primero la bici. Véase [preparación de 8.3](block8-3-planning-preparation.md).

Hay **prescripción funcional en shadow**. Se validaron referencias únicas ligadas a una identidad y objetivo comunes, orden, modalidad y suma de componentes. El ejemplo de duatlón propone ensayar el cambio de ritmo para Hellín. Carrera suave de 23 min y 28,68 puntos seguida de bici de 28 min y 42,23 puntos. Son dos sesiones existentes, una transición, 51 min y 70,91 puntos asignados. Sin minutos extra, horario supuesto ni carga estimada independiente. La doble del martes V5 carece de transición. El brick propuesto no se incorpora al plan al aceptar.

BRICK_V1 exige objetivo común A o B, orden compatible con segmentos, fase BUILD o SPECIFIC, disponibilidad, antecedentes de 28 días, componentes flexibles fáciles o moderados, como máximo una clave y ningún largo. Excluye semanas con evento y días protegidos. Las pruebas positivas cubren bici–carrera, carrera–bici, carrera–bici–carrera con tres plazas compatibles y natación–carrera. El perfil real de dos plazas excluye el triple. Los deportes individuales no reciben bricks.

## Configuración y comprobación desde CMD

Desde la raíz, para comprobar la evidencia visual local de esta validación sin acceder a ninguna cuenta

```bat
start "" "backups\826-close\visual\index.html"
start "" "backups\826-close\visual\week.png"
```

Estas dos evidencias se mantienen solo en la máquina de validación. En cualquier copia con el entorno preparado, la ruta de pruebas sin base de aplicación es

```bat
cd backend
set "TC_AUTH_MODE=development"
set "TC_DATABASE_URL=sqlite+pysqlite:///:memory:"
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_distribution_review.py tests/test_load_calibration.py
.venv\Scripts\python.exe -B -m scripts.audit_distribution_review
.venv\Scripts\python.exe -m compileall -q app scripts
cd ..\frontend
npm.cmd test
npm.cmd run build
cd ..
git diff --check
```

Para probar la interfaz en una instalación de pruebas con base independiente ya configurada y almacenamiento de evidencias disponible, abrir una **consola nueva** desde la raíz. No reutilizar la consola SQLite ni conectar la cuenta real.

```bat
cd backend
set "TC_HYBRID_VOLUME_ENABLED=true"
set "TC_HYBRID_VOLUME_POLICY=recovery"
set "TC_PLANNING_EVALUATION_ENABLED=true"
set "TC_LOAD_CALIBRATION_ENABLED=true"
set "TC_DISTRIBUTION_REVIEW_ENABLED=true"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En otra consola desde la raíz

```bat
cd frontend
npm.cmd run dev
```

En http://127.0.0.1:5173 abrir Calendario y generar únicamente en un perfil de prueba con objetivos, historial y disponibilidad suficientes. En Evaluación del plan elegir la semana y pulsar Consultar semana. Comparar fechas, preferencias y orden numerado. Generar escribe un preview, por eso para el caso exacto se proporciona la muestra estática. Un preview anterior sin evidencia no se rellena retrospectivamente. No pulsar Aceptar plan.

## Fallback y rollback

V5 conserva la decisión cuando se selecciona recovery. DISTRIBUTION_V1 y LOAD_CALIBRATION_SHADOW_V1 están desactivados por defecto. Strength Timing sigue en shadow con duración legacy. La calibración requiere cobertura comparable por disciplina, al menos seis semanas distintas de ajuste y seis de validación, dirección estable y mejora estricta en cada semana posterior. Sin evidencia suficiente no hay factor ni total imputado. El candidato conserva siempre activation_authorized=false. Un error de captura deja la evidencia original.

Para revertir la observación, detener el servidor con Ctrl+C y ejecutar en la consola del backend

```bat
set "TC_LOAD_CALIBRATION_ENABLED=false"
set "TC_DISTRIBUTION_REVIEW_ENABLED=false"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Esto mantiene la política de volumen seleccionada. Para deshacer el código en una rama limpia, identificar los commits por sus mensajes y revertir primero el de calendario y después el de calibración con git revert. No se requiere revertir datos ni migraciones.
