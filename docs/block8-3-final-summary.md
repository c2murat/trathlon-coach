# 8.3 · Resumen final del 27/12/2026

El selector permite usar planificación convencional, individualizada V5 y evaluación experimental del calendario por solicitud. La autorización se comprueba en el servidor. El motor elegido y el efectivo pueden diferir. El recibo CONTROLLED_V1 conserva esa distinción junto a preferencias, versión, motivos y huella base. Los previews históricos siguen siendo legibles.

## Validación manual y comprobación independiente

La prueba manual confirmó el selector y la presentación de los largos, las diferencias entre calendarios y el orden del brick. Se verificaron los dos previews del ensayo mediante una transacción PostgreSQL REPEATABLE READ READ ONLY, comprobando el modo de lectura y terminando con rollback. Se omiten identificadores, huellas y datos del atleta en el repositorio.

| Solicitud | Largos | Efectivo | Estado |
|---|---|---|---|
| Individualizada V5 | Ambos fijos | HYBRID_VOLUME_V5 | Pendiente |
| V5 con optimización | Ambos flexibles | HYBRID_VOLUME_V5 | Pendiente |

En ambos casos coinciden las versiones del registro y del artefacto (algoritmo y configuración 0.8F.9). Se reconstruyeron las huellas completas y, separadamente, la huella de cada base sin el recibo de selección. Se verificaron las preferencias guardadas en cada solicitud y la posición de los largos fijos.

La comparación experimental conservó todas las fechas V5 por referencia de sesión. El candidato recibió cuatro vetos independientes.

- CONCENTRATION indica aumento de concentración.
- RELEVANT_BOUNDARY_COVERAGE_INSUFFICIENT indica cobertura exterior insuficiente para las reglas aplicables.
- SEARCH_LIMIT_FALLBACK_RETAINED indica que la búsqueda alcanzó su límite.
- WORSE_SCORE_NOT_READY indica que alguna semana empeoró según el criterio de referencia.

La propuesta y su brick quedaron exclusivamente en la comparación. No se aceptó ningún plan. La ruta positiva y el rollback se ejercitaron con datos sintéticos aislados.

## Disponibilidad para el piloto

Para un servidor de piloto restringido, habilitar TC_PLANNING_SELECTION_ENABLED y TC_PLANNING_V5_ENABLED únicamente en ese entorno. Mantener TC_PLANNING_OPTIMIZATION_ENABLED en false. Las banderas tienen alcance de servidor. El permiso de generación por sí solo no delimita una cohorte piloto.

La publicación del código conserva la opción habitual del servidor. No modifica la configuración desplegada. El distribuidor experimental sigue desactivado por defecto. Calibración y Strength Timing permanecen en shadow y la duración de fuerza conserva su cálculo anterior. No hay activación automática de planes.

El paso siguiente es evaluar la calidad de las vinculaciones con actividades completadas. Véanse la [preparación de 0.8G.3](0-8g-3-adaptive-coaching-preparation.md), la [entrega técnica](block8-3-delivery.md) y el [registro de consolidación](block8-3-git-consolidation-status.md).
