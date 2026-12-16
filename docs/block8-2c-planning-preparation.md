# Preparación 8.2C — Planificación híbrida e individualizada

Este documento propone el siguiente incremento. No implementa ni activa políticas nuevas y no autoriza modificar planes aceptados, preferencias o actividades reales.

## Problema y causas verificadas

El presupuesto semanal se obtiene de historia de carga, fase, progresión/descarga y capacidad. Su reparto por deportes/roles conserva el total, pero no determina por sí solo los minutos de los workouts. Volume Intent tiene autoridad sobre duración de resistencia en la rama explícita y proyecta las reglas previas: no es todavía una conversión independiente y calibrada de puntos a minutos. NULL conserva autoridad legacy.

En `session_planning._duration`, las sesiones adicionales parten de los defaults por disciplina: carrera 45 y bici 60 minutos. Con historia útil de 28 días, se aplica una media histórica limitada por ese default y por el mínimo existente. Una media superior no permite crecer por encima de 45/60 en esa rama. Sin historia útil se usa directamente el fallback. Repetir el rol en varias semanas puede repetir exactamente los minutos, aunque cambie la cuota de carga asignada. No se demostró que esa repetición sea un error de redondeo o doble contabilización.

Los largos usan `previous_long + step` y un techo de objetivo. La referencia previa puede ser el último largo generado, el máximo histórico de 28 días o el fallback. Los pasos actuales son parámetros del motor —10 minutos de carrera y 15 de bici—, no una recomendación deportiva universal respaldada por esta preparación. Descarga y taper sustituyen la propuesta mediante sus factores existentes; disponibilidad y límites de seguridad también restringen el resultado.

`_objective_long_cap` elige distancia del segmento según prioridad/proximidad del objetivo. Para carrera emplea 0,30 s/m y fracción 0,90, después de dividir por 60, truncar a entero y aplicar límites existentes. Para 21.100 m: `int(21100 × 0.30 × 0.90 / 60) = 94`. Es un techo derivado de una referencia fija, no una estimación individual del tiempo de competición. Cuando la progresión alcanza ese techo, varias semanas pueden quedarse en 94. Otros objetivos pueden resolver otro techo; no es una constante universal para todo triatlón.

En ciclismo, la rama equivalente usa 0,125 s/m y fracción 0,95: para 84 km produce 166 minutos antes de otros límites. Tampoco se deduce que deban aumentarse esos techos para cerrar la carga. La natación dispone ya de una ruta con media histórica, CSS, distancia competitiva, fase, tipo y progresión acotada; el siguiente bloque debe reutilizarla y distinguir referencia ausente de un target conocido.

El trabajo principal se ajusta al tiempo prescrito con el catálogo y mecanismos de fitting actuales. Una prescripción semanal repetitiva puede repetir ese trabajo. No procede crear variedad por estética, inventar fisiología o cambiar targets para obtener un score mejor.

### Contraste con la evidencia vinculada

La lectura de la evidencia del preview aceptado distingue tres causas. En carrera larga, 18 de 23 propuestas alcanzaban o superaban el techo de 94 minutos. Solo 13 terminaron en 94. Para explicar cada semana hay que leer también los modificadores posteriores al techo. En las ramas ordinarias de bici y carrera, las medias de 28 días superaban los topes de 60 y 45. Los minutos se repiten incluso al cambiar el tipo de trabajo. En estos casos sí había historial. La aritmética de la cuota semanal por sí sola no explica el resultado.

Para comprobarlo de nuevo, agrupar las trazas por `basis_role` y `progression_source`. Contrastar `historical_mean_minutes`, `proposed_minutes`, `cap_minutes` y `final_legacy_minutes` con las decisiones y con la prescripción final. Separar las semanas con descarga o taper antes de atribuir una meseta al techo.

## Autoridad propuesta

Se propone una política jerárquica **híbrida**, inicialmente shadow y versionada, sobre los contratos existentes:

1. Resolver Weekly Intent: modalidad, objetivo, fase, frecuencia habitual y mínimos/roles existentes. Mantener el total incluyendo fuerza, con adaptación explícita a semanas parciales, descarga y taper.
2. Construir un envelope de volumen independiente por disciplina/rol a partir de historia útil, capacidad, referencias individuales y parámetros deportivos revisados. Cada límite debe tener unidad, procedencia, ventana temporal y motivo; unknown sigue siendo unknown. No derivarlo de la duración del workout que luego se pretende evaluar.
3. Session Intent selecciona el rol y expresa una duración propuesta dentro de ese envelope. Volume Intent conserva la traza desde historia y objetivo hasta duración final. Se documenta cuál de los límites existentes es vinculante: techo del objetivo, capacidad, recuperación, mínimo o progresión.
4. Reutilizar el builder para materializar calentamiento, trabajo principal, recuperaciones y vuelta a la calma sin tiempos negativos, cambios de unidad o contenido nuevo no respaldado. El progreso del trabajo principal debe poder explicarse dentro del tiempo total, no añadirse al total por segunda vez.
5. Reconciliar con los métodos de carga existentes. Una estimación multideporte LOW sigue siendo una señal de revisión. No fuerza igualdad al 15 %, no aumenta el presupuesto automáticamente y no permite inferir sobrecarga fisiológica desde una diferencia de proxies.
6. Si frecuencia, largos, mínimos y capacidad o un límite de carga validado son incompatibles, devolver un conflicto con condiciones identificadas. No reducir silenciosamente frecuencia ni acortar todos los entrenamientos con un factor global.

Antes de activar esta política hay que decidir qué límites son obligatorios y qué objetivos son preferencias. No se fijan aquí nuevos porcentajes de incremento, umbrales de fatiga, tolerancias, pesos o coeficientes de conversión. Los parámetros existentes tampoco quedan validados deportivamente por el hecho de estar implementados.

## Entradas, individualización y datos ausentes

- Historia real por disciplina: sesiones realizadas, minutos y distancia comparables, largos, distribución reciente y referencias de rendimiento. Mantener las ventanas 7/28/42/90 sin solapar contribuciones ni convertir prescripciones futuras en historia observada.
- Identificar el grado de evidencia para cada referencia: observada y vigente, fallback explícito o desconocida. Diferenciar tiempo en movimiento, transcurrido y estimado; no mezclar sus unidades.
- Evitar que una única actividad atípica o un máximo de 28 días defina sin revisión toda una progresión larga. La selección de estadísticos y suficiencia requiere una decisión técnica/deportiva respaldada, no otra media arbitraria.
- Separar el estado inicial basado en actividades realizadas de la evolución prospectiva del plan. Las semanas futuras pueden aportar continuidad de prescripción; nunca acreditan adaptación observada.
- Fuerza conserva su duración legacy. Strength Timing sigue shadow: una cobertura parcial o un subtotal no autoriza un tiempo nuevo.

## Carga, intensidad y opciones a contrastar

Los estimadores actuales usan potencia/FTP, ritmo/umbral, CSS y fuerza/RPE o duración. El presupuesto histórico combina cargas previamente registradas; compartir una etiqueta de puntos no calibra su equivalencia entre métodos. La calidad del cálculo, cobertura temporal y confianza para un gate son conceptos distintos.

| Alternativa | Utilidad | Límite que debe resolverse |
|---|---|---|
| Volumen/roles como autoridad, carga diagnóstica | Preserva intención deportiva sin simular precisión con LOW | No garantiza igualdad con el presupuesto histórico; debe mantenerse visible el conflicto |
| Carga como límite con conversión individual validada | Permite buscar duraciones dentro de un límite respaldado | Hoy faltan conversiones comparables; puede ser inviable con frecuencia y largos solicitados |
| Jerarquía híbrida de envelopes, prioridades y carga calibrada | Explicita compromisos y permite conservar largos/recuperación cuando corresponde | Hay que aprobar prioridades, evidencia mínima y tratamiento de inviabilidad antes de cambiar sesiones |

La propuesta de trabajo es contrastar la tercera con las dos primeras como referencias, sin desplegar otra fórmula de carga. La intensidad se conserva desde los targets actuales mientras no exista una política aprobada para modificarla; no se usa intensidad como compensación oculta de minutos o presupuesto.

## Calendario y especificidad

Reutilizar compatibilidad de dobles, disponibilidad acumulada, máximo diario, descanso preferido, días de largos y separación de claves del distribuidor vigente. No activar semillas, poda o coordinación experimental para resolver la política deportiva. Si dos días preferidos de largos son contiguos, mantener visible el compromiso con la regla existente de separación; no eliminar el aviso automáticamente.

La modalidad y los segmentos del objetivo determinan qué roles y referencias tienen sentido. BASE puede repetir estructura útil. BUILD/SPECIFIC, descarga, competición y taper deben dejar trazas de los ajustes existentes y de las propuestas aprobadas. No imponer una distribución universal 2/2/3/2 ni una duración fija nueva para todas las distancias o atletas.

## Decisión por sesión para el ensayo offline

Reservar primero el tiempo compatible con competición, recuperación y sesiones clave. Para cada sesión opcional, contrastar el mínimo que requiere su estructura con el margen disponible del deporte y de la semana. Si hay margen, ensayar la duración habitual observada para ese rol dentro de los límites independientes. Si falta evidencia, conservar la referencia actual con su motivo. Si el mínimo no cabe, identificar la restricción y devolver la alternativa para revisión manteniendo visible la frecuencia solicitada.

En carrera y bici comparar por separado la tolerancia al largo y al trabajo de calidad. En natación contrastar metros de trabajo y pausas con CSS vigente cuando exista. Comparar de una semana a la siguiente minutos o metros efectivos del bloque principal, repeticiones, recuperación e intensidad. Una sesión más larga por calentamiento no demuestra progresión del trabajo principal. En descarga comprobar también la disminución de la exposición clave. Volver a estimar la carga del workout construido y conservar los controles actuales de aceptación.

## Subdivisión propuesta y aceptación

| Incremento propuesto | Entrega revisable | Condición de salida |
|---|---|---|
| 8.2C.1 — Contrato de evidencia y trazas | Inputs por disciplina/rol y explicación de límites actuales | Reproduce 94/60/45 con sus fuentes, sin alterar ningún resultado |
| 8.2C.2 — Envelopes y prioridades en shadow | Comparación de alternativas híbridas sobre historia congelada | Límites independientes, unidades/procedencia y conflictos explícitos; sin coeficientes inventados |
| 8.2C.3 — Duración y trabajo principal en shadow | Propuesta por Session/Volume Intent y fitting existente | Duración total coherente y contenido trazable; defaults/unknown separados |
| 8.2C.4 — Regresión y decisión de activación | Horizontes, fases, modalidades y costes comparados | Política revisada, fallback estable, flags y criterios aprobados por separado |

Criterios comunes: determinismo y aislamiento multiatleta; frecuencia total sin sesiones extra; preservación de compatibilidad/capacidad; progresión explicada desde historia y parámetros aprobados; descarga/taper respetados; ningún objetivo de volumen reconstruido desde su propio resultado; ningún cero artificial; ninguna certificación de LOW; cambios de fingerprints solo por cambios reales de contenido o calendario; no modificar automáticamente planes aceptados. La repetición de 94/60/45 puede seguir siendo válida cuando un límite o la intención la justifique: no es un fallo por sí sola.

Se necesitan pruebas de historia escasa/atípica, diferentes niveles y distancias, techo vinculante frente a capacidad, transición entre fases, semanas parciales, mínimos incompatibles con frecuencia, largos consecutivos, dobles y suma temporal, targets sin referencias, estimadores heterogéneos y comparación antes/después por sesión/semana/fase. Reutilizar los cinco escenarios, 239 semanas y 70 pares protegidos; cualquier diferencia intencionada necesitará su propia revisión, sin actualizar snapshots para ocultarla.

## Estado al consolidar

8.1, 8.2, 8.2B y 8.2B.1 aportan comparación offline, evaluación observacional, composición opcional/evidencia y resolución transaccional de conflictos. La migración auxiliar 0029 ya fue aplicada y verificada en una intervención autorizada anterior; aquí no se ejecuta DDL. La validación manual comunicada por el usuario confirma visibilidad del nuevo plan. La lectura de consolidación distingue el preview efectivamente aceptado del de referencia de nueve sesiones: no se corrigen datos para hacer coincidir esa diferencia. 8.2C y 8.3 permanecen sin implementar.
