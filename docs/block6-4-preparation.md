# Preparación del bloque 6.4 — Coordinación con fijos y fronteras

Preparación documental de la consolidación 6.1–6.3B. No implementa 6.4 ni activa la búsqueda experimental. Fuente: secciones 7–13 y tabla de subdivisión de `block6-implementation-design.md`.

## Alcance exacto

Ampliar el distribuidor y coordinador existentes para aplicar las mismas reglas a vecinos y sesiones fijas, dobles y costes de recuperación vigentes. Evaluar reparación acotada solo si procede y se autoriza. Mantener la política efectiva anterior hasta revisar resultados. No crear un planificador anual, bricks, recetas, nuevas reglas fisiológicas ni reconciliación/activación de los bloques 7/8.

## Estado reutilizable

| Componente | Uso y límite actual |
|---|---|
| `WeeklySessionPlan` / `SessionPrescription` | Fecha, disciplina, rol, intensidad, prioridad, clave, flexibilidad, duración efectiva, objetivos. Índices locales; no ID persistente propio ni vínculo con actividad |
| `CalendarConstraintContext` | Vinculación atleta/contexto/input, particiones de referencias y ocupación conocida/unknown; descripción del input, no calendario real completo |
| `InputDayOccupation` | Subtotal conocido, duraciones desconocidas, slot/capacidad efectiva y fijos; sin compartir capacidad con un fijo |
| `CalendarRuleEvidence` | Hard/soft/contexto/no soportado, fuente y ámbito; soporte no equivale a ejecución o cumplimiento |
| `CalendarSearchDiagnostics` | Testigo, alcance, límites, agotamiento, contadores y unplaced; sin conclusión global injustificada |
| `CalendarSearchEvolution` y captura opt-in | Comparación de semillas/poda del mismo núcleo; sin seleccionar candidato para el artefacto público |
| `AvailabilitySlot`, `daily_capacity`, `pair_cost` | Minutos/plazas y parejas existentes. Sin orden intradía o buffer inventado |
| Weekly/Session Intent y adaptador estructural | Frecuencia TOTAL, identidad de intención, lista completa/subconjunto, razones de no colocación y contenido preconstruido |
| Coordinador `session_planning.py` | Snapshot de semanas previas ya distribuidas y futuras provisionales; no verificación simétrica final de todas las fronteras |
| Validadores y guard existentes | Reconciliación/capacidad/aceptación actuales; no son certificación global del calendario |

## Sesiones fijas pendientes

El criterio vigente considera movible una sesión flexible no competitiva; el resto bloquea el día completo. Un día preferido no fija una sesión; estar previamente planificada tampoco la fija automáticamente. Mantener identidad, fecha y contenido de todo fijo.

Caracterizar y aprobar por separado compartir capacidad con fijos: contarlos una sola vez en sesiones/minutos, evaluar parejas aplicables e incluir su impacto en costes existentes. No sumar una actividad y una planificación vinculadas como dos entrenamientos sin contrato de identidad y procedencia. Cuando los datos actuales no permitan resolver ese vínculo, conservar unknown y el límite de alcance.

Una competición sigue siendo fija/exclusiva. Contrastar slot ausente frente a slot cero, duración desconocida y capacidad diaria/semanal antes de unificar políticas. No reparar datos reales ni ejecutar el optimizador sobre planes aceptados.

## Fronteras pendientes

Separar evidencia conocida con sesiones, conocida vacía, parcial y desconocida mediante un ámbito y procedencia explícitos por atleta/horizonte. Una colección vacía no prueba descanso. El contrato actual solo acredita unknown o snapshot generado parcial; no ampliarlo por inferencia.

Aplicar las mismas reglas existentes al resultado final entre vecinos/fijos: mismos largos, costes blandos de claves/fuerza y dobles, con su aplicabilidad original. No introducir descansos universales ni usar intensidad/RPE como fisiología futura. La reparación, si se justifica, debe ser determinista, acotada y conservar pertenencia semanal, frecuencia e identidades; nunca un bucle anual sin límite.

## Estrategia propuesta y dependencias

1. Caracterizar primero límites actuales con fixtures de fijo/manual/competición y fronteras, incluidos conflictos y unknown.
2. Definir el mínimo contrato de procedencia/cobertura necesario, sin importar otros atletas o actividades ajenas al ámbito.
3. Reutilizar o extraer predicados puros con equivalencia comprobada; evitar dos implementaciones de reglas.
4. Evaluar en modo interno sobre el coordinador/distribuidor existente; conservar selección efectiva anterior y comparar resultados/costes.
5. Comprobar el horizonte final y documentar concesiones blandas; decidir aparte si una reparación limitada resulta necesaria.

Depende de 6.1–6.3B consolidados, construcción lossless del bloque 5, presupuestos y frecuencia existentes. Fuerza temporal permanece shadow y duración legacy; resistencia, carga, targets, contenido y presupuesto no se ajustan para facilitar fechas.

## Criterios de aceptación

- Identidad y posición de fijos intactas; ocupación sin doble contabilización y unknown explícito.
- Frecuencia conservada, competición y capacidad separadas; unplaced mantiene identidad y causa.
- Misma aplicabilidad de hard y soft, sin endurecer preferencias o crear excepciones de brick.
- Fronteras evaluadas sobre resultado final con ámbito conocido; ausencia de información no se trata como descanso.
- Determinismo de resultado/razones/presupuesto lógico, límites y fallback explícitos; sin falsa optimalidad o inviabilidad global.
- Comparación por semana/horizonte y cinco escenarios protegidos; si se autorizan fechas distintas, contenido e invariantes conservados y cambios de identidad derivados explicados.
- Pruebas de slots ausentes/cero, desconocidos, dobles, claves, largos, fases, semanas parciales, NULL, aislamiento y guard de aceptación.
- Rendimiento medido y reparación acotada si existe; ninguna activación global implícita.

## Riesgos principales

Asimetría por orden de semanas; vecinos futuros provisionales; reparto de capacidad entre fijos/movibles; emparejamiento ambiguo de roles repetidos; importación/deduplicación de actividad no sustentada; convertir preferencias en vetos; usar tiempos shadow como efectivos; y ciclos de reparación. Controlarlos con fuentes de evidencia, reglas compartidas, oráculos pequeños, métricas versionadas y conservación de la ruta anterior. El bloque 6.5 conserva la validación del calendario y entrega a 7/8.
