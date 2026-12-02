# Consolidación Git del bloque 6 hasta 6.3B

Consolidación autorizada el 02/12/2026 sobre `sprint-0.8a-authentication`, desde `7308e4a64fdeb4087330f27f75238ad9a8ebde35`. Se conservan tres commits independientes y técnicamente ejecutables: diseño/diagnóstico, contexto y evolución experimental. No se implementa 6.4.

## Recuperación y separación

Antes de modificar el índice se guardaron y verificaron por hash 673 archivos del working tree, el parche binario, el índice original y un bundle de HEAD. Se congelaron además 645 archivos de evidencia privada. Esta recuperación permanece local, fuera del repositorio.

Las versiones intermedias de distribuidor y diagnóstico se recuperaron de los snapshots anteriores: 6.2 para el primer commit y 6.3A para el segundo. Se incorporaron blobs de una lista explícita; no se sobrescribió el código final del working tree ni se utilizó `git add .`. Cada árbol del índice se exportó a una copia aislada y se comprobó contra sus blobs exactos. Ningún commit depende de una fuente de un commit posterior.

## Commits y validación individual

| Commit | Mensaje | Contenido | Validación |
|---|---|---|---|
| `6e7334b0e55b02db944e0f96f2bc3d6ca96cb0a7` | `feat(planning): add global weekly calendar design and search diagnostics` | 7 archivos, +1003 / −8; diseño, diagnóstico, integración preview, instrumentación, auditor y 30 tests | 118 pruebas, compileall y diff staged check correctos |
| `db9cd504905d5f7effa65bc967aea4358f9c1e07` | `feat(planning): introduce weekly calendar constraint context` | 6 archivos, +516 / −9; contexto, contratos, diagnóstico extendido, auditor, 22 tests y entrega | 117 pruebas, compileall y diff staged check correctos |
| Último commit de esta entrega | `feat(planning): add experimental search seeds and safe pruning` | Semillas/poda, comparación opt-in, 27 tests, auditor y documentos de cierre/preparación | 144 pruebas, compileall y diff staged check correctos; global según sección siguiente |

Los 79 tests nuevos acumulados son 30 + 22 + 27; los conteos de las selecciones individuales se solapan y no se suman al total backend. Las copias aisladas usan exclusivamente PostgreSQL local verificado y bases desechables de fixtures; la configuración privada temporal se retira, y la salida se filtra para no registrar credenciales. No se omiten ni rebajan pruebas.

## Archivos incorporados

- Aplicación: `backend/app/application/planning_preview.py`.
- Dominio: `weekly_distribution.py`, `calendar_search_diagnostics.py`, `calendar_search_context.py`, bajo `backend/app/domains/planning/`.
- Tests: `test_weekly_distribution_diagnostics.py`, `test_calendar_search_context.py`, `test_calendar_search_evolution.py`.
- Auditores: `audit_calendar_search_diagnostics.py`, `audit_calendar_constraint_context.py`, `audit_calendar_search_evolution.py`.
- Documentación: diseño del bloque 6, entregas 6.2/6.3A/6.3B, este cierre y `block6-4-preparation.md`.

## Seguridad, conservación e incidencias

Solo se incluyen fuentes, fixtures sintéticas y documentación sin datos personales ni rutas privadas absolutas. Las entregas reciben una nota que distingue su estado histórico del cierre Git. Los informes destinados al repositorio no incluyen capturas ni credenciales; las referencias a evidencia local no prometen archivos públicos. Se preservan las copias originales de documentos saneados.

Se detectó que `git archive` convertía LF a CRLF en Windows. Se desactivó esa conversión únicamente al exportar cada candidato mediante `git -c core.autocrlf=false archive`; no se cambió la configuración persistente, el working tree o los contratos. Las fuentes probadas corresponden a los bytes del índice. Las diferencias de fin de línea del checkout se verifican según la normalización Git; los replays protegidos se comparan byte a byte sin normalización.

La revisión final detectó pérdida de acentos en las notas de publicación generadas mediante PowerShell. Se corrigió su codificación UTF-8 en los cuatro documentos históricos, únicamente como formato documental dentro del tercer commit. Los dos primeros commits no se reescriben y ninguna fuente Python, prueba o política cambia tras la validación.

Quedan excluidos los cuatro cambios frontend previos (`index.html`, `MonthlyCalendar.tsx`, `PlanningFlowPages.tsx`, `PlanningFlowPages.test.tsx`), auditores/documentos históricos ajenos, evidencia privada, recuperación local, caches, temporales, bases de datos y `.env`. Se conservan sin eliminarlos ni atribuirlos al bloque 6. No se modifican datos reales ni se aceptan planes.

## Validación global y publicación

Resultado global después de los tres commits: **2.113 pruebas backend superadas**, 8 warnings, 381,89 s; **79 específicas** (incluidos oráculos), 15,52 s; **390 frontend en 47 archivos**, build TypeScript/Vite, compileall y diff-check correctos. Las fuentes comprometidas coinciden con las copias probadas. La actualización final es exclusivamente documental y se integra en el tercer commit local antes del push, sin modificar código probado.

Los cinco replays conservan byte a byte artefactos, workouts/calendarios/fingerprints, informes de política temporal y elegibilidad de fuerza y diagnósticos 6.3A. **468 partial, cero elegibles, cero activaciones y cero cambios de duración legacy**. Las 239 comparaciones experimentales mantienen calidad EQUAL: 956 propuestas, 761 semillas válidas únicas, 72 podas de dominio residual y los mismos 1.972.492 nodos, 1.625.611 hojas y 1.327 cortes en estas capturas. No se fuerza una mejora artificial.

Tiempo observado del núcleo: 49,424561 s baseline y 54,559936 s experimental (aproximadamente **+10,39 %**). Misma entrada por llamada, baseline primero, ambos diagnósticos habilitados, una pasada y ejecución concurrente con pruebas; no es un benchmark controlado ni reproduce obligatoriamente el 10,4 % histórico.

Se verifican 669 archivos previos conservados sin cambios, excluidas únicamente las notas de publicación de los cuatro documentos históricos autorizados; los 645 archivos de evidencia privada mantienen sus hashes. El índice queda vacío y solo permanecen cuatro modificaciones rastreadas de interfaz ajenas. El inventario local conserva los auditores/documentos históricos excluidos.

Se verifica rama/upstream y referencia remota original antes de un push normal; no se realiza merge, cambio de rama o force push. El hash definitivo y la igualdad observada local/remoto se comunican en el cierre de la intervención, evitando un hash autorreferente dentro de este commit.

La comparación experimental sigue opt-in: ninguna ruta de aplicación inicia su captura y ningún candidato sustituye el calendario efectivo. Strength Timing sigue exclusivamente shadow y fuerza mantiene duración legacy. Se conservan límites, carga, presupuestos, API, schemas, migraciones y aceptación.

## Continuación

El alcance del siguiente bloque se recupera en [Preparación del 6.4](block6-4-preparation.md): coordinación con fijos/fronteras usando las mismas reglas, cobertura explícita y reparación solo acotada si procede. La política efectiva anterior permanece protegida. No se avanza a reconciliación global 7 ni activación 8.
