# Preparación del bloque 8 — Comparación de horizonte

## Alcance original y autoridad

Fuente normativa: `coherent-weekly-planning-engine-design.md`, sección M. Texto original: **«Shadow del plan completo y diff por fase/semana; activar por versión/flag solo tras revisión»**. Criterio de salida: **«Invariantes completos, costes de búsqueda aceptables y efectos de cada política separados»**. Se contrastan las secciones I/J/L de ese diseño y los cierres de 4B, 6 y 7.

No se inventan nuevos bloques numerados, obligación de activar todos los componentes a la vez o permiso para aceptar planes. Los criterios operativos siguientes concretan esa salida para el estado actual; los umbrales de rendimiento o políticas de elegibilidad todavía no aprobados deben fijarse con evidencia, no presentarse como reglas originales existentes.

## Estado real y reutilización

Los intents, autoridad de frecuencia total y construcción lossless/anclas existen. Volume Intent de resistencia conserva autoridad previa; no existe un nuevo target top-down independiente universal de minutos. El calendario global dispone de búsqueda acotada, semillas/poda, score, fijos/fronteras/reparación y validación de candidatos; permanece experimental. El bloque 7 dispone de contratos/comparaciones/carga/diagnósticos puros y auditoría conjunta, sin consumidor productivo.

Se reutilizan los cinco escenarios, 239 vistas efectivas, ocho candidatos, snapshots protegidos, oráculos, 152 tests del bloque 7, 153 del 6, 40 dirigidos de carga y guard existente. No regenerar capas diagnósticas ya disponibles. La comparación debe cubrir el plan completo y fronteras entre fases/semanas, no seleccionar cada semana aislada por score.

Todavía no están listos para activación: ocho candidatos con cobertura insuficiente, selección global automática, tiempo independiente de fuerza (468 partial, cero elegibles) o un gate de carga basado en confianza no calibrada. Los 44 linajes de candidato con construcción desconocida no se completan copiando datos efectivos. Tampoco una propuesta con menos avisos es automáticamente apta.

## Decisiones independientes y dependencias

| Decisión futura | Qué puede reutilizar | Condición adicional antes de activarla |
|---|---|---|
| Integración observacional del evaluador | 7.1–7.4 y fuentes existentes | Punto de captura fiable, snapshots vinculados, fallos aislados y coste/memoria medidos; no alterar decisiones |
| Exposición de diagnósticos | Hechos, niveles originales, fuentes y categorías | Elegir información útil, revisar scopes/incertidumbre y contrato público; sin volcar auditoría técnica al atleta |
| Sustitución de warnings públicos | Deduplicación y comparaciones 7.4 | Equivalencia de políticas, regresión de avisos obsoletos, compatibilidad API/UI y reglas bloqueantes preservadas |
| Reconciliación factual de carga | 7.3 y PrescribedLoad vigente | Mismas unidades/métodos/ámbitos, fuentes completas donde se afirme total; no nuevo gate o ajuste automático |
| Selección experimental de candidatos | Validador 6.5, score y evaluación 7 | Fuentes propias, integridad, hard y cobertura relevantes; comparación conjunta del horizonte y fallback |
| Activación del distribuidor global | Calendario 6 + comparación del horizonte | Invariantes de contenido/capacidad/frontera, precedencia revisada, coste aceptable y rollout reversible autorizado |
| Activación temporal de fuerza | Infraestructura 4B | Datos temporales independientes suficientes, validación/revisión y política explícita de intervalos, capacidad/dobles/carga; autorización separada |

Evaluación observacional y diagnóstico pueden revisarse sin activar calendario o fuerza; exposición y sustitución de warnings son decisiones distintas. Activar calendario no requiere fabricar tiempos de fuerza: puede conservar legacy como entrada. Complete o elegible sintético tampoco autoriza activar fuerza.

## Trabajo mínimo pendiente

Una intervención de comparación integrada del horizonte completo: producir diff por fase/semana y por política entre referencia protegida y propuesta, con mismas sesiones/recetas cuando el único cambio sea calendario. Identificar dónde difieren frecuencia, contenido, fechas, disponibilidad, preferencias, cobertura, carga o warnings, y cuáles son efectos autorizados frente a regresiones. Conservar causas y desconocidos. No convertir 88 semanas aptas para revisión acotada del bloque 6 en un horizonte global apto.

Después, solo si hay evidencia suficiente y revisión expresa, decidir una activación acotada por versión/flag con fallback y rollback probado. No hacen falta numerosos incrementos nuevos de diagnóstico. Si la evidencia no permite activar un componente, cerrar su comparación con resultado no elegible y mantenerlo shadow; esto no debe bloquear una integración observacional independiente.

No se implementan ahora comparador, flags, API, rollout o aceptación. Tampoco se corrigen políticas deportivas inexistentes bajo la etiqueta de integración.

## Invariantes y criterios de aceptación

- Identidad de atleta/contexto/revisión y linajes mantenidos; snapshots ajenos o ambiguos no certifican nada. Diferenciar receta compartida de ocurrencias distintas.
- Target seis significa seis entrenamientos totales incluida fuerza; competición/capacidad aparte. No perder sesiones por scoring sin causa explícita; NULL conserva comportamiento legado.
- Mover fechas conserva receta, ancla, ordinal, variante, targets, duración y carga salvo cambio de política separado y aprobado. Diagnósticos por sí solos no cambian fingerprints; cambios reales de distribución sí deben hacerlo conforme al contrato actual.
- Hard actuales: disponibilidad, suma de minutos/margen existente, máximo diario/semanal, compatibilidad, competición, reglas precompetición y separación mínima existente; sin nuevas excepciones de brick ni dos claves juntas.
- Preferencias y costes blandos según precedencia revisada; largos y días libres visibles, dobles solo si ayudan. No ocultar conflictos reales llamándolos trade-offs.
- Fronteras relevantes y fases comprobadas; unknown no se convierte en descanso o contexto completo. Testigo limitado no se llama óptimo ni imposible global.
- Presupuesto, carga asignada y estimación separados; intervalos/LOW sin nueva confianza bloqueante, compensación o autoescalado. Fuerza temporal parcial no se consume.
- Warnings/guard públicos conservados hasta una sustitución autorizada y probada; ausencia de avisos no garantiza validez. Fallback efectivo verificable.
- Determinismo, compatibilidad de artefactos antiguos, fuentes trazables y costes de búsqueda/evaluación aceptables con límites operativos revisados. No se inventa una cifra de SLA en este documento.

## Estrategia de pruebas y validación práctica

Reutilizar suites backend, dirigidas, oráculos y cinco replays; añadir únicamente casos de comparación/integración que aún no estén cubiertos. Contrastar bytes del baseline protegido y justificar cada diferencia experimental autorizada. Comparar por semana y fase, además de fronteras BASE/BUILD, descarga, mantenimiento, taper/competición y semanas parciales. Cubrir máximos seis/doce, NULL/target explícito, dobles suficientes/insuficientes, objetivos multidisciplina, fijos y sesiones sin asignar.

Incluir el caso representativo de natación construida/no asignada y los ocho candidatos con sus fuentes propias. Comparar horizonte común: cinco mejoras/tres empeoramientos no se suman como ganancia neta fisiológica. Probar escenarios sintéticos de integridad, hard, contexto ausente, límite sin testigo, duplicados, fallos de fuente y fallback. Medir costes diagnóstico/planificador por separado, con número de sesiones/nodos/evaluaciones y memoria del punto real de integración.

Validación práctica con entrenamientos: usar snapshots autorizados de perfiles/objetivos/disponibilidades representativos y revisión de prescripciones entendibles para el atleta/entrenador. Verificar que lo propuesto cabe en su semana, conserva intención, largos y recuperación bajo reglas actuales y explica pérdidas o concesiones. No confundir prescripción con entrenamiento realizado. Si se usan actividades observadas, necesitan fuente/consentimiento, enlace y ámbito propios; estos datos no existen automáticamente en la evaluación actual. No aceptar ni publicar planes reales como parte de una prueba sin autorización explícita posterior.

La validación de fuerza temporal debe esperar datos segmentados independientes y revisión aplicable a la receta concreta; duración histórica o presupuesto no son prueba temporal. La validación práctica del resto del motor puede conservar fuerza legacy.

## Activación progresiva, fallback y rollback

Propuesta operativa, todavía sin implementar: capturar observacionalmente primero; revisar diffs del horizonte y costes; autorizar por separado el componente/versión que cumpla criterios; ensayar desactivación y fallback antes de exposición controlada. Decidir qué variantes mantienen elegibilidad sin elevar todos los módulos por asociación. La revisión de política debe preceder a cualquier cambio en fechas, contenido o warnings públicos.

Fallback conserva el resultado efectivo validado cuando faltan fuentes/cobertura relevantes, hay inconsistencias, hard, falta de comparabilidad o fallo operativo. No se intenta completar exterior desconocido ni seleccionar por menor número de avisos. Debe conservar evidencia de la causa y referencia a la versión que produjo el resultado.

Rollback: ante regresión de integridad/hard, pérdida inexplicada de sesiones, mezcla de identidades, warnings/guard alterados, coste operativo inaceptable o desviación no autorizada, desactivar únicamente el componente/versionado afectado y volver a la ruta anterior comprobada. Verificar que planes ya existentes siguen legibles; no reescribirlos, regenerarlos o aceptarlos automáticamente. El procedimiento debe ensayarse en datos aislados antes de un rollout. No hay un flag productivo creado por esta preparación.

## Riesgos y siguiente paso

Matching no persistente universal, cobertura exterior, fuentes de candidato ausentes, retención/autenticidad de snapshots, coste de hashing del horizonte, LOW no calibrado y envelope independiente de minutos pendiente. El score heurístico no constituye fisiología. Activar fuerza y calendario conjuntamente escondería efectos; mantener sus decisiones separadas.

Siguiente encargo mínimo recomendado: **comparación integrada offline del horizonte completo conforme al bloque 8 original**, con diff por fase/semana, invariantes y costes separados, dictamen de elegibilidad por componente y ensayo de fallback/rollback en copia aislada. La activación posterior exige revisión expresa de sus resultados. No se implementa el bloque 8 en 7.5.
