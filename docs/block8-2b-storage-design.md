# 8.2B — Diseño de persistencia auxiliar

No se ejecuta esta migración sobre bases reales durante el desarrollo. El diseño precede a cualquier aplicación real; se validará únicamente en bases aisladas.

Se proponen dos tablas aditivas, sin alterar filas o columnas existentes:

- `planning_preference_frequencies`: una composición opcional JSON por versión de preferencias, FK con borrado en cascada. El contrato de dominio conserva un único campo opcional `discipline_sessions_per_week`; suma igual a frecuencia total y fuerza coherente. NULL/ausencia conserva el comportamiento y la identidad canónica anteriores.
- `planning_preview_evidence`: evidencia capturada al generar un preview nuevo, FK con borrado en cascada. Vinculada a atleta, contexto, plan y fingerprint del artefacto. Conserva el informe de intención legacy cuando no está en el artefacto y referencias explícitas entre intents y workouts. Las referencias a workouts asignados usan índices y fingerprints del artefacto verificado; solo un workout construido no asignado necesita contenido adicional. Reutiliza contratos 7.1, sin reconstrucción retrospectiva.

No se modifica el artefacto fingerprinted para mejorar cobertura. La evidencia auxiliar no alimenta el planificador ni aceptación. Un preview antiguo sin captura mantiene desconocidos reales. No se rellenan desde sesiones asignadas. La retención sigue la vida del preview o versión de preferencias, sin cachés independientes o datos de actividad nuevos.

Instalar la tabla habilita la captura de evidencia en previews nuevos aunque el panel esté desactivado; permite consultar esa evidencia al habilitarlo después. Capturar no ejecuta los cuatro evaluadores. Desactivar el flag oculta las consultas observacionales, pero no elimina snapshots o preferencias ni deshabilita esta captura. Este comportamiento de almacenamiento debe revisarse antes de autorizar la migración real.

Compatibilidad anterior a la migración: se comprueba la existencia de las tablas; automático y lectura de previews antiguos siguen operativos. Guardar frecuencias personalizadas sin tabla devuelve conflicto explícito; nunca se descartan silenciosamente. La nueva evidencia solo se conserva si existe la tabla. No se aplica DDL automáticamente al arrancar la aplicación.

La migración se entrega para revisión y ejecución separada autorizada. Pruebas sobre bases desechables comprobarán upgrade, downgrade sin cambios en filas anteriores, aislamiento entre atletas y conservación byte a byte del artefacto. No se usa un nuevo algoritmo deportivo o fórmula de carga.
