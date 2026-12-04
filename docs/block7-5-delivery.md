# Bloque 7.5 — Integration Audit and Safe Closure

## Alcance normativo y método

El diseño original `coherent-weekly-planning-engine-design.md`, sección M, llama al bloque 7 **Evaluación única**: «Intent vs final, warnings derivados y trade-offs; conciliación de carga con incertidumbre». Su salida exige no presentar review/unknown como cumplimiento certificado ni dejar avisos obsoletos. La preparación del 7 y las entregas 7.1–7.4 concretan esa responsabilidad en shadow. El cierre no requiere activar componentes ni resolver políticas inexistentes de minutos o fuerza. El bloque 8 original sigue siendo Comparación de horizonte, no una continuación indefinida de capas diagnósticas.

Se revisan preparación y entregas 7.1–7.4, cierres 6 y 4B, los cuatro módulos, sus pruebas/auditores, contratos de calendario, prescribed_load, warnings y planning_preview/aceptación. Se reutilizan las suites y los cinco escenarios congelados. No se añaden modelos de dominio o pruebas para aumentar artificialmente los recuentos.

## Auditoría arquitectónica

| Componente | Responsabilidad y fuente de verdad | Dependencias / consumidores | Límites y riesgo comprobado |
|---|---|---|---|
| Unified Evaluation 7.1 | Identidad, cantidades y referencias al intent, resultado, build y diagnósticos existentes | Contratos originales; consumido por 7.2–7.4 y auditorías | No produce recetas, busca calendarios o calcula carga. Matching exacto heredado no es identidad persistente universal |
| Intent Outcome 7.2 | Comparaciones de intención/final, satisfacción prescriptiva, linajes y motivos | 7.1 y fuentes expandidas vinculadas por hash | No rematching aproximado, sustituciones o actividad completada. Su marcador histórico de carga diferida no invalida el resultado posterior 7.3 |
| Load Outcome 7.3 | Magnitudes disjuntas, comparaciones y residuos con cobertura | 7.1/7.2 y estimaciones existentes del mismo resultado | No llama al estimador ni impone reconciliación artificial. Escala compartida no es calibración fisiológica |
| Unified Diagnostics 7.4 | Avisos derivados, procedencia, deduplicación y conflictos de fuentes/ámbitos | 7.1–7.3 y fuentes opcionales ya vinculadas | No evaluador paralelo, score, gate, nueva gravedad o política. Referencias de horizonte no se proyectan como nuevas incidencias semanales |
| Calendario 6.2–6.5 | Testigos/límites, contexto, fijos, fronteras y validación de propuestas | Reglas/calendarios propios; auditorías experimentales | Validación de scope no certifica el exterior; mejor score no activa ni sustituye fallback |
| PrescribedLoad vigente | Estimación de workouts materializados, calidad/cobertura y reconciliación productiva | Builder/prescripciones; preview y guard actuales | Proyección y presupuesto distintos. Ningún estimador actual aporta confianza bloqueante validada |
| Aceptación vigente | Verificación de artefacto/contexto, bloqueos existentes y persistencia autorizada | Aplicación/contratos públicos existentes | No importa los cuatro módulos shadow ni consume sus avisos. No se ejecuta aceptación en esta auditoría |

Grafo interno: 7.1 → contratos originales; 7.2 → 7.1; 7.3 → 7.1/7.2; 7.4 → 7.1/7.2/7.3. Sin ciclos entre los cuatro componentes ni consumidores productivos detectados. La auditoría estática inspecciona imports y referencias de estos módulos en app; no afirma inexistencia de cualquier ciclo dinámico ajeno en todo el repositorio. Los auditores de scripts y tests son consumidores explícitos fuera de la ruta productiva.

No se identifica un defecto funcional reproducible que requiera cambiar el dominio. Hay acoplamiento deliberado a versiones y fingerprints de fuentes: rompe de forma explícita ante fuentes incompatibles. Las verificaciones repetidas de snapshots y las vistas por semana tienen coste; no se eliminan por una optimización especulativa. Los conteos de comparaciones, sesiones, referencias y avisos miden dimensiones distintas y no se suman entre sí.

## Validación integrada y hallazgos

Nuevo auditor offline: `backend/scripts/audit_unified_planning_closure.py`. Reutiliza el worker 7.4 y, con él, las capturas del flujo Weekly Intent → Session Intent → builder → distribución → 7.1 → 7.2 → 7.3 → 7.4. No añade un orquestador productivo. Los hooks se restauran en finally y el trabajo se realiza en copia aislada.

En las 247 cadenas se comprueban identidad completa, atleta/semana/contexto/revisión, fingerprints encadenados, claves intent/result, unicidad de identificadores de aviso, separación efectiva/candidato y false en toda autorización de activación. Los marcadores de competición inventariados por 7.1 son NOT_APPLICABLE para entrenamiento; se excluyen al comparar las filas de entrenamiento de 7.2/7.3, sin cambiar ninguna fuente.

Se repite una llamada con entradas idénticas por componente y escenario: 20 comprobaciones adicionales de idempotencia e integridad de entradas. El resto de salidas se contrasta íntegramente con el replay anterior. Se reutilizan además los 152 tests específicos existentes, incluidos casos sintéticos de frecuencia global coincidente con diferencias por disciplina, ambiguos, no construidos/adicionales, unidades/métodos incompatibles, partial, unknown, cero, no aplicable, aislamiento por atleta y ausencia de efectos secundarios. No se confunde ausencia de avisos con validez.

Únicamente se ajustó el auditor nuevo durante su preparación para respetar la distinción competición/entrenamiento y limitar las repeticiones adicionales a las sondas declaradas. No se modificaron módulos, tests, listas de consumidores, cálculos, políticas o formatos previos. Las ejecuciones preparatorias no son evidencia de cierre; solo la ejecución final completa sirve para el dictamen.

## Escenarios y cobertura

| Escenario | Semanas efectivas | Construidas | Asignadas | No asignación explícita | Candidatos |
|---|---:|---:|---:|---|---:|
| current-null | 47 | 238 | 238 | Partición unplaced desconocida en legacy | 2 |
| current-target6 | 47 | 282 | 282 | 0 | 2 |
| reference-target6 | 49 | 294 | 294 | 0 | 1 |
| reference-race-cap | 49 | 294 | 293 | 1 | 1 |
| double-target6 | 47 | 282 | 282 | 0 | 2 |
| Total de vistas | **239** | **1.390** | **1.389** | **1 identificada** | **8** |

Son escenarios solapados; los totales no son una cohorte de sesiones únicas ni una inferencia estadística. Competición se conserva aparte y consume capacidad. Target seis incluye fuerza; las dobles son sesiones individuales, sin bricks nuevos.

Cobertura de carga efectiva: 7.170 comparaciones completas, 5.975 residuos cero, estimación semanal COMPLETE pero calidad LOW en las 239 vistas; actividad observada ausente. El envelope independiente de minutos/VolumeComparison no capturado permanece desconocido. El estado partial del tiempo independiente de fuerza no se usa como duración o carga.

Los ocho candidatos mantienen 80 comparaciones completas y 160 no disponibles, 80 residuos cero y 120 desconocidos. Sus 44 linajes siguen UNKNOWN, sin workouts/estimaciones heredados. Cinco scores mejores y tres peores conservan contexto insuficiente y fallback; ninguno certifica un horizonte completo.

Se preservan los 3.651 diagnósticos efectivos y 268 de candidatos del 7.4: 479 y 18 equivalencias fusionadas, con fuentes conservadas. No son miles de advertencias al atleta. Hay un único aviso principal de sesión no asignada. Se mantienen los 240 y 13 contrastes entre dimensiones, sin contradicciones reales en esta cohorte. La matriz 7.4 conserva todos los motivos de no emisión, gravedad original y desconocidos; no se inventan umbrales o causas.

## Natación no asignada: integración representativa

El mismo intent de natación aparece previsto, con draft buildable vinculado, construction BUILT y placement UNASSIGNED. La semana ya ocupa su capacidad máxima incluyendo competición. El código original de límite y la ocupación respaldan HARD_CAP_PROVEN: no se puede añadir otra sesión a esa semana sin sustituir una; no demuestra imposibilidad de cualquier calendario.

Se conserva el recibo previo del estimador swimming_css con calidad LOW, sus límites existentes, definición y snapshots verificados. El generador de avisos no lo vuelve a calcular. Las dos coincidencias exactas de contenido del replay reutilizan un único recibo, no representan dos estimaciones nuevas ni dos no asignaciones.

En símbolos, B es presupuesto, T targets previstos, A carga asignada, E estimación asignada y U el target no asignado. El caso preserva B=T, T−A=U y E_construidas=E_asignadas+E_no_asignada con residuo cero. La diferencia E−B conserva también E−A: no se atribuye toda la diferencia semanal a la pérdida de colocación. No se publica el detalle personal del snapshot. La salida contiene un único SESSION_UNASSIGNED con referencias a 7.1/7.2/7.3 y unassigned_estimates, prioridad y motivo originales. Sin doble contabilización, compensación automática o afirmación de inviabilidad global.

## Aislamiento, determinismo y seguridad

Se mantienen los tests de aislamiento exactamente como estaban al iniciar 7.5. No hay consumidor productivo, flag nuevo, API, traducción, frontend, escritura de planes, selección automática, persistencia o aceptación. Las fuentes y revisiones se vinculan mediante hashes y scopes; esto prueba vinculación de contenido, no autenticidad empírica del productor externo. Las salidas son frozen con valores/tuplas/referencias; las entradas originales pueden contener diccionarios, por lo que su inmutabilidad debe comprobarse y no suponerse por su envoltura.

Fuerza: **468 partial, cero elegibles, cero activaciones, duración legacy intacta**; 239 agregados semanales exclusivamente de auditoría. El distribuidor global sigue experimental/desactivado en la ruta efectiva y se conserva fallback. No se activa ni por mejor score ni por menos avisos.

Los snapshots, recibos y métricas detalladas permanecen privados bajo `backups/block7-5-validation/`. No se incorporan .env, credenciales, bases, capturas, datos personales o temporales al conjunto de entrega. Tests backend en PostgreSQL local verificado, con bases desechables de fixtures y configuración temporal retirada; sin acceso o modificación de datos reales.

## Rendimiento y complejidad

La medición del auditor separa first_seconds de cada componente, repeats de validación y tiempo externo de replay. Se registran 247 llamadas ordinarias por componente y cinco repeticiones adicionales por componente. Los temporizadores son métricas privadas del auditor; no entran en contratos, identificadores o fingerprints protegidos. La serialización/hashing de las comprobaciones y la escritura de evidencia no se incluyen en first_seconds.

El coste diagnóstico incluye vincular/hashar snapshots del horizonte por semana, sellar resultados y serializar numerosas referencias. Puede crecer con semanas, sesiones y tamaño del artefacto compartido, además del número de comparaciones/avisos. Los cuatro módulos no realizan nueva búsqueda ni nuevas estimaciones. Los cálculos de planificación del replay son los previos y se distinguen de las sondas de reproducibilidad. No se añaden dependencias externas.

| Componente | Llamadas ordinarias | Tiempo ordinario observado (s) | Repeticiones de validación | Tiempo de repetición (s) | Bytes serializados compactos |
|---|---:|---:|---:|---:|---:|
| Unified Evaluation | 247 | 95,46 | 5 | 1,93 | 2.849.061 |
| Intent Outcome | 247 | 64,45 | 5 | 1,23 | 12.816.581 |
| Load Outcome | 247 | 59,71 | 5 | 1,17 | 29.058.529 |
| Unified Diagnostics | 247 | 98,18 | 5 | 1,94 | 11.045.269 |
| Total | 988 etapas / 247 cadenas | **317,80** | **20** | **6,28** | **55.769.440** |

Suma externa de los cinco workers: **528,91 s**, incluyendo planificación reproducida, capturas, checks, serialización/IO y sondas. No se puede atribuir la diferencia respecto a 317,80 s únicamente al planificador: incluye otras tareas del auditor. Los cuatro tiempos ordinarios corresponden solo a los cuerpos puros de las etapas, sin encadenamiento de wrappers dentro de ese temporizador. No hay doble suma de etapas anidadas.

serialized_output_bytes mide tamaño de salida UTF-8, no memoria máxima. No se ha medido RSS/peak heap; no se atribuye al dominio el consumo total del runner, sus snapshots y otras suites concurrentes. El coste observado es relevante para una futura ruta síncrona: **no se certifica latencia productiva aceptable**. Antes de integrar debe medirse latencia y memoria en un horizonte único representativo, con presupuesto operativo revisado y política de conservación de snapshots. No se promete un SLA o mejora porcentual y no se implementa cache/optimización especulativa.

## Pruebas y conservación

Validación final sobre copia aislada de HEAD más fuentes pendientes:

- Backend completo: **2.339 passed, 8 warnings, 455,38 s**. Sin fallos, skips o casos desactivados.
- Dirigidas: **345 passed, 1 warning, 86,64 s**: 153 bloque 6 + 36 del 7.1 + 32 del 7.2 + 43 del 7.3 + 41 del 7.4 + 40 de carga/guard/baseline.
- Cuatro casos sintéticos/oráculos correctos; compileall de app/scripts de la copia y del auditor nuevo correcto.
- Sin nuevos tests de dominio: permanecen **152 específicos del bloque 7**. El auditor añade aserciones integrales sobre fuentes congeladas, sin aumentar la cuenta pytest.

Los ocho warnings backend son los ya existentes de dependencias, serialización y fixtures. La configuración privada temporal se retiró al terminar. No se repiten frontend/build porque no se modifican interfaz, contratos públicos o dependencias.

Los **cinco replays integrados pasan**, con 239 + ocho cadenas, 20 sondas deterministas con entradas intactas y cero consumidores productivos/ciclos internos. La matriz integrada confirma 4.014 matches, seis diferencias factuales y 521 desconocidos en comparaciones semanales de intención efectivas; candidatos: 92 matches y 60 desconocidos. No se fuerza cobertura completa; los escenarios no contienen comparaciones de carga PARTIAL, que siguen cubiertas por tests sintéticos existentes.

Las comparaciones de bytes incluyen artefactos, workouts, fechas/calendarios, fingerprints y warnings públicos, diagnósticos protegidos 6.2–6.5, informes de fuerza/elegibilidad, 7.1, 7.2, 7.3, recibos y 7.4. No se sobrescriben las capturas originales. La identidad de las fuentes Python finales con la copia validada y el manifiesto de archivos anteriores se verifican al cerrar.

Resultado final: **70 pares de archivos protegidos idénticos**, sin diferencias; **2.015 archivos anteriores preservados byte a byte**, sin excepciones. El auditor Python entregado coincide con los bytes ejecutados en la copia aislada. Compileall, privacidad, UTF-8/whitespace y `git diff --check` correctos. Las advertencias LF/CRLF de archivos frontend ajenos no son errores de diff-check. Evidencia final privada: `backups/block7-5-validation/final-validation.json`; resultados integrados: `candidate2/informe/block7-5-validation.json`.

## Repositorio y archivos

Rama sprint-0.8a-authentication; HEAD cdacd28a6b887cae69a4edfbf70c2ecda6ee6519; índice vacío. Cuatro cambios frontend ajenos y 36 históricos pendientes preservados, junto con 7.1–7.4 y sus evidencias. No staging, commit, push, cambios de rama, merges o aceptación de planes.

Solo cuatro archivos nuevos de 7.5: auditor de integración y `docs/block7-5-delivery.md`, `docs/block7-final-summary.md`, `docs/block8-planning-preparation.md`. No se modifica ningún archivo anterior, ni siquiera el test de aislamiento.

HEAD/rama e índice vacío verificados al cierre. En código/documentación quedan 56 archivos no rastreados: los 20 del bloque 7 y los 36 históricos ajenos. Los backups y resultados privados no forman parte del conjunto propuesto para consolidar. No se elimina ni revierte trabajo existente.

## Dictamen y consolidación propuesta

**Bloque 7 cerrado funcional y arquitectónicamente en su alcance shadow**, con toda la validación superada, cero correcciones de dominio y cero regresiones detectadas. No certifica aptitud productiva ni completitud deportiva universal. Las limitaciones pendientes son fuentes de candidatos, matching persistente general, volumen independiente no aportado, tiempo de fuerza insuficiente, contexto exterior y medición práctica de integración. No se resuelven fabricando datos. Calendario experimental y Strength Timing permanecen sin activar; warnings y guard efectivos intactos.

Propuesta de separación de commits, sin ejecutarla: primero contrato 7.1 más su test/auditor/documento; después 7.2, 7.3 y 7.4 como commits dependientes con sus propias fuentes/tests/auditores/documentos y la evolución correspondiente del test de aislamiento; por último este cierre 7.5 (cuatro archivos). Reconstruir cada test intermedio desde las copias probadas, comprobar diff explícito y ejecutar sus checks; no consolidar de golpe el test final dentro de un commit 7.1 que aún no contiene sus consumidores. Mantener aparte frontend, 36 históricos y toda evidencia privada. No usar git add indiscriminado.

El siguiente trabajo mínimo propuesto es el comparador del plan completo del bloque 8 original: diff por fase/semana e invariantes/costes, con decisiones independientes y fallback. Su alcance, elegibilidad, rollback y validación práctica se preparan en el documento específico, sin implementación ni autorización de activación.
