# 8.2C.5 · Preparación de la calibración de carga

Documento de diseño para el siguiente incremento. La consolidación 8.2C no activa ninguna calibración.

## Punto de partida

El presupuesto semanal, la carga asignada a las intenciones, la estimación del workout y la carga ejecutada son magnitudes distintas. La cobertura completa de pasos tampoco garantiza que las referencias fisiológicas sean fiables. Una competición sin medición deja incertidumbre adicional incluso cuando todos los entrenamientos están estimados.

La configuración base mantiene la planificación clásica. Las políticas experimentales requieren `TC_HYBRID_VOLUME_ENABLED=true`. Los selectores de V1 a V5 son `recent`, `multi`, `continuity`, `progressive` y `recovery`. La duración de fuerza pertenece a la ruta legacy. Strength Timing solo observa. El distribuidor experimental permanece desactivado.

## Diseño propuesto para revisión

1. Congelar por escenario las entradas, fecha de corte, política, contexto y versión de estimación. Usar muestras sintéticas o autorizadas y separar los conjuntos de ajuste y validación por atleta y fecha. No exportar identificadores ni historiales al repositorio.
2. Partir de la reconciliación de carga almacenada en el artefacto. Contrastar presupuesto, asignación, estimación y ejecución vinculada por sesión, disciplina, rol y semana. Diferenciar ausencias de asignación, de construcción y de medición. No imputar cero a resultados desconocidos.
3. Separar métodos de potencia, ritmo, natación y fuerza. Registrar unidad, antigüedad de referencia, cobertura, calidad y pasos sin estimar. Separar semanas parciales, descarga, competición y recuperación. Usar la fase semanal persistida para agrupaciones y la fase de sesión para explicar el workout.
4. Informar sesgo con signo, error absoluto mediano, dispersión y tamaño de muestra. Solo calcular desviación relativa con denominador positivo y magnitudes comparables. Presentar resultados por calidad y cobertura antes de agregar. Definir los umbrales de aceptación con evidencia antes de activar cambios.
5. Contrastar estimación y ejecución únicamente cuando exista vinculación verificable. No inferir la carga de una prueba a partir del total diario. Revisar por separado las diferencias que procedan de falta de datos, limitaciones del calendario o una composición distinta a la solicitada.
6. Evaluar primero en modo observacional con las seis rutas y las seis modalidades sintéticas. Mantener el control de cinco escenarios y 70 comparaciones. Exigir reversibilidad, trazabilidad y medición de coste antes de proponer una política activa.

## Invariantes

El análisis no debe cambiar sesiones, fases, restricciones de recuperación, frecuencia, pasos ni fechas para acercar la estimación al presupuesto. Las preferencias explícitas y los máximos conservan su precedencia. Los entrenamientos futuros no constituyen evidencia ejecutada. Los previews ya guardados y planes aceptados conservan su identidad y contenido.
