# Preparación del bloque 7 — Evaluación única y reconciliación global

Preparación documental del cierre del bloque 6. No implementa código del 7 ni del 8. Fuente normativa: `coherent-weekly-planning-engine-design.md`, sección M, y responsabilidades preservadas en `block6-implementation-design.md`.

## 1. Objetivo original

La hoja de ruta denomina al 7 **Evaluación única**: «Intent vs final, warnings derivados y trade-offs; conciliación de carga con incertidumbre». Su salida exige que review/unknown no se presenten como cumplimiento certificado y que no queden avisos obsoletos. El nombre «Reconciliación global» de este encargo describe esa misma responsabilidad; no crea otro bloque o activación intermedia.

## 2. Alcance

Unificar la evaluación del resultado materializado frente a sus intenciones, conservando el origen y alcance de cada conclusión: composición, sesiones no colocadas, duración/volumen, carga asignada/prescrita y calendario. No volver a generar sesiones, ajustar automáticamente números, seleccionar candidatos o escribir planes. Mantener separación entre integridad, cumplimiento comprobado, preferencias, cobertura y evidencia de búsqueda.

## 3. Dependencias

Weekly/Session Intent de 1–3, Volume Intent/endurance de 4A, estructura/tiempo de fuerza 4B, construcción lossless del 5 y calendario 6.1–6.5. Reutilizar presupuestos, comparadores, cálculo de carga, validador de sesiones, builder y guard de aceptación actuales. Antes de implementar, confirmar contratos y scopes exactos del contenido consolidado; esta propuesta no modifica sus políticas.

## 4. Funcionalidades reutilizables

| Fuente | Datos/función existente | Límite que debe conservarse |
|---|---|---|
| `weekly_intent.py` | `WeeklyPlanningIntent`, `SessionIntent`, `compare_weekly_intent`, resultados estructurales y razones | Matching de roles repetidos no sustituye un ID persistente; no ocultar unplaced |
| `session_planning.py` | Prescripciones, validación de capacidad/competición y finalización de semanas | No convertir el validador parcial en prueba global del calendario |
| `intent_workouts.py` / builder | Construcción por intención y ancla estable al cambiar fechas | No regenerar contenido usando la fecha propuesta como nueva progresión |
| `volume_intent.py` | Trazas de volumen y autoridad existente para resistencia | Minutos no son shares de carga; no introducir política top-down |
| `prescribed_load.py` | `PrescribedLoadEstimate`, `WeeklyLoadReconciliation`, `PlannedLoadReconciliation`, `reconcile_plan_load` | Intervalos, cobertura y calidad no son confianza estadística calibrada |
| Diagnósticos 6.2–6.5 | Testigo/límite, contexto, fijos, fronteras, comparación y aptitud para revisión | Aptitud experimental no es aceptación, activación ni óptimo global |
| Preview/aceptación | Reconciliación y guard existentes sobre prescripciones verificadas | No añadir bloqueo por estimaciones o score sin diseño explícito |

## 5. Funcionalidades pendientes

Contrato único de evaluación con fuentes/referencias; comparación intención/final de todos los ámbitos sin duplicación; warnings derivados del resultado vigente; explicación de concesiones blandas; agregación de desconocidos y restricciones no evaluables; y resumen fiel de por qué se conserva fallback. Definir qué información puede certificarse y cuál requiere revisión. No resolver falta de datos inventando envelopes, duraciones o calibraciones.

## 6. Diferencia frente a la carga existente

`reconcile_plan_load` ya proyecta workouts finales a estimaciones con métodos existentes y compara magnitudes. El 7 debe consumir esa evidencia, no reemplazarla ni convertir la desviación en un ajuste automático del plan. Carga asignada, estimación de carga prescrita y carga observada son magnitudes distintas. No derivar confianza bloqueante de un midpoint, RPE, score de calendario o cobertura parcial.

## 7. Weekly Intent

Conservar requested/adjusted/resolved, composición y fuentes de frecuencia. Target representa total de entrenamientos, incluida fuerza; competición se mantiene separada y consume capacidad. La evaluación debe explicar capacidad y pérdida de colocación sin reescribir la intención como reducción de fase.

## 8. Session Intent

Vincular cada intención a su prescripción/workout final o a una causa de no colocación. Preservar rol, importancia, objetivos, ordinal y ancla. Caracterizar duplicados/roles repetidos y matching ambiguo antes de certificar identidad; no deduplicar solo por deporte o minutos.

## 9. Volume Intent

Consumir las trazas y duración efectiva ya aplicada a resistencia. Comparar contribuciones soportadas y mantener unknown donde no existe objetivo independiente de minutos/volumen. No reutilizar el resultado construido como evidencia independiente de que cumple un target desconocido.

## 10. Calendario global

Consumir candidatos y scopes 6.5, conservando la referencia/fallback 6.4. No mezclar scores de snapshots distintos. Cinco mejoras y tres empeoramientos en el horizonte propuesto muestran que una mejora local no basta para una selección global. Las fronteras parciales/desconocidas impiden conclusiones cuando afectan reglas; no exigirlas si son irrelevantes para el ámbito declarado.

## 11. Strength Timing

Exclusivamente shadow. La duración efectiva de fuerza sigue legacy. Una estimación complete o elegibilidad sintética no autorizan activación; las 468 evaluaciones consolidadas son partial y no elegibles. El 7 debe explicar unknown y procedencia sin rellenar tiempos, introducir confianza estadística o usar duración histórica como prueba temporal independiente.

## 12. Duración, carga y presupuesto

Comparar las magnitudes tal como existen y con sus unidades: minutos/segundos, carga asignada/prescrita e intervalos. Conservar reglas actuales, presupuestos y contenido. No acortar, alargar, redistribuir carga o crear sesiones para reconciliar números. Cualquier política numérica nueva requiere un encargo propio y no se incorpora como refactorización de evaluación.

## 13. Sesiones no asignadas

Conservar identidad, cantidad y causa, distinguiendo límite, conflicto comprobado y falta de testigo en un modelo acotado. Una semana íntegra respecto a su lista colocada puede incumplir la intención por unplaced; la evaluación única no debe certificar ambas como equivalentes. No eliminar sesiones o motivos para silenciar warnings.

## 14. Cobertura insuficiente

Agregar ámbitos y datos faltantes sin convertirlos en descanso/cero/cumplimiento. Los ocho candidatos de frontera no aptos permanecen para revisión, sin suplir sus vecinos con datos artificiales. No confundir horizonte conocido del plan generado con actividad real completa o con ausencia de entrenamiento exterior.

## 15. Fallback

Mantener el resultado efectivo validado cuando el candidato tenga problemas de integridad, hard, cobertura relevante, comparabilidad o evidencia de búsqueda. Mostrar razón y ámbito de fallback sin afirmar inviabilidad universal. No autoelegir un candidato por score ni ampliar sus límites para obtener uno.

## 16. Subdivisión técnica propuesta

Son incrementos del mismo bloque 7, **sin añadir numeración normativa o fases originales inexistentes**:

- Auditoría de fuentes y contrato privado mínimo de evaluación, inicialmente observacional y sin políticas numéricas nuevas.
- Adaptador único de comparaciones intención/final, preservando todos los resultados y desconocidos existentes.
- Derivación de warnings/trade-offs con referencias y scopes, usando calendario y carga existentes sin activarlos.
- Validación de horizonte, no duplicación y handoff al bloque 8, con regresión y fallback explícitos.

Primer incremento recomendado: **auditoría de fuentes y contrato mínimo de reconciliación intención/final en shadow**. Requiere su propio encargo; no se implementa en esta consolidación.

## 17. Criterios de aceptación

- Mismas sesiones/workouts/duraciones/carga/presupuestos y rutas NULL salvo un cambio de política separado y autorizado.
- Cada conclusión tiene fuente, unidad, ámbito y estado verificable; unknown/review no se convierten en éxito.
- Sin doble contabilización de intenciones, sesiones, vínculos o componentes de carga.
- Warnings vigentes, estables y derivados del resultado evaluado; concesiones blandas no son hard nuevos.
- Unplaced y cobertura parcial visibles; búsqueda limitada no se llama imposible u óptima.
- Guard actual, fuerza shadow y fallback protegidos; sin activación o escritura real.

## 18. Plan de pruebas

Fixtures sintéticas de intención íntegra/parcial, pérdidas/duplicados/roles repetidos, competición/capacidad, duración y carga unknown/partial/complete, discrepancias sin confianza bloqueante, scopes conocidos/desconocidos/irrelevantes y alertas obsoletas/idempotencia. Reutilizar suites Weekly/Session/Volume/Strength/Load/Calendar, oráculos y cinco replays; proteger todas las identidades y diagnósticos existentes. Añadir aislamiento por atleta y determinismo. Frontend/build solo si cambia un contrato o dependencia; no omitir pruebas.

## 19. Riesgos

Convertir una suma de diagnósticos parciales en certificación global, mezclar unidades o procedencias, calibrar el objetivo con el resultado, duplicar reglas, ocultar unplaced, interpretar estimación como observación o completar el exterior por inferencia. Control: contrato acotado, funciones existentes, comparación observacional y evidencia congelada; decisiones pendientes explícitas.

## 20. Responsabilidad del bloque 8

Comparación del plan completo por fase/semana, costes e invariantes; decisión de activación por versión/flag tras revisión explícita. Ni el cierre del 6 ni una futura evaluación 7 activan calendario, fuerza temporal, publicación o aceptación de planes. Esa decisión y su validación pertenecen al 8 y permanecen sin implementar.
