# Consolidación de planificación 8.1 a 8.2B.1

Rama `sprint-0.8a-authentication`. Base `a913c30e186f1ffc534757019588c4af299832ea`. Los documentos de entrega describen el momento de cada bloque. La aceptación manual y las comprobaciones siguientes son posteriores.

## Resultados por árbol

| Bloque | Referencia | Backend dirigido | Frontend limpio | Build |
|---|---|---:|---:|---|
| 8.1 | `05f9a95` | 358 | Sin cambios | Sin cambios |
| 8.2 | `e479e2d` | 372 | 400 | Correcto |
| 8.2B | `3475f19` | 436 | 405 | Correcto |
| 8.2B.1 | Commit que añade este informe | 457 | 421 | Correcto |

Cada fila representa una copia acumulativa desde la base. Se cotejaron los archivos con los objetos Git, se compiló Python y se verificó el diff preparado. Los recuentos se solapan y no se suman. Para obtener hashes completos y rutas por entrega, ejecutar desde esta revisión `git log --reverse --format="%H %s" --name-only a913c30..HEAD`.

El árbol local conserva cuatro archivos con cambios ajenos y pasa 428 pruebas. Los siete casos adicionales pertenecen a PlanningFlowPages.test.tsx. La primera copia del cuarto bloque conservaba una etiqueta local sin su prueba y falló una aserción. Se aisló la etiqueta junto a los cambios ajenos y se repitió la suite sin cambiar la aserción. También quedan fuera index.html, los cambios de MonthlyCalendar y los demás cambios previos de PlanningFlowPages. Las copias, configuraciones privadas, evidencias e históricos locales quedan fuera de los commits.

## Validación global

La suite backend completa pasó con 2.454 pruebas y ocho advertencias. La primera ejecución obtuvo 2.371 éxitos, 81 errores de permisos de temporales y dos fallos en configuración de OAuth y espera de 0,5 s del almacén simulado. Se repitió íntegra con el mismo código, un directorio temporal exclusivo, configuración aislada y bases PostgreSQL de prueba. No se modificaron pruebas ni tiempos de espera. Conviene vigilar la sensibilidad de ese caso a la carga del equipo. Pasaron también 153 pruebas específicas de aceptación, concurrencia, conflictos, ciclo de vida, frecuencias y aislamiento multiatleta.

El auditor reprodujo cinco escenarios completos y 239 semanas. Las propuestas dieron 231 comparaciones iguales, cinco mejores y tres peores. Se conservó la referencia en todas las semanas. Se verificaron 70 pares idénticos byte a byte y seis horizontes sintéticos con resultados efectivos idénticos. El distribuidor experimental sigue desactivado. Strength Timing permanece en shadow con 468 estimaciones parciales, cero elegibles, cero activaciones y duración legacy intacta.

## Aceptación manual

Se consultó PostgreSQL en una transacción REPEATABLE READ READ ONLY con rollback. Se verificaron la revisión 0029, la huella del artefacto, su propietario, las fechas del plan y la relación única con el preview aceptado. El plan es un borrador visible. El preview de nueve sesiones usado en la guía anterior sigue pendiente. La semana comprobada en el aceptado contiene dos sesiones por cada una de las cuatro disciplinas.

De 199 entradas, la competición se excluye por la regla de aceptación. Coinciden las 198 claves únicas de fecha, deporte, tipo y duración y las 198 definiciones de workout después de aplicar la validación del modelo persistente, que explicita opcionales nulos. El borrador anterior está archivado con 250 sesiones. Hay tres vínculos en tres sesiones, todos anteriores a la aceptación y con actividad existente. El inventario previo permite contrastar los recuentos, sin una lista anterior de identificadores individuales de vínculos. Cero cruces de fechas entre planes draft o active del mismo deportista.

El usuario comprobó la visibilidad en el calendario. No se repitió la aceptación ni se modificaron datos o esquemas reales. El archivado afecta al plan completo. La restauración como borrador exige ausencia de solapamientos.

## Alcance siguiente

La [preparación de 8.2C](block8-2c-planning-preparation.md) distingue límites de duración, presupuesto y estimación de carga. No se implementan 8.2C ni 8.3. La publicación se comprueba después del commit comparando su hash con el de la rama remota.
