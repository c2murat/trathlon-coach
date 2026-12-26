# Consolidación Git · 8.2C

Rama `sprint-0.8a-authentication`. La base local y remota previa fue `ac6903a8ed2ce2f45f8e6b9907b475e24c2a76b8`. El índice estaba vacío. Se reconstruyeron cinco incrementos dependientes desde copias históricas cotejadas con el código final. El sexto cambio se limita a presentación, regresiones y estos informes.

## Historial y archivos

### 1. `feat(planning): introduce individualized hybrid volume policy`

`a14dc6e0c0a5e4567a8bf3748245237096dfb20f`

- `backend/app/api/v1/schemas/preview_evaluation.py`
- `backend/app/application/planning_context.py`
- `backend/app/application/planning_preview.py`
- `backend/app/application/preview_evaluation.py`
- `backend/app/core/settings.py`
- `backend/app/domains/planning/hybrid_volume.py`
- `backend/app/domains/planning/weekly_intent.py`
- `backend/scripts/compare_hybrid_volume.py`
- `backend/tests/test_hybrid_volume.py`
- `frontend/src/features/calendar/PlanningEvaluationPanel.test.tsx`
- `frontend/src/features/calendar/PlanningEvaluationPanel.tsx`
- `frontend/src/types/previewEvaluation.ts`

### 2. `feat(planning): support multi-window historical volume progression`

`98c180990cbdb9b700ad1deeb4acad49178b33d1`

- `backend/app/application/planning_context.py`
- `backend/app/application/planning_preview.py`
- `backend/app/application/preview_evaluation.py`
- `backend/app/core/settings.py`
- `backend/app/domains/planning/multi_volume.py`
- `backend/app/domains/planning/session_planning.py`
- `backend/app/domains/planning/weekly_intent.py`
- `backend/scripts/compare_hybrid_volume.py`
- `backend/tests/test_hybrid_volume.py`
- `backend/tests/test_multi_volume.py`

### 3. `feat(planning): improve historical continuity and policy transparency`

`07b48ce0b87786e99ea2215f10d669e7e14826d9`

- `backend/app/api/v1/routes/planning_previews.py`
- `backend/app/api/v1/schemas/preview_evaluation.py`
- `backend/app/application/planning_preview.py`
- `backend/app/application/preview_evaluation.py`
- `backend/app/core/settings.py`
- `backend/app/domains/planning/multi_volume.py`
- `backend/app/domains/planning/weekly_intent.py`
- `backend/scripts/compare_hybrid_volume.py`
- `backend/tests/test_continuity.py`
- `backend/tests/test_hybrid_volume.py`
- `frontend/src/features/calendar/PlanningEvaluationPanel.test.tsx`
- `frontend/src/features/calendar/PlanningEvaluationPanel.tsx`
- `frontend/src/types/previewEvaluation.ts`

### 4. `feat(planning): introduce progressive workouts and multi-competition evaluation`

`43c1a67ad0fb9975c02db0edbee683e463a36f85`

- `backend/app/api/v1/routes/planning_previews.py`
- `backend/app/api/v1/schemas/preview_evaluation.py`
- `backend/app/application/planning_preview.py`
- `backend/app/application/preview_evaluation.py`
- `backend/app/core/settings.py`
- `backend/app/domains/planning/intent_workouts.py`
- `backend/app/domains/planning/multi_volume.py`
- `backend/app/domains/planning/session_planning.py`
- `backend/app/domains/planning/weekly_intent.py`
- `backend/app/domains/planning/workout_builder.py`
- `backend/scripts/compare_hybrid_volume.py`
- `backend/tests/test_continuity.py`
- `backend/tests/test_hybrid_volume.py`
- `backend/tests/test_progressive.py`
- `backend/tests/test_season_continuity.py`
- `frontend/src/features/calendar/PlanningEvaluationPanel.test.tsx`
- `frontend/src/features/calendar/PlanningEvaluationPanel.tsx`
- `frontend/src/types/previewEvaluation.ts`

### 5. `feat(planning): enforce post-competition recovery and frequency continuity`

`d92b85106a2c2be0290e1f129d1c0251f3288abe`

- `backend/app/application/planning_preview.py`
- `backend/app/application/preview_evaluation.py`
- `backend/app/core/settings.py`
- `backend/app/domains/planning/intent_workouts.py`
- `backend/app/domains/planning/multi_volume.py`
- `backend/app/domains/planning/recovery.py`
- `backend/app/domains/planning/session_planning.py`
- `backend/app/domains/planning/weekly_distribution.py`
- `backend/app/domains/planning/weekly_intent.py`
- `backend/app/domains/planning/workout_builder.py`
- `backend/tests/test_hybrid_volume.py`
- `backend/tests/test_post_competition.py`
- `frontend/src/features/calendar/PlanningEvaluationPanel.tsx`
- `frontend/src/features/calendar/PlanningPreferencesCustom.test.tsx`
- `frontend/src/features/calendar/PlanningPreferencesForm.tsx`

### 6. `fix(planning): display authoritative weekly planning phase`

`commit de este informe`

- `docs/block8-2c-5-planning-preparation.md`
- `docs/block8-2c-git-consolidation-status.md`
- `frontend/src/features/calendar/PlanningEvaluationPanel.tsx`
- `frontend/src/features/calendar/PlanningFlowPages.tsx`
- `frontend/src/features/calendar/WeeklyPhase.test.tsx`
- `frontend/src/features/calendar/WeeklyPhase.tsx`

El identificador del sexto commit es el que contiene este informe. Se puede recuperar incluso después de avanzar la rama con `git log -1 --format=%H --diff-filter=A -- docs/block8-2c-git-consolidation-status.md`. Para verificar el extremo publicado, comparar ese valor con `git ls-remote --heads origin sprint-0.8a-authentication` en la fecha de entrega. La comprobación remota posterior al push se informa por separado para evitar un séptimo commit.

## Alcance e invariantes

Se preservaron fuera del índice las modificaciones locales de `frontend/index.html`, `MonthlyCalendar.tsx`, `PlanningFlowPages.test.tsx` y los cambios independientes de `PlanningFlowPages.tsx`. En este último se aplicó únicamente la corrección sobre la versión base. Se excluyeron informes históricos con evidencia individual, CSV, capturas, respaldos, bases de datos, configuración local y scripts de auditoría privados. No se modificaron datos de aplicación ni se migró la base real.

La política clásica sigue siendo el valor efectivo por defecto. V5 requiere habilitar el volumen híbrido y elegir `recovery`. Strength Timing permanece en shadow, se conserva la duración legacy de fuerza y no se activa la distribución experimental.

## Corrección de la fase

La cabecera leía la fase de la primera sesión, que puede pertenecer a un rol de recuperación en una semana de taper. El panel y la cabecera consultan ahora la intención estructural del propio artefacto por fecha de inicio. Si no está, se usa la fase dominante del presupuesto semanal persistido. Si ambas faltan se indica «No disponible», incluso si hay sesiones. Los bloques de temporada que se cruzan dentro de la semana muestran la transición por fechas. El rol y la fase de cada sesión se presentan por separado. No hay un cálculo nuevo de dominancia.

En la comprobación de solo lectura, los siete días de la semana investigada pertenecían a TAPER. Dos sesiones individuales de recuperación mantuvieron esa fase. La evidencia de política, el presupuesto, la intención y la evaluación correspondían al mismo artefacto. La protección poscompetición y el reparto personalizado se comprobaron por separado. Las reducciones de fuerza en taper y el prorrateo en semanas parciales se mantienen. La corrección no cambia el calendario ni el contenido de workouts.

## Validaciones en copias aisladas

| Candidato | Pruebas específicas backend | Pruebas específicas frontend | TypeScript |
|---|---:|---:|---|
| V1 | 9 | 16 | Correcto |
| V2 | 19 | 16 | Correcto |
| V3 | 28 | 17 | Correcto |
| V4 | 41 | 18 | Correcto |
| V5 | 49 | 18 | Correcto |

Las comprobaciones de cada incremento son acumulativas. El candidato final superó 41 pruebas específicas de fase, flujo y evaluación. Se cubrieron sesiones de distintas fases, recuperación al inicio de taper, semanas vacías, parciales y de competición, datos históricos y las seis rutas. La suite publicable del frontend superó 433 pruebas en 53 archivos. Con las siete pruebas locales ajenas se superaron 440. Ambos builds finalizaron correctamente.

Backend completo con 2503 pruebas superadas y compileall de aplicación y scripts en una copia aislada con bases temporales. Auditoría de cinco escenarios protegidos sobre 239 semanas y 70 comparaciones byte a byte idénticas. Las seis modalidades sintéticas mantuvieron las salidas efectivas protegidas. Se comprobó el diff de trabajo y cada diff de índice antes de confirmar. La verificación del conjunto publicado usa el rango desde la base indicada.

La comparación sintética con idéntico contexto y presupuesto cubrió 13 semanas por ruta. Se verificaron la política efectiva de las decisiones y la fase de evaluación con la intención y el presupuesto iniciales.

| Ruta | Minutos prescritos |
|---|---:|
| Clásica | 5897 |
| V1 | 5970 |
| V2 | 5976 |
| V3 | 5976 |
| V4 | 5966 |
| V5 | 5816 |

La igualdad de minutos no implica equivalencia de estímulo. Esta auditoría no calibra la carga ni demuestra mejoras fisiológicas. La recuperación activa de V5 está limitada al ciclismo. Las semanas sin carga observada y los roles sin hueco requieren interpretación explícita. El siguiente paso se describe en [Preparación de 8.2C.5](block8-2c-5-planning-preparation.md).
