# 0.8G.2E.1 · 8.2C.5 · Calibración individual y reconciliación multideporte

Base `590a50444ce639c8a17da4723b6b4bc12581e788`, rama `sprint-0.8a-authentication`. Evaluación experimental `LOAD_CALIBRATION_SHADOW_V1`. Desactivada por defecto, independiente de la política de volumen.

## Resultado de la decisión

**No hay un factor individual validado para los previews reales.** La evaluación ahora muestra la causa de la incertidumbre, separa carga construida de carga asignada y calcula un contraste temporal cuando hay suficientes pares verificables. Una carga calibrada ausente se representa como no disponible. Las estimaciones originales se conservan. Forzar un ajuste al presupuesto ocultaría diferencias reales de método, de volumen y de selección de sesiones.

En la primera semana completa del caso V5, presupuesto y asignación coinciden en 217,02 puntos. La prescripción suma 297,05 con cobertura completa y calidad LOW. El desglose explica por qué un único multiplicador sería engañoso.

| Deporte | Presupuesto y asignación | Original | Original menos asignación | Método | Calidad |
|---|---:|---:|---:|---|---|
| Ciclismo | 96,45 | 48,10 | −48,35 | Potencia | MEDIUM |
| Carrera | 65,33 | 116,89 | +51,56 | Ritmo | MEDIUM |
| Natación | 19,03 | 52,06 | +33,03 | CSS con segundos estimados | LOW |
| Fuerza | 36,21 | 80,00 | +43,79 | RPE prescrito | LOW |

La diferencia total es +80,03 puntos. No demuestra una sobrecarga fisiológica de esa magnitud. La calidad semanal hereda la peor calidad de los componentes conocidos y no sube por calibrar.

## Auditoría de escalas y procedencia

Las fórmulas siguientes describen el código existente del producto. Los puntos son unidades internas.

- **Actividad, 0.7b.1.** En `domains/training_load/calculators.py`, con h igual a tiempo en movimiento en horas, la familia directa usa 100 × h × I². Ciclismo prioriza potencia ponderada usada como normalizada sobre potencia media, dividida por FTP en W. La calidad que devuelve el calculador es alta o media, respectivamente. Carrera usa umbral en s/km dividido por ritmo en s/km. Natación usa CSS en s/100 m dividido por ritmo en s/100 m. Estos dos métodos se clasifican como medios.
- **Frecuencia cardíaca.** Si faltan las entradas directas se utiliza la reserva (media − reposo) / (máxima − reposo) acotada a [0,1] con calidad media, o media / umbral con calidad baja. Un intervalo de reserva inválido no es utilizable. Sin referencia compatible se emplean 50 × h y cobertura parcial. Sin tiempo válido no hay carga. El adaptador de actividad rechaza además distancia inexistente o inválida.
- **Diferencia de integración.** `application/training_load.py` busca la última versión de rendimiento efectiva al inicio de la actividad. Transmite velocidad, distancia, tiempo y umbrales, pero no rellena los campos de ritmo de carrera y natación requeridos por `select_method`. `TrainingLoadInput` no deriva esos ritmos. El estimador prescrito sí suministra los campos de ritmo. En consecuencia puede comparar objetivos de ritmo o CSS con un presupuesto alimentado por FC y duración. No se ha modificado el cálculo activo ni reescrito el histórico.
- **Fuerza manual, 0.7e.1.** 100 × h × RPE/10 con RPE observado, o 50 × h cuando falta. La estimación prescrita prorratea los extremos RPE por segundos y mantiene LOW. Una actividad importada de fuerza puede tener carga por FC o duración, distinta del registro manual. No se infiere RPE ejecutado ni se equipara con potencia, ritmo o estrés muscular. Duración legacy y Strength Timing en shadow.
- **Agregación, 0.7c.1.** Las entradas únicas de una misma versión se suman por fecha local. La agregación combinada añade la fuerza manual. Los subtotales pueden existir con cobertura parcial. La unicidad por identificador no garantiza que una actividad multideporte y sus segmentos tengan distintos esfuerzos. No se reconstruyen los agregados históricos.
- **Fitness, fatiga y forma, 0.7f.1.** Para fitness y fatiga el estado se actualiza con estado anterior + (carga diaria − estado anterior) × (1 − exp(−1/τ)), con τ de 42 y 7 días respectivamente. Forma = fitness − fatiga, calentamiento del modelo de 84 días. La serie vigente usa cero en fechas sin entrada. La nueva evaluación no usa esa convención como evidencia de descanso ni como etiqueta para calibrar.
- **Presupuesto semanal, 0.8F.4.** Mediana de al menos dos bandas disjuntas derivadas de 7, 28, 42 y 90 días, con divisores 1, 3, 2 y 48/7. Se aplica progresión del 3 % por semana de carga hasta 20 %, prorrateo de semana parcial, media de factores diarios, descarga cada cuarta semana de carga al 80 %, moderación inicial por estado, límites entre semanas ordinarias de +5 % y −20 % y techo por disponibilidad cuando se dispone de carga/minuto fiable. Taper A/B/C usa 0,70/0,82/1 y recuperación 0,55/0,70/0,85. El factor de entrenamiento del día de carrera es 0,65. No estima el coste de competir. En V5 las cuatro muestras fueron 251,21, 170,18, 158,67 y 279,95. La base resultante fue 210,70 con confianza media y sin tasa robusta por minuto.
- **Prescripción, 0.8G.2E.1-prescribed-load-1.** `prescribed_load.py` evalúa ambos extremos resueltos de cada paso mediante los calculadores existentes y multiplica por repeticiones. Toma el punto medio de las sumas de extremos. Los pasos de distancia con segundos estimados reducen calidad. Objetivos sin conversión respaldada usan duración parcial. Si faltan segundos el total es desconocido y se conserva el subtotal conocido. Los extremos no son intervalos estadísticos. La tolerancia del presupuesto no certifica confianza.

## Historia disponible al corte V5

Consultas PostgreSQL REPEATABLE READ READ ONLY, con comprobación del modo, rollback y cierre. Se revisaron las entradas disponibles antes del inicio local del 26/12/2026 y con la versión de carga correspondiente. Se omitieron las bajas del proveedor y del usuario. Los recuentos siguientes son observaciones brutas de disponibilidad, no pares de calibración. Las ventanas se solapan y no se suman.

| Días | Carrera FC / duración / ND | Ciclismo potencia / FC / duración / ND | Natación duración / ND | Fuerza importada FC / duración / ND |
|---:|---|---|---|---|
| 7 | 2 / 0 / 0 | 0 / 0 / 0 / 1 | 1 / 0 | 0 / 0 / 0 |
| 28 | 6 / 0 / 0 | 0 / 2 / 0 / 1 | 5 / 0 | 0 / 0 / 0 |
| 90 | 21 / 0 / 0 | 4 / 8 / 0 / 1 | 18 / 0 | 2 / 0 / 0 |
| 180 | 44 / 5 / 3 | 15 / 13 / 5 / 3 | 32 / 1 | 4 / 0 / 2 |
| 365 | 44 / 66 / 3 | 15 / 13 / 46 / 18 | 67 / 1 | 4 / 12 / 2 |

Además hay 14 cargas de fuerza manual por RPE. En la ventana anual tenían referencia previa de ritmo, CSS o FTP 47/113 carreras, 28/68 nataciones y 31/92 salidas de ciclismo. Solo seis registros de ciclismo identificaban potenciómetro. Un valor de potencia no prueba por sí solo la calidad del sensor.

**Sensibilidad indirecta.** Con los mismos registros que tenían carga, distancia y tiempo positivos, sin desplazamientos ni marcas de anomalía, actualizados antes del corte y con referencia vigente conocida antes del esfuerzo, se ensayó en memoria el ritmo medio derivado de tiempo en movimiento / distancia, escalado a 1000 o 100 m. Los resultados se obtuvieron con el calculador existente. No entran en el modelo ni en el presupuesto.

| Disciplina | n | Mediana guardada | Mediana indirecta | Mediana de diferencias por actividad |
|---|---:|---:|---:|---:|
| Carrera | 43 | 33,03 | 50,29 | +15,94 |
| Natación | 26 | 23,66 | 38,40 | +15,12 |

El uso del tiempo en movimiento no resuelve pausas, pendientes, virajes, series ni precisión de distancia. Este contraste muestra sensibilidad al método, sin demostrar cuál predice mejor el esfuerzo.

## Contraste prescrito y realizado

El ensamblador existente proporciona sesiones, workouts, actividades y comparación de objetivos por vueltas. Se exigen vínculos persistidos manuales de confianza alta, unívocos en ambos sentidos dentro del atleta. No se usan asignaciones automáticas ni coincidencias inferidas por día. Se reconstruye la estimación del workout guardado antes de la ejecución mediante el estimador actual. Si no hay recibo original independiente esto es una reconstrucción, no una prueba del valor exacto mostrado entonces.

De 71 sesiones históricas al corte V5, 62 carecían de vínculo único y seis solo tenían confirmación automática. Quedan tres pares descriptivos. Ninguno aporta una comparación verificable del trabajo principal por vueltas. No se supone que el entrenamiento ejecutado reprodujese las series.

| Deporte | Segundos prescritos / reales | Estimación original | Observada | Decisión |
|---|---|---:|---:|---|
| Ciclismo | 3600 / 4178 | 40,55 · potencia media calidad MEDIUM | 131,51 · potencia HIGH | Potenciómetro sin confirmar |
| Carrera | 2700 / 2365 | 49,28 · ritmo MEDIUM | 25,63 · FC MEDIUM | Métodos distintos |
| Fuerza | 2400 / 3600 | 40,00 · RPE LOW | 90,00 · RPE MEDIUM | Duración y RPE distintos, solo descriptivo |
| Natación | ND | ND | ND | Sin vínculo admisible |

En los pares de intensidad comparable se separa el efecto aritmético de duración P × (duración real / prescrita − 1) y el resto O − P − efecto de duración. P y O son cargas prescrita y observada. El resto puede incluir intensidad, distribución de pasos y error del método. No se atribuye causalmente a una sola variable.

## Arquitectura y validación temporal

- `application/load_calibration.py` reutiliza `PrescribedCompletedEvidenceAssembler`. La fecha exclusiva más temprana entre creación local del preview, comienzo y cortes híbridos guardados delimita 365 días. Se comprueban atleta, creación de vínculo, disponibilidad de carga, versión, actividad, definición previa, referencia efectiva y sensor. Se descartan vínculos repetidos, sesiones ambiguas, fechas de competición y días locales cubiertos por registros multideporte. Sin filiación inequívoca se prefiere excluir el día, lo que puede perder sesiones independientes. Esta protección de la muestra no corrige posibles solapamientos en agregados históricos ya materializados.
- `domains/planning/load_calibration.py` trabaja por atleta y deporte. Requiere el mismo método directo, cobertura completa, referencia positiva coincidente, calidad prescrita media y observada media o alta. No mezcla RPE, FC ni duración con métodos directos. Los últimos 90 días se reservan para validación posterior. Se excluyen la semana que cruza la partición y los datos antiguos que solo se conocieron después de ella. No se ajusta con el presupuesto.
- Por semana se toma la mediana de (O / segundos reales) / (P / segundos prescritos). El factor candidato es la mediana de esas medianas en entrenamiento. Se requieren al menos seis semanas distintas de ajuste y seis de validación, dirección coherente en ambas mitades del ajuste y representación de todas las sesiones planificadas del deporte en la muestra comparable. Este último criterio conservador evita extrapolar una selección de sesiones exitosas. Puede bloquear ajustes aun con bastantes actividades.
- El error de validación es la mediana semanal de |O − factor × P × segundos reales / segundos prescritos|. Se contrasta con factor 1 en las mismas sesiones. Cada semana posterior debe mejorar estrictamente. Seis semanas constituyen una barrera experimental de replicación, sin garantía estadística de independencia. No se reajusta con el conjunto de validación. Solo se muestra una proyección para prescripciones compatibles, sin elevar la calidad declarada. El total calibrado requiere que todos los deportes entrenados sean evaluables, sin completar huecos con el original.
- **Control independiente sintético.** Seis semanas de ajuste y seis posteriores, P = 100 en 3600 s y O = 165 en 5400 s. El factor es 1,10 y el error mediano pasa de 15 a 0. Si O cambia solo en validación a 180, el factor sigue siendo 1,10 y el error ajustado es 15. Una semana desfavorable impide publicar el factor. Otras pruebas rechazan referencias indirectas, disponibilidad tardía, muestras sesgadas, duplicados, actividad madre multideporte y cambios de atleta. En datos reales no se pudo validar una mejora predictiva fuera de muestra.
- La ruta de evaluación semanal reutiliza `reconcile_load` del bloque 7 y la identidad de los workouts construidos del bloque 8. Solo amplía evidencia no asignada cuando el borrador y su huella están vinculados a la evaluación. El total construido incluye el asignado y el construido sin asignar. Nunca se suman las dos vistas. Los subtotales parciales se etiquetan explícitamente. La política no escribe recibos, no interviene en la aceptación, no cambia los artefactos ni modifica los métodos históricos.
- Duatlón, triatlón y acuatlón mantienen el marcador de competición fuera de las cargas prescritas de entrenamiento. La carga competitiva previa sigue desconocida. Los datos diarios posteriores no prueban una carga competitiva individual. Sin vínculo verificable entre prueba, actividad y segmentos no se informa una carga observada de carrera. No se alteró la recuperación de V5.

## Comparación de horizontes

Los previews de los días 22, 23 y 26 de diciembre se leyeron con su evidencia verificada. El último corresponde a V5 con siete sesiones y reparto explícito 1/2/2/2. Se reconstruyó la variante B conservando la huella exacta del contexto y del artefacto. Para las variantes A y C solo se cambió la prioridad del primer evento. Las tres consultas reales tienen cortes y preferencias diferentes. No sirven para medir un efecto causal de V5 frente a V3. Cada comparación antes y después usa el mismo artefacto y la misma evidencia.

Se revisaron 12 horizontes y 186 semanas, incluida la reproducción de control B. No se suman entre escenarios. Original es la suma de las estimaciones asignadas numéricas existentes, incluidos valores parciales. Los paréntesis indican semanas con valor cuando falta alguno. Cobertura completa y LOW son recuentos de semanas. Pruebas cuenta competiciones y omisiones cuenta roles sin asignar. ND indica falta de evidencia, sin sustituir por cero. En los 12 casos el importe original sigue intacto al activar la evaluación.

| Caso | Sem. | Objetivo | Asignado | Original | Completa | LOW | Pruebas | Omisiones | Calibrada |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Burriana 9 · V3 | 24 | 4964.68 | 4964.68 | 7277.09 | 9 | 24 | 1 | 0 | ND |
| B + A 7 automático · V3 | 24 | 4886.88 | 4861.68 | 7039.06 | 11 | 24 | 2 | 1 | ND |
| B + A 7 explícito · V5 | 24 | 5186.54 | 5163.14 | 6715.33 | 21 | 24 | 2 | 0 | ND |
| B + A reproducido · V5 | 24 | 5186.54 | 5163.14 | 6715.33 | 21 | 24 | 2 | 0 | ND |
| A + A · V5 | 24 | 5013.58 | 4908.10 | 6039.13 | 22 | 24 | 2 | 4 | ND |
| C + A · V5 | 24 | 5204.49 | 5127.21 | 6916.94 | 21 | 24 | 2 | 1 | ND |
| Triatlón | 7 | 2070.67 | ND | 1507.88 (5/7) | 0 | 5 | 1 | 7 | ND |
| Duatlón | 7 | 2070.67 | ND | 1359.86 (5/7) | 0 | 5 | 1 | 7 | ND |
| Acuatlón | 7 | 2070.67 | ND | 1125.31 (5/7) | 0 | 5 | 1 | 7 | ND |
| Carrera | 7 | 2070.67 | ND | 932.43 (5/7) | 0 | 5 | 1 | 7 | ND |
| Ciclismo | 7 | 2070.67 | ND | 999.82 (5/7) | 0 | 5 | 1 | 7 | ND |
| Natación | 7 | 2070.67 | ND | 713.75 (5/7) | 5 | 5 | 1 | 7 | ND |

### Desglose por fase dominante de los previews reales

| Caso | Sem. | Objetivo | Asignado | Original | Completa | LOW | Pruebas | Omisiones | Calibrada |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Burriana 9 · V3 · BASE | 16 | 3353.79 | 3353.79 | 4882.10 | 3 | 16 | 0 | 0 | ND |
| Burriana 9 · V3 · BUILD | 4 | 881.86 | 881.86 | 1359.26 | 4 | 4 | 0 | 0 | ND |
| Burriana 9 · V3 · SPECIFIC | 1 | 229.75 | 229.75 | 298.79 | 0 | 1 | 0 | 0 | ND |
| Burriana 9 · V3 · MAINTENANCE | 1 | 199.58 | 199.58 | 289.71 | 0 | 1 | 0 | 0 | ND |
| Burriana 9 · V3 · TAPER | 2 | 299.70 | 299.70 | 447.23 | 2 | 2 | 1 | 0 | ND |
| B + A 7 automático · V3 · BASE | 8 | 1647.83 | 1647.83 | 2306.36 | 1 | 8 | 0 | 0 | ND |
| B + A 7 automático · V3 · BUILD | 8 | 1684.95 | 1684.95 | 2549.11 | 6 | 8 | 0 | 0 | ND |
| B + A 7 automático · V3 · SPECIFIC | 2 | 453.97 | 453.97 | 669.45 | 0 | 2 | 0 | 0 | ND |
| B + A 7 automático · V3 · MAINTENANCE | 3 | 618.13 | 618.13 | 932.91 | 1 | 3 | 0 | 0 | ND |
| B + A 7 automático · V3 · TAPER | 3 | 482.00 | 456.80 | 581.23 | 3 | 3 | 2 | 1 | ND |
| B + A 7 explícito · V5 · BASE | 7 | 1628.84 | 1628.84 | 2078.62 | 7 | 7 | 0 | 0 | ND |
| B + A 7 explícito · V5 · BUILD | 9 | 1879.59 | 1856.19 | 2614.40 | 7 | 9 | 0 | 0 | ND |
| B + A 7 explícito · V5 · SPECIFIC | 2 | 490.19 | 490.19 | 659.78 | 1 | 2 | 0 | 0 | ND |
| B + A 7 explícito · V5 · MAINTENANCE | 3 | 667.46 | 667.46 | 850.43 | 3 | 3 | 0 | 0 | ND |
| B + A 7 explícito · V5 · TAPER | 3 | 520.46 | 520.46 | 512.10 | 3 | 3 | 2 | 0 | ND |

Las competiciones y los días de recuperación no siempre dominan una semana. En el caso A + A la semana RECOVERY posterior a la primera prueba conserva 147,81 de presupuesto, 65,83 asignados y 61,27 estimados con cuatro omisiones. En C + A la semana del primer evento tiene una omisión y 253,49 estimados frente a 166,02 asignados. En las seis modalidades la asignación solo tenía ceros contables en dos semanas sin entrenamientos y faltaba en las otras cinco. Se indica ND para no convertir esa falta de información en un total. Las seis modalidades sintéticas extienden el horizonte hasta siete días después de competir. Las semanas sin entrenamientos no aportan una carga deportiva cero.

### Resultados por disciplina de los tres previews

| Caso | Deporte | Presupuesto | Asignado | Original | Cobertura completa | Calibrada |
|---|---|---:|---:|---:|---:|---|
| Burriana 9 · V3 | Carrera | 1399.02 | 1399.02 | 2225.64 | 15 | ND |
| Burriana 9 · V3 | Ciclismo | 2231.33 | 2231.33 | 1970.53 | 21 | ND |
| Burriana 9 · V3 | Natación | 559.64 | 559.64 | 1254.26 | 16 | ND |
| Burriana 9 · V3 | Fuerza | 774.69 | 774.69 | 1826.66 | 24 | ND |
| B + A 7 automático · V3 | Carrera | 1361.16 | 1361.16 | 2237.80 | 22 | ND |
| B + A 7 automático · V3 | Ciclismo | 2069.02 | 2043.82 | 1936.53 | 13 | ND |
| B + A 7 automático · V3 | Natación | 478.38 | 478.38 | 1084.74 | 24 | ND |
| B + A 7 automático · V3 | Fuerza | 978.32 | 978.32 | 1779.99 | 24 | ND |
| B + A 7 explícito · V5 | Carrera | 1484.74 | 1466.65 (23/24) | 2472.07 (23/24) | 21 | ND |
| B + A 7 explícito · V5 | Ciclismo | 2313.92 | 2313.92 | 1464.81 | 23 | ND |
| B + A 7 explícito · V5 | Natación | 522.72 | 517.41 (23/24) | 1038.46 (23/24) | 23 | ND |
| B + A 7 explícito · V5 | Fuerza | 865.16 | 865.16 | 1739.99 | 24 | ND |

En el caso de reparto automático, la semana de Hellín muestra presupuesto 179,60 y asignación 154,40. La estimación asignada de entrenamiento es 190,11. El borrador sin asignar aporta un subtotal parcial de 20,82 y el subtotal construido es 210,93. El total construido completo queda desconocido. La diferencia de 25,20 entre presupuesto y asignación es distinta del valor estimado del borrador. En la primera semana parcial de V5 el presupuesto es 60,20 y la asignación 36,80 porque solo hay ciclismo y fuerza. La ausencia de carrera y natación no se convierte en dos mediciones nulas de esfuerzo.

### Rendimiento

Medianas observadas en una pasada emparejada de las 24 consultas semanales de cada preview, en milisegundos. La primera columna usa el evaluador previo. La segunda incluye el informe experimental con la historia ya leída. La tercera es una medición separada de ensamblaje histórico por preview. En la ruta real el ensamblaje se ejecuta por consulta semanal habilitada. No se ha añadido una caché persistente. El orden de ejecución, la carga concurrente de las suites y el tamaño de la muestra impiden atribuir aceleraciones a la nueva política. No se incluyen transporte ni renderizado.

| Preview | Previo | Con informe | Lectura histórica |
|---|---:|---:|---:|
| Burriana 9 · V3 | 1397.5 | 1410.4 | 51.68 |
| B + A 7 automático · V3 | 1211.4 | 1183.3 | 35.95 |
| B + A 7 explícito · V5 | 1233.0 | 1208.3 | 44.35 |

## Activación y reversión en CMD

Desde una consola con el entorno local ya configurado, en la raíz del proyecto, ejecutar

```bat
cd backend
set "TC_PLANNING_EVALUATION_ENABLED=true"
set "TC_LOAD_CALIBRATION_ENABLED=true"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En otra consola desde la raíz

```bat
cd frontend
npm.cmd run dev
```

Abrir un preview existente, entrar en Evaluación del plan, consultar una semana y desplegar cada disciplina. La política no requiere cambiar `TC_HYBRID_VOLUME_POLICY`. Para revertir, detener el backend con Ctrl+C y ejecutar desde backend

```bat
set "TC_LOAD_CALIBRATION_ENABLED=false"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Prueba dirigida desde otra consola en backend, sin base de aplicación

```bat
set "TC_DATABASE_URL=sqlite+pysqlite:///:memory:"
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_load_calibration.py
```

## Validación final

Se usaron copias aisladas de HEAD con los cambios del bloque, excluyendo las cuatro ediciones locales ajenas. La primera suite detectó una importación directa del reconciliador del bloque 7 fuera del adaptador autorizado. Se trasladó esa lectura a `application/preview_evaluation.py` y se pasaron al cálculo las medidas proyectadas. Se conservó la prueba de arquitectura.

- Backend completo tras la corrección, 2520 pruebas superadas y 8 avisos en 647,53 s. Hay 17 pruebas nuevas de calibración. Pasaron también las 32 comprobaciones dirigidas y compileall de app y scripts.
- Frontend completo, 435 pruebas en 53 archivos, 43 dirigidas y build TypeScript y Vite correctos. Git diff --check limpio e índice vacío.
- Cinco escenarios protegidos, 239 semanas y 70 pares idénticos byte a byte. El comparador del distribuidor en shadow clasificó 231 semanas iguales, 5 mejores y 3 peores, sin activación ni cambios efectivos. Las seis modalidades sintéticas mantuvieron las salidas efectivas.
- Clásica y V1–V5 conservaron respectivamente 5897, 5970, 5976, 5976, 5966 y 5816 minutos en el mismo control sintético de 13 semanas. La repetición de los 12 horizontes tras el ajuste del adaptador reprodujo los resultados de evaluación excluyendo los tiempos de ejecución.
- Sin migraciones reales, edición de preferencias, aceptación de planes ni escritura sobre previews. Se mantienen la duración legacy de fuerza, Strength Timing en shadow y el distribuidor experimental desactivado.
