# 0.8G.3 · Preparación del entrenador adaptativo

Documento de diseño. No habilita automatismos, tareas periódicas, escrituras, migraciones ni cambios de planificación.

## Primer incremento propuesto · Vinculación de actividades

La primera decisión es determinar qué actividad corresponde a cada sesión y cuándo pedir revisión. Una coincidencia de fecha y deporte por sí sola puede confundir dos sesiones del mismo día. El resultado debe poder explicarse y corregirse antes de usarlo para valorar la ejecución.

### Punto de partida

Reutilizar `backend/app/application/planned_session_activity_matching.py`, PlannedTrainingSession, CompletedActivity y PlannedSessionActivityLink. La versión 0.8g.1 ya clasifica coincidencia clara, ambigua o ausente. Usa semana local, compatibilidad deportiva, duración y hasta cinco candidatos. Los umbrales existentes son 0,55 y 0,85, con margen mínimo de 0,12. La comprobación de otras sesiones próximas usa un día a cada lado. Una actividad de otra semana puede quedar fuera aunque la distancia temporal sea pequeña.

Mantener como referencia ese comportamiento y medir sus errores antes de proponer nuevos umbrales. Separar `find_candidates` y `evaluate_match` de `create_link`, `auto_match` y `unlink`. El primer ensayo solo invocaría las operaciones de lectura.

### Flujo propuesto

1. Delimitar atleta autorizado, plan y sesión efectivos. Usar la fecha local, el deporte, la duración prescrita y el identificador de sesión. Recuperar la versión y huella de origen cuando existan. Un preview sin aceptar y su calendario descartado no son sesiones ejecutables.
2. Filtrar actividades borradas, incompatibles o vinculadas a otra sesión. Distinguir duración en movimiento y transcurrida. Señalar zona horaria dudosa, datos incompletos y listas truncadas. No interpretar ausencia de sincronización como entrenamiento omitido.
3. Evaluar los candidatos sin escribir. Comprobar si la mejor actividad también compite por otra sesión. Comparar ambos lados de la relación y mostrar causas de ambigüedad. Mantener la regla semanal actual hasta evaluar explícitamente los casos domingo/lunes.
4. Devolver una propuesta versionada con referencias internas de sesión y actividad, evidencias, alternativas, margen, datos ausentes y motivo de abstención. Excluir trazas GPS, tokens, nombres y contenido bruto del proveedor de la telemetría.
5. En una fase posterior, una decisión explícita permitiría confirmar, corregir o desvincular. Releer bajo bloqueo por atleta, verificar que ninguna referencia haya cambiado, conservar unicidad y garantizar reintentos idempotentes. Una propuesta obsoleta requiere nueva revisión.

### Casos que requieren revisión

| Caso | Tratamiento propuesto |
|---|---|
| Doble convencional | Dos sesiones independientes. Evitar asignar la misma actividad dos veces. |
| Brick prescrito | Conservar identidad y ordinal de cada componente. Contrastar disciplinas y orden sin inventar una transición. |
| Una actividad multideporte sin segmentos fiables | Abstenerse de repartir minutos o carga entre componentes. |
| Dos grabaciones de una salida o dos proveedores | Marcar duplicidad potencial. Sin fusión ni borrado automático. |
| Sesión futura, actividad eliminada o plan archivado | No crear nuevas vinculaciones automáticas. Conservar la procedencia histórica. |
| Reimportación o corrección manual | Respetar la decisión humana y exigir revisión ante cambios incompatibles. |

## Validación antes de cualquier activación

Preparar ejemplos sintéticos y después una muestra autorizada y etiquetada, separando atletas y periodos entre ajuste y evaluación. Medir precisión de coincidencias claras, cobertura, falsos positivos, abstenciones, duplicados y correcciones por modalidad. Incluir cambios de hora, zonas desconocidas, semanas contiguas, sesiones fragmentadas, fuerza, bricks, concurrencia, datos históricos y aislamiento entre atletas. Comparar con 0.8g.1 sobre las mismas entradas y conservar ejemplos de desacuerdo.

Exigir cero cruces de atleta, reutilizaciones indebidas o cambios de planes en las pruebas. Acordar umbrales de precisión y cobertura antes del piloto. Sin evidencia suficiente, mantener la revisión manual. La reversión debe retirar las sugerencias nuevas sin deshacer vínculos confirmados.

Solo después de validar la identidad se evaluaría el paso de vínculos confirmados a calendar_execution, execution_evidence y execution_overview. La valoración de cumplimiento, las propuestas adaptativas y cualquier cambio de futuras sesiones son decisiones posteriores. V5 conserva su piloto independiente y las políticas experimentales mantienen sus permisos actuales.
