# Consolidación Git del bloque 7

## Alcance e interpretación de informes

Consolidación autorizada de 7.1–7.5, exclusivamente shadow, sobre `sprint-0.8a-authentication`. Base: `cdacd28a6b887cae69a4edfbf70c2ecda6ee6519`. Destino autorizado: `origin/sprint-0.8a-authentication`. Sin cambio de rama, merge, force push, activación experimental o implementación del bloque 8.

Las entregas 7.1–7.5 y el resumen final conservan sus estados históricos de validación previos a esta consolidación, incluidos HEAD, recuentos de preservación y notas «sin staging/commit/push» o «pendiente de consolidar». Este informe establece el estado de publicación de esos mismos archivos sin reescribir evidencias históricas. La preparación del 7 ya estaba consolidada; no se duplica.

## Recuperación y separación

Antes de modificar el índice se verificaron bundle completo del HEAD inicial, copia del índice, parche binario de cambios rastreados, copias de archivos y manifiesto de 2.197 hashes, incluidas evidencias privadas. Referencia local de recuperación: `refs/recovery/block7-before-consolidation`. No se elimina o revierte trabajo existente.

Los cuatro estados del test de aislamiento proceden de las copias probadas de cada incremento. Se incorporan como blobs explícitos al índice; el archivo final del working tree se conserva. Cada árbol se exporta desde el índice y se valida aisladamente antes de su commit. No se fabrican estados históricos ni se permiten consumidores futuros antes de existir.

## Secuencia de cinco commits

| Incremento | Mensaje | Contenido propio |
|---|---|---|
| 7.1 | `feat(planning): add unified planning evaluation shadow contract` | unified_evaluation, test original, auditor y entrega |
| 7.2 | `feat(planning): reconcile planning intent and assigned outcomes in shadow` | intent_outcome, tests, auditor, entrega y aislamiento para 7.2 |
| 7.3 | `feat(planning): reconcile prescribed load and uncertainty in shadow` | load_outcome, tests, auditor, entrega y aislamiento para 7.3 |
| 7.4 | `feat(planning): derive unified planning diagnostics in shadow` | unified_diagnostics, tests, auditor, entrega y aislamiento final |
| 7.5 | `test(planning): validate and close unified planning evaluation block` | Auditor integrado, entrega 7.5, resumen final, preparación del 8 y este informe |

Inventario final: cuatro módulos de dominio, cuatro tests, cinco auditores y ocho documentos: **21 archivos**. Ningún código previo al bloque 7 cambia. Los tres hunks sucesivos del test de aislamiento se limitan a admitir los consumidores shadow expresamente autorizados, manteniendo prohibidos consumidores productivos.

| Directorio | Archivos incorporados |
|---|---|
| `backend/app/domains/planning/` | `unified_evaluation.py`, `intent_outcome.py`, `load_outcome.py`, `unified_diagnostics.py` |
| `backend/tests/` | `test_unified_evaluation.py`, `test_intent_outcome.py`, `test_load_outcome.py`, `test_unified_diagnostics.py` |
| `backend/scripts/` | `audit_unified_evaluation.py`, `audit_intent_outcome.py`, `audit_load_outcome.py`, `audit_unified_diagnostics.py`, `audit_unified_planning_closure.py` |
| `docs/` | `block7-1-delivery.md`, `block7-2-delivery.md`, `block7-3-delivery.md`, `block7-4-delivery.md`, `block7-5-delivery.md`, `block7-final-summary.md`, `block8-planning-preparation.md`, `block7-git-consolidation-status.md` |

## Validación individual

Cada candidato comprueba archivos/hunks explícitos, privacidad, dependencias, aislamiento, compileall, diff staged check, identidad del árbol y preservación de todo el trabajo posterior. Se ejecutan las pruebas correspondientes al contenido exacto del candidato, sin sustituirlas por cifras históricas de suites completas.

| Candidato | Pruebas dirigidas superadas | Tiempo observado | Compileall / staged check / aislamiento |
|---|---:|---:|---|
| 7.1 | 229 | 32,19 s | Correctos |
| 7.2 | 261 | 38,86 s | Correctos |
| 7.3 | 304 | 46,73 s | Correctos |
| 7.4 | 345 | 58,66 s | Correctos |
| 7.5 | 345 | 59,87 s | Correctos |

Cada selección incluye 153 pruebas del bloque 6, 40 de carga y las pruebas específicas disponibles hasta ese incremento; no se suman como tests nuevos. Los cinco resultados corresponden a los árboles exactos incorporados y mantienen un warning existente de dependencia, sin fallos.

## Validación global y protección

La validación global se realiza después de crear los cinco commits, sobre una exportación aislada del contenido consolidado. Incluye backend completo, 345 dirigidas (153 calendario + 152 bloque 7 + 40 carga), frontend consolidado y build, auditor integrado, cinco replays, oráculos, compileall y diff-check. El frontend validado es el consolidado, sin los cambios ajenos del working tree.

| Comprobación global | Resultado observado |
|---|---|
| Backend completo | **2.339 passed**, ocho warnings existentes, 484,51 s |
| Dirigidas | **345 passed**, un warning existente, 103,03 s; incluye las 152 del bloque 7 |
| Frontend consolidado | **390 passed en 47 archivos**, 27,34 s |
| Build frontend | Correcto, TypeScript y Vite |
| Integración shadow | Cinco replays correctos, 239 efectivos + ocho candidatos y 20 sondas deterministas |
| Oráculos | Cuatro comparaciones sintéticas y casos exhaustivos pequeños existentes correctos |
| Bytes protegidos | **70 pares idénticos**, sin diferencias |
| Preservación | **2.197 archivos originales idénticos**, sin excepciones |
| Compileall / diff-check / privacidad | Correctos |

No se detectan regresiones funcionales ni son necesarias correcciones de dominio. El único ajuste final respecto al HEAD utilizado para la batería global es este documento de resultados; el código y demás archivos permanecen idénticos. Antes de incorporar ese ajuste al quinto commit se coteja todo el árbol del índice con la copia aislada y se valida el candidato final, sin añadir un sexto commit documental.

Se protegen bytes de artefactos, workouts, fechas/calendarios, fingerprints y warnings públicos; diagnósticos 6.2–6.5; política/elegibilidad de fuerza; salidas 7.1–7.4 y recibos de carga. El auditor observa 239 evaluaciones efectivas y ocho candidatos, 1.390 construidas/1.389 asignadas, una natación no asignada y un único aviso principal con estimación previa conservada. Los escenarios se solapan: no son sesiones físicas únicas para sumar.

44 linajes de candidato permanecen UNKNOWN; cinco scores mejores/tres peores no eliminan cobertura insuficiente ni fallback. Fuerza conserva 468 partial, cero elegibles, cero activaciones y duración legacy. No hay doble contabilización o recálculo de estimaciones para generar avisos. Repeticiones de funciones puras para verificar reproducibilidad se distinguen de cálculos productivos nuevos.

## Seguridad, preservación y publicación

Staging por rutas explícitas; revisión del diff staged y privacidad de cada blob. Se excluyen credenciales, tokens, .env, bases, datos personales, capturas, backups, resultados privados, temporales, cuatro cambios frontend y 36 archivos históricos ajenos. El entorno de tests backend usa PostgreSQL local verificado y bases desechables de fixtures; su configuración temporal se retira al finalizar. No se modifican datos reales, planes activos o preferencias ni se aceptan planes.

Los cuatro módulos siguen sin consumidores en decisiones productivas, builder efectivo, distribución, selección de candidatos, carga/duración, warnings públicos, API, frontend, guard o persistencia. Sin flags productivos nuevos. Fuerza temporal y distribuidor global permanecen desactivados; fallback conservado.

Incidencias resueltas de entorno: la consulta remota requirió la autorización de red por restricciones del proxy/sandbox; Vitest/esbuild encontró EPERM al crear procesos y pasó al repetirse mediante el mecanismo de autorización en la misma copia aislada. No se modifican fuentes, dependencias o políticas para superar esas incidencias. Las advertencias LF/CRLF no son errores de diff-check ni cambios de los archivos originales. La configuración privada temporal PostgreSQL se retiró al completar la suite.

El índice queda vacío y el bloque 7 sin cambios pendientes tras incorporar el informe. El working tree conserva sus cuatro archivos frontend modificados y los 36 históricos no rastreados, además de backups/evidencias privadas excluidos; no se presenta como un árbol globalmente limpio. La referencia y el bundle de recuperación permanecen locales.

El push autorizado es normal al destino indicado, condicionado a upstream correcto y ausencia de divergencia inesperada. Los hashes completos definitivos, estadísticas de cada commit, recibo del push, igualdad HEAD local/remoto y diferencia 0/0 se conservan en el informe local de cierre y se comunican al usuario. No se incluye aquí el hash del propio commit que contiene este documento. No se programa una modificación documental posterior al push.

## Cierre y siguiente incremento

El cierre del bloque 7 es funcional y arquitectónico **en shadow**, sin certificación productiva o deportiva universal. Su consolidación no activa decisiones. Se mantienen los límites de cobertura exterior, fuentes de candidato, linajes desconocidos, calidad LOW no calibrada y tiempo independiente de fuerza insuficiente.

La medición previa de 7.5 (317,80 s acumulados en cuatro etapas sobre 247 cadenas y 55.769.440 bytes serializados) no certifica latencia síncrona o memoria máxima aceptables. Los costes de planificación, evaluación, capturas y validación deben medirse por separado en el punto real de integración. No se introducen optimizaciones especulativas para consolidar.

En esta repetición global concurrente se observan 362,25 s ordinarios de las cuatro etapas y 597,92 s externos de workers, con planificación/checks/IO incluidos solo en el segundo valor. No son un benchmark aislado ni una prueba de latencia aceptable; no se mide memoria máxima. Se conserva esa limitación para el bloque 8.

Siguiente incremento mínimo, conforme al bloque 8 original: **comparación offline del horizonte completo**, con diff por fase/semana, invariantes, costes y ensayo de fallback/rollback; dictamen de elegibilidad por componente antes de una eventual activación revisada por versión/flag. Se reutilizan las fuentes/auditores actuales, sin repetir capas diagnósticas. Evaluación y diagnóstico están listos para ese ensayo; candidatos incompletos y Strength Timing no están listos para activarse. Alcance y dependencias en `block8-planning-preparation.md`, conservado sin implementación del 8.
