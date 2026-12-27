# Preparación de 8.3 · Propuesta sin implementar

## Decisiones que quedan abiertas

V5 conserva la autoridad cuando se selecciona. El calendario alternativo, la calibración individual y Strength Timing carecen de autorización para modificar un entrenamiento efectivo. Se conserva la duración legacy de fuerza. El cierre de 8.2C.5 y 8.2C.6 no habilita ninguna función de 8.3.

## Días preferidos y fechas fijas

Hoy una competición o una sesión con `flexible=false` queda fija. Una preferencia de largo o descanso es un criterio de ordenación. Una fecha anterior, por sí sola, tampoco fija una sesión. El máximo diario, el tiempo disponible acumulado, las incompatibilidades y la recuperación V5 se comprueban aparte. Una ventana exterior desconocida no equivale a descanso.

La pantalla actual ofrece las dos fechas y avisa cuando el largo sale de su día preferido. El motivo se expresa para la semana. No identifica qué restricción ha sido decisiva para cada fila ni distingue visualmente todos los fijos. En la tabla del ejemplo, la bici del jueves aparece antes que la carrera porque la tabla ordena por fecha y rol. El recuadro numerado del brick sí prescribe primero carrera y después bici. Solo el orden numerado es vinculante dentro de la propuesta.

Se propone para 8.3, pendiente de decisión del usuario y diseño.

- Mostrar por sesión «Fecha fija», «Día preferido» o «Sin preferencia», con origen y valor efectivo. Ofrecer por separado la posibilidad de bloquear una fecha. No interpretar automáticamente los valores actuales como bloqueos.
- Mostrar el cambio junto a su causa contrastada. Por ejemplo, «Sábado 9 → viernes 8. Separa la tirada de la bici del domingo. El sábado sigue siendo tu día preferido». Si la causa individual no está demostrada, comunicar solo el efecto semanal medido.
- Agrupar los componentes por identidad y orden del brick también en la tabla. Identificar con claridad el objetivo competitivo y separar la suma asignada de la carga estimada. Mantener las dobles ordinarias sin orden implícito.
- Informar si un cambio solo traslada el conflicto. Con disponibilidad de jueves a domingo y tres claves no se pueden dejar dos días de distancia entre claves consecutivas. En ese escenario separar los largos no redujo los pares exigentes.

## Condiciones antes de valorar una activación

1. Revalidar el mismo horizonte con contexto e intenciones idénticos, catálogo completo de fijos y cobertura suficiente a ambos lados. Verificar efectos por semana, disciplina y frontera. Hacer visible cualquier corte de búsqueda. Un mejor score aislado no basta.
2. Exigir evidencia independiente de contenido, construcción y carga del candidato. Hoy solo se conoce su asignación. Conservar fallback V5 si falta evidencia o existe un conflicto duro. Medir también posibles aumentos de concentración en ventanas móviles y la latencia síncrona.
3. Probar identidad estable al cambiar de semana y al repetir roles. Evitar duplicar minutos, frecuencia o puntos. No convertir una doble en transición solo por la fecha. Tres componentes requieren tres plazas y compatibilidad. Ningún tiempo entre sesiones se presume.
4. Mantener un control temporal separado de la calibración por deportista y disciplina. Una mejora inestable o evidencia parcial no justifican ajustar minutos ni aumentar la calidad declarada. No acoplar la calibración a la selección del calendario.
5. Repetir los cinco horizontes protegidos, seis modalidades, prioridades y casos limitados. Añadir revisión visual móvil y de escritorio de preferencias, orden del brick y fallback. Mantener cualquier aceptación real fuera de estas pruebas.

## Reversión

Mientras no se autorice otra política, desactivar los dos interruptores de observación y conservar la configuración de volumen anterior. Véanse los comandos y el alcance en [el cierre de validación](block8-2c-5-6-consolidation-status.md). No se propone migrar ni reescribir datos existentes.
