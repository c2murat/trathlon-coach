# 8.3 · Activación controlada del motor de planificación

27/12/2026 · Rama `sprint-0.8a-authentication`. Antes del desarrollo se publicaron por push normal los commits 8ae3db4 y 68d5570. HEAD y el ref remoto coincidían en `68d5570a8d5a48277ad88aa3462579b0375074f4`. Para el cierre posterior véase [la consolidación Git](block8-3-git-consolidation-status.md). Se conservan las ediciones previas de index.html, MonthlyCalendar y los dos archivos PlanningFlowPages.

## Alcance y decisión

La configuración inicial oculta el selector. La ruta histórica y las políticas existentes se conservan. Con permisos, el usuario puede pedir planificación convencional, V5 o evaluación experimental sobre V5. La elección se aplica a una sola vista previa. La aceptación sigue siendo explícita y crea un borrador. Ninguna de las cinco variantes de 24 semanas es elegible para sustituir V5.

| Variante | Pares próximos V5 → propuesta | Máximo de minutos en tres días | Bricks propuestos | Semanas con corte |
|---|---:|---:|---:|---:|
| Burriana, nueve sesiones | 22 → 2 | 185 → 185 | 0 | 22 |
| Hellín B y Burriana A, siete | 20 → 1 | 172 → 193 | 1 | 20 |
| Natación/bici/carrera/fuerza 1/2/2/2 | 20 → 1 | 198 → 212 | 1 | 20 |
| Disponibilidad de jueves a domingo | 20 → 20 | 278 → 273 | 2 | 0 |
| 1/2/2/2 con ambos largos fijos | 20 → 20 | 198 → 236 | 1 | 1 |

La reconstrucción utilizó una lectura de PostgreSQL en transacción de solo lectura y cálculo en memoria con corte del 26/12/2026. La huella base personalizada coincidió. Cada horizonte presenta 44 lados conocidos, dos parciales y dos desconocidos. No se detectaron nuevos conflictos duros, de identidad, recuperación o separación entre semanas comprobables. No se puede certificar el exterior. En nueve sesiones existe uso de descanso preferido en V5. Con disponibilidad limitada quedan cuatro intenciones sin colocar y separar los largos traslada el conflicto. En la variante personalizada se incumple 19 veces la preferencia del largo en el candidato y ninguna con ambos días fijos. El máximo móvil sube en tres variantes pese a conservarse el máximo diario. No se han aceptado propuestas reales.

## Contratos y control

- `GET /planning/previews/options` exige permiso de generación. Devuelve modos y política habitual. `POST /planning/previews` admite el campo opcional `"engine":{"mode":"optimized","fixed_run":false,"fixed_bike":false}`. Los otros valores de mode son `classic` y `v5`. Omitir engine conserva el comportamiento anterior. Se rechazan solicitudes no autorizadas con 403.
- El servidor copia localmente la configuración. El modo clásico usa LEGACY y V5 usa HYBRID_VOLUME_V5 con recuperación. Los bloqueos de largo se aplican al colocar y redistribuir. Si falta el día fijo, es incompatible o el largo queda sin colocar, la solicitud falla. La disponibilidad es obligatoria. Los descansos preferidos conservan el significado histórico en la base y vetan el candidato si se ocupan. Para excluir completamente un día se debe dejar sin disponibilidad en la solicitud.
- `controlled_planning` reutiliza distribución V1, coordinación 6.4, validación 6.5 y evaluación conjunta del bloque 7. Una pasada hacia delante, hasta 12 000 nodos por llamada semanal. Se rechazan cortes, peor valoración, conflictos, identidad alterada, cobertura relevante insuficiente y calendario incompleto. Solo se tolera una frontera desconocida en una semana intacta cuando el validador no necesita fechas exteriores. Una semana modificada requiere ambos lados conocidos.
- Se preservan frecuencia por intención, sesiones fijas, contenido, tiempos, carga asignada, recuperación y capacidad. No se admite aumento de pares próximos internos o entre semanas, máximo diario, sesiones adicionales en un mismo día ni pico móvil de minutos en tres días consecutivos. Esta última ventana es una salvaguarda conservadora de esta entrega, sin interpretación fisiológica.
- Se exige una reducción de pares o una prescripción de brick validada. Se repite la búsqueda y se comparan fechas y componentes. Se reconstruyen los workouts con sus configuraciones originales y se contrastan con los borradores por intención. Se exige ausencia de intenciones sin colocar, cobertura de estimación completa y equivalencia de carga y calidad por semana. Los datos observados futuros siguen siendo desconocidos. Si falta evidencia, hay inestabilidad o falla la validación se conserva V5 para todo el horizonte. No se mezclan semanas.
- BRICK_V1 requiere objetivo A/B, orden de segmentos compatible, antecedentes suficientes en 28 días, fase BUILD o SPECIFIC y componentes flexibles compatibles, sin largos y con una clave como máximo. Se excluyen eventos y días protegidos. Se comprueban identidad, orden, modalidad, duración y suma de carga. El brick agrupa las mismas sesiones. Una doble convencional carece de prescripción de transición. No se añaden minutos ni horarios.
- `engine` guarda CONTROLLED_V1, solicitud, preferencias de esa generación, volumen efectivo, huella base, comparaciones y motivos. El informe de 8.2C.6 sigue siendo observacional. Solo el recibo efectivo identifica el calendario elegido. La huella del artefacto incluye ese recibo. Un preview anterior sin recibo conserva su identidad. El plan enlaza su fuente mediante source_preview_id y expone la versión y huella de origen. El vínculo de componente usa identidad y ordinal en la descripción, contrastados con fecha, deporte y rol.
- La aceptación comprueba la huella esperada, versiones, permisos efectivos, calendario y objetivos vigentes. Mantiene bloqueo por atleta, control de solapamiento, revisión de archivado explícita, idempotencia y rollback transaccional. No hay migración ni sustitución automática. Calibración y Strength Timing continúan en shadow. La fuerza conserva duración legacy y la carga mantiene su incertidumbre. No se ha iniciado el entrenador adaptativo.

## Capturas e interpretación

Componentes React renderizados localmente en Edge con el CSS del build. Son dos ejemplos separados sin sesión de usuario. La primera imagen ilustra un bloqueo de carrera. La segunda utiliza dos largos flexibles y una semana ficticia para evitar publicar calendarios personales.

![Selector con carrera fija y bici flexible](assets/block8-3/selector.png)

![Semana del 4 al 10 de enero con V5 efectivo y brick propuesto](assets/block8-3/week.png)

El jueves 7 se propone bici de 40 min seguida por carrera de 20 min. La carrera venía del miércoles. Son dos sesiones y 50 unidades asignadas. La tirada del sábado pasa al viernes. Los pares cercanos bajan de uno a cero esa semana. El efecto se mide en conjunto, sin atribuir causalidad individual a cada movimiento. El plan aceptable en ese ejemplo sigue siendo V5.

## Activación local y reversión desde CMD

Desde la raíz, usar solo una base de pruebas ya migrada con atleta y objetivos sintéticos. Definir TC_TEST_DATABASE_URL con la URL de esa base aislada antes de abrir el servidor. El siguiente bloque evita arrancar con la base habitual si falta la variable.

```bat
cd backend
if not defined TC_TEST_DATABASE_URL exit /b 1
set "TC_DATABASE_URL=%TC_TEST_DATABASE_URL%"
set "TC_AUTH_MODE=development"
set "TC_PLANNING_SELECTION_ENABLED=true"
set "TC_PLANNING_V5_ENABLED=true"
set "TC_PLANNING_OPTIMIZATION_ENABLED=true"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En otra consola desde la raíz ejecutar `cd frontend` y `npm.cmd run dev`. Abrir http://127.0.0.1:5173/calendar/planning/new con permiso de generación. Escoger los objetivos y el motor, revisar días y confirmar disponibilidad. Generar solo una vista previa de prueba. Comparar fechas, motivos, motor efectivo y componentes. Para comparar V5 directamente, elegir Individualizada V5 y generar otra vista previa con las mismas entradas. No guardar preferencias ni aceptar para la revisión visual.

La primera bandera autoriza el selector y la opción clásica. La segunda añade V5 y la tercera permite solicitar el candidato si V5 está autorizado. Cada una vale false por defecto. No hace falta modificar TC_HYBRID_VOLUME_POLICY ni activar el antiguo panel de distribución. Para retirar la optimización, parar el proceso, poner TC_PLANNING_OPTIMIZATION_ENABLED a false y reiniciar. Para retirar todo el selector, repetir con las tres a false. Los borradores existentes conservan su calendario. Un preview controlado pendiente cuyo motor efectivo ha sido retirado no se puede aceptar. No se revierte automáticamente un plan ya aceptado.

## Validación reproducible sin servidor ni base real

Desde la raíz en CMD, con las dependencias del proyecto instaladas, se puede verificar la ruta positiva y negativa sin generar datos persistentes.

```bat
cd backend
set "TC_AUTH_MODE=development"
set "TC_DATABASE_URL=sqlite+pysqlite:///:memory:"
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_controlled_planning.py tests/test_distribution_review.py
.venv\Scripts\python.exe -B -m scripts.audit_distribution_review
.venv\Scripts\python.exe -m compileall -q app scripts tests
cd ..\frontend
npm.cmd test
npm.cmd run build
cd ..
git diff --check
```

La prueba positiva proporciona solo en memoria dos fronteras exteriores sintéticas conocidas vacías y referencias de potencia, ritmo y CSS. Con cinco sesiones semanales genera dos bricks, comprueba los componentes guardados y ensaya un fallo tras la primera sesión antes de aceptar en SQLite. El servidor ordinario no infiere una semana vacía a partir de datos ausentes. No hay fuente adicional de cobertura exterior en esta entrega. La optimización seguirá siendo poco frecuente y la evaluación es síncrona. En el replay de nueve sesiones tardó aproximadamente 63 segundos incluyendo la generación base.

## Evidencia de ejecución

- Backend completo en cuatro particiones disjuntas con bases de prueba y directorios temporales aislados. 881 + 970 + 678 + 6 = 2535 pruebas anteriores. Las seis pruebas nuevas se ejecutaron aparte. Total de 2541 pruebas únicas superadas. La última ejecución de integración pasó 64 casos, de los que 58 ya estaban en las particiones. La verificación compara por fecha y rol los modelos completos de los workouts persistidos, incluidos los campos opcionales nulos.
- Compileall de app, scripts y tests y git diff --check correctos. Git avisó sobre la conversión LF/CRLF en dos archivos frontend con cambios previos.
- Frontend completo con 445 pruebas en 55 archivos. Build estándar con tsc -b y Vite 6.4.3, 123 módulos. Se usó una copia aislada sin .env y con las mismas dependencias para permitir la creación del proceso esbuild en Windows.
- Cinco escenarios protegidos en 239 semanas. Los 70 pares fueron idénticos byte a byte. La comparación histórica dio 231 iguales, cinco mejores y tres peores. Se conservaron 468 casos parciales de fuerza sin elegibilidad temporal.
- Triatlón, duatlón, acuatlón, carrera, ciclismo y natación sintéticos, siete semanas cada uno. Cero pares próximos antes y después y ningún brick en esa serie. La prescripción positiva se verifica por separado.
