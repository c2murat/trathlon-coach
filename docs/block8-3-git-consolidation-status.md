# 8.3 · Consolidación Git

El cierre se identifica por el commit `feat(planning): introduce controlled planning engine selection and candidate eligibility` en la rama `sprint-0.8a-authentication`. Su padre es `68d5570a8d5a48277ad88aa3462579b0375074f4`. La publicación comprende la implementación, pruebas, documentación y capturas de demostración. La publicación en Git no despliega ni activa políticas.

## Alcance del índice

Se seleccionaron únicamente los archivos del bloque. En MonthlyCalendar.tsx y PlanningFlowPages.tsx se separan los cambios por contenido para conservar las ediciones previas fuera del commit. Se excluyen íntegramente los cambios locales de index.html y PlanningFlowPages.test.tsx. También quedan fuera copias de seguridad, registros de ejecución, datos personales, identificadores de pruebas manuales, bases de datos y configuración privada.

## Controles de cierre

| Control | Resultado de cierre |
|---|---|
| Backend | 2541 pruebas únicas superadas en cuatro particiones disjuntas (808 + 807 + 920 + 6) |
| Frontend de trabajo | 445 pruebas superadas en 55 archivos |
| Frontend del commit | 438 pruebas superadas en 55 archivos al excluir siete pruebas locales ajenas |
| Build estándar | npm.cmd run build en ambas copias aisladas sin .env |
| Compilación Python | compileall de app, scripts y tests |
| Regresión protegida | Cinco escenarios, 239 semanas y 70 pares de archivos idénticos byte a byte |
| Distribución sintética | Triatlón, duatlón, acuatlón, carrera, ciclismo y natación |
| Integridad Git | diff --check, diff --cached --check y comparación del índice con la copia validada |

Las copias de frontend utilizan las dependencias instaladas sin modificar versiones. El backend usa bases de prueba y directorios temporales separados. Las consultas de los dos previews del ensayo manual se realizan aparte en una transacción de solo lectura. El [resumen de cierre](block8-3-final-summary.md) describe sus resultados.

## Verificación de la publicación

Para verificar la publicación sin depender de una referencia remota almacenada en caché, comparar los dos hashes que devuelven estos comandos al cerrar la entrega.

```bat
git rev-parse HEAD
git ls-remote origin refs/heads/sprint-0.8a-authentication
git log -1 --format=oneline
git diff --cached --stat
git status --short --branch
```

El hash definitivo se comunica tras el push. El índice debe quedar vacío y las cuatro ediciones locales deben permanecer sin preparar. El procedimiento de reversión funcional consiste en retirar las capacidades del servidor de piloto según la [guía de entrega](block8-3-delivery.md). Ningún cambio de configuración sustituye planes existentes.
