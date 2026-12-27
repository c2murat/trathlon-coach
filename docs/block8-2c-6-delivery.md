# TriCoach AI 0.8G.2E.1 · 8.2C.6

## Decisión

DISTRIBUTION_V1 y BRICK_V1 son experimentales. El plan que se puede aceptar sigue siendo V5. El candidato conserva siempre `activation_authorized=false`. El interruptor controla la observación y la lectura de la propuesta. No hay un modo de publicación de fechas alternativas.

En el caso personalizado se pueden separar las tres claves en 19 de las 20 semanas con aviso si se permite adelantar la carrera larga. Se incumple entonces una preferencia expresa. La comparación histórica 6.5 empeora en esas 19 semanas. Además, la búsqueda alcanzó su límite en 20 semanas. No hay base para declarar globalmente superior el calendario alternativo.

## Auditoría y arquitectura

El bloque 6.2 separó visitas, ramas y cortes. El 6.3 incorporó restricciones y semillas completas con poda residual. El 6.4 añadió fijos y una pasada acotada con vecinos. En 6.5, de ocho propuestas locales, cinco mejoraron y tres empeoraron al incluir los vecinos finales. Ningún horizonte completo obtuvo evidencia suficiente. Se conserva esa ruta y su evaluación.

La lectura de a130d134 se hizo con PostgreSQL en transacción de solo lectura y aislamiento repetible. Se verificaron las huellas del contexto y del artefacto reconstruido. El corte fue el 26/12/2026, con Hellín B el 20/02/2027 y Burriana A el 05/06/2027. La disponibilidad de lunes a domingo era 180, 180, 240, 240, 240, 400 y 400 minutos, con dos plazas por día. El lunes figura como descanso preferido. Se mantiene libre en el caso personalizado. Las frecuencias solicitadas son 1 natación, 2 bicis, 2 carreras y 2 fuerzas, sujetas a fase y calendario competitivo.

Los 20 avisos guardados tienen una misma causa. La carrera larga del sábado y la bici larga del domingo son clave y el mínimo son dos días. La tercera clave cae de martes a jueves. En V5 el fallo de día preferido del largo precede al coste de separación en el orden lexicográfico. Con los dos días de largos fijados como preferencias satisfechas el conflicto es inevitable. Los huecos de lunes a domingo por sí solos no lo imponen. El aviso que queda la semana del 28/12 conserva el calendario original por cobertura parcial anterior. No demuestra inviabilidad. En la variante reducida a jueves–domingo caben como máximo dos claves separadas por dos días. Las 20 semanas afectadas tienen tres. Separar los largos desplaza el conflicto a otra pareja de la misma semana. No se computa beneficio de separación.

La función compartida `coordinate_horizon` conserva la pasada de 6.4. Se utilizan los mismos dominios, fechas de eventos, anclas fijas, presupuesto de 12 000 nodos por llamada, restricciones de recuperación V5, capacidades y compatibilidad en `_distribute_week`. Solo en el experimento se compara cada vector mediante una prioridad adicional. Se protegen descanso, víspera de A, pico diario, número de dobles y separación de fuerza antes de comparar intensidad, claves, largos y preferencias. Se consideran exigentes las claves, HARD y EVENT. Se prefiere una transición admisible como desempate después de la cantidad de dobles. No se exige compartir día. Para nueve o más móviles se prueban también intercambios completos de un largo con otra sesión. Sin esa semilla el corte dejó los 22 conflictos de nueve sesiones. Con ella se conservan dos. No se ha aumentado el límite ni se ha probado optimalidad.

Cada reparación se compara con su semana original en el horizonte final. Se comprueban identidad, ancla de contenido, sesiones fijas, restricciones, recuperación y pares exigentes a cada lado. Los extremos no observados siguen siendo desconocidos. La evaluación unificada vincula referencia y candidato al mismo artefacto e intención, compara frecuencia, minutos y carga asignada y conserva las ausencias de evidencia. No copia los recibos de workouts efectivos al candidato. Un fallo de captura conserva la evidencia original. La evidencia ampliada lleva su propia huella, fuera del artefacto y de la aceptación. No hay cambios en calibración, Strength Timing, duración de fuerza, políticas anteriores ni esquemas de base de datos.

## Comparaciones

Se empleó el mismo corte e historial dentro de cada comparación. Nueve usa solo Burriana y total explícito de nueve. Auto usa siete sin desglose. A y C cambian la prioridad de Hellín en el perfil personalizado. Limitada restringe ese perfil a jueves–domingo. Las seis modalidades sintéticas cubren siete semanas cada una. En cada pareja se conservan todas las sesiones, roles, cuotas, minutos e intenciones. Las sesiones no asignadas son las de V5 y no se vuelve a crear ninguna. La columna de conflictos compara pares exigentes internos, que coinciden con el número de avisos de separación en los calendarios de referencia de esta muestra. No se han reescrito los avisos efectivos.

| Caso | Pares V5 → propuesta | Días dobles V5 → propuesta | Pico día / semana min | Bricks propuestos | Sin asignar V5 | Minutos / trabajo V5 | Carga estimada V5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Burriana 9 | 22 → 2 | 70 → 70 | 118 / 304 | 0 | 0 | 6808 / 3029 | 6534 |
| B + A auto 7 | 20 → 1 | 25 → 25 | 85 / 308 | 1 | 1 | 6101 / 2777 | 5984 |
| B + A 1/2/2/2 | 20 → 1 | 26 → 26 | 85 / 353 | 1 | 0 | 6905 / 3467 | 6715 |
| A + A | 18 → 1 | 25 → 25 | 85 / 351 | 1 | 4 | 6321 / 3095 | 6039 |
| C + A | 20 → 1 | 25 → 25 | 85 / 366 | 0 | 1 | 7085 / 3617 | 6917 |
| Limitada | 20 → 20 | 66 → 66 | 117 / 353 | 2 | 4 | 6773 / 3444 | 6590 |
| Triatlón | 0 → 0 | 1 → 1 | 155 / 430 | 0 | 7 | 1674 / 1031 | 1508 |
| Duatlón | 0 → 0 | 1 → 1 | 155 / 411 | 0 | 7 | 1603 / 996 | 1360 |
| Acuatlón | 0 → 0 | 2 → 1 | 110 / 303 | 0 | 7 | 1225 / 695 | 1125 |
| Carrera | 0 → 0 | 1 → 1 | 110 / 264 | 0 | 7 | 1090 / 597 | 932 |
| Ciclismo | 0 → 0 | 1 → 1 | 155 / 281 | 0 | 7 | 1171 / 672 | 1000 |
| Natación | 0 → 0 | 7 → 3 | 46 / 133 | 0 | 7 | 647 / 211 | 714 |

Picos idénticos dentro de cada pareja. El lunes 31/05 ya estaba ocupado en Burriana 9 y sigue ocupado. Se midieron 44 lados de semana conocidos, dos parciales y dos desconocidos por horizonte de 24 semanas. En cada sintético hubo 11 conocidos, uno parcial y dos desconocidos. Ninguna frontera observada aumentó sus pares exigentes. Se preservan las semanas de competición, taper y recuperación, incluidos los huecos sin asignar. No se estima la carga de la prueba. El trabajo suma segundos conocidos de pasos work por repeticiones y trunca el total a minutos. La carga suma estimaciones disponibles y se redondea. Las seis series de 24 semanas tienen calidad LOW salvo dos MEDIUM en limitada. Cada sintético tiene cinco LOW y dos UNAVAILABLE. La carga estimada y la calidad propias del candidato siguen sin determinar.

## Transiciones y presentación

Un brick tiene identidad compartida, objetivo competitivo, fecha, propósito y componentes con referencia y posición. Solo se estudian combinaciones preseleccionadas de sesiones flexibles, fáciles o moderadas, sin largos y con una clave como máximo. Se exige objetivo común A o B, orden compatible con sus segmentos, fase BUILD o SPECIFIC, disponibilidad y antecedentes en 28 días que cubran número de componentes y distancia acumulada por disciplina. Es un criterio conservador experimental. Un historial insuficiente, una prueba C, una semana con competición o la protección de recuperación impiden prescribir la transición correspondiente. No se impone una periodicidad. Los perfiles individuales quedan fuera.

El 07/01/2027 la propuesta para Hellín ordena carrera suave de 23 min y 28,68 puntos antes de bici de resistencia de 28 min y 42,23 puntos. Son dos componentes, dos plazas de sesión y una transición de 51 minutos con 70,91 puntos asignados. La carrera larga pasa del sábado al viernes, la fuerza del viernes al sábado y la bici larga queda el domingo. La natación de calidad se desplaza al miércoles. Cada componente se cuenta una vez. Una cuota desconocida deja desconocida la suma. No se añade tiempo ni carga de transición.

Las pruebas de contrato cubren bici–carrera para triatlón, ambas direcciones y carrera–bici–carrera para duatlón, y natación–carrera para acuatlón. El triple requiere tres plazas y compatibilidad explícita del modelo diario. Solo se probó en una configuración sintética que permite tres sesiones. El máximo dos del caso real lo excluye. Una coincidencia de fecha no genera por sí sola el contrato. Las dobles con fuerza se identifican como complementarias y las demás como independientes cuando no se prescribe transición.

El día seleccionado del calendario y las tarjetas efectivas muestran el agrupamiento real. En Evaluación del plan, consultar una semana para ver las fechas V5 y propuestas, días preferidos incumplidos, orden, objetivo y detalle de workouts originales con enlace inequívoco. Las propuestas nunca se presentan como bricks aceptados. Los previews anteriores no se recalculan ni se rellenan.

## Activación en CMD

Desde la raíz, en un entorno de prueba ya configurado con almacenamiento de evidencias disponible, ejecutar

```bat
cd backend
set "TC_HYBRID_VOLUME_ENABLED=true"
set "TC_HYBRID_VOLUME_POLICY=recovery"
set "TC_PLANNING_EVALUATION_ENABLED=true"
set "TC_DISTRIBUTION_REVIEW_ENABLED=true"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En otra consola desde la raíz

```bat
cd frontend
npm.cmd run dev
```

La generación de un preview nuevo guarda datos. Usar solo un perfil de prueba para esa operación. La consulta de un preview previo sin captura muestra la falta de evidencia. Para volver a V5 sin observación, detener el servidor con Ctrl+C y ejecutar desde backend

```bat
set "TC_DISTRIBUTION_REVIEW_ENABLED=false"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Para comparar las seis modalidades sin generar previews persistentes, en una consola independiente desde la raíz

```bat
cd backend
set "TC_DATABASE_URL=sqlite+pysqlite:///:memory:"
set "TC_AUTH_MODE=development"
.venv\Scripts\python.exe -B -m scripts.audit_distribution_review
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_distribution_review.py
```

## Validación técnica

Se ejecutaron los 2535 casos backend en tres grupos por archivo. Pasaron 832, 872 y 830 en la ejecución conjunta. El único fallo fue test_database_url_accepts_existing_alembic_dotenv_key porque TC_DATABASE_URL tenía prioridad sobre el archivo de prueba. Se repitió test_strava_settings.py sin esa variable y pasaron los seis casos. Así, cada caso tiene una ejecución satisfactoria. No hubo una única ejecución limpia de toda la suite. Los primeros intentos con SQLite, autenticación de sesión y directorios temporales de pytest no servían para estas pruebas. La ejecución por grupos utilizó autenticación de desarrollo, las bases PostgreSQL temporales de los tests y una carpeta única por prueba en el área de trabajo para tmp_path, por el error de acceso de Windows a los directorios privados de pytest.

En el primer pase emparejado, generación V5 y revisión de fechas antes de incorporar la evaluación unificada tardaron respectivamente 17,02 y 29,68 s en nueve sesiones, 12,74 y 23,87 s en automático y 12,55 y 23,96 s en personalizado. La captura completa con evaluación vinculada sobre el artefacto exacto a130d134 tardó 76,14 s sin contar generación, con pico de proceso de 205,6 MiB. En los seis sintéticos la captura completa tardó entre 8,48 y 9,17 s, con pico de proceso de 186,2 MiB. Son muestras individuales con pruebas concurrentes, sin atribuir el pico entero al cálculo nuevo. El coste síncrono limita el uso interactivo. Leer la propuesta registrada no vuelve a optimizar.

Se completaron 125 pruebas dirigidas de coordinación, validación, evaluación y distribución. Las seis modalidades se repitieron con el adaptador de evaluación final y los mismos totales. El comparador sintético comprueba automáticamente la inmutabilidad del artefacto, multiconjunto de roles, autorización desactivada, conflictos duros y fronteras. Las otras variantes se evaluaron en memoria con la misma función de distribución y los datos del corte.

Se repitieron cinco horizontes protegidos en copia aislada. Los 70 pares de archivos coincidieron byte a byte. En 239 semanas se conservaron las 231 comparaciones iguales, cinco mejores y tres peores de la referencia histórica del bloque 6. Ningún horizonte se activó. Los 468 casos parciales de fuerza continuaron sin elegibilidad temporal.

Frontend en copia sin .env, 443 pruebas superadas en 54 archivos. TypeScript y build Vite correctos con transformación TypeScript en proceso, sin minificación, y Vitest con threads y jsdom. El build habitual y el arranque habitual de Vitest fallaron en spawn EPERM al iniciar esbuild. La revisión automática de permisos agotó su plazo incluso después de la autorización del usuario. La configuración alternativa se usó solo en la copia aislada. Queda sin validar el empaquetado estándar minificado. No se realizó una inspección visual en navegador.

Compileall de app y scripts y git diff --check correctos. Los avisos de finales de línea de Git afectan a dos archivos con cambios locales previos. Sin migraciones en la base de aplicación, cambios de preferencias, modificación de previews o planes reales, staging, commit ni push. No se inició 8.3.
