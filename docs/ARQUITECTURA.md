# Arquitectura

## Componentes

**Frontend:** HTML semántico, CSS responsive y módulos JavaScript. Consume la API REST del mismo origen, sin CDN ni almacenamiento local del navegador.

**Backend:** FastAPI sobre Uvicorn, limitado a loopback. Las rutas de importación validan los archivos; el catálogo detecta manifiestos y declara pruebas disponibles. El motor procesa una cola local de un trabajador y admite cancelación cooperativa.

**Base de datos:** SQLite URI compartida en memoria, con conexión ancla por sesión. Las transacciones se serializan mediante un bloqueo del proceso para evitar conflictos de escritura. El esquema se aplica desde database/migrations.

## Modelo relacional

- projects 1:N automations
- projects 1:N runs
- runs 1:N results

Cada ejecución conserva una instantánea del plan y genera un resultado por prueba, con orden, duración, estado, resumen y evidencias. Los argumentos del plan no se exportan con el JSON.

## Máquina de estados

Ejecución: queued → running → completed | cancelled | error.
Resultado: queued → running → passed | failed | error | skipped | cancelled.

**completed** indica que el procesamiento de la ejecución terminó, no que las pruebas aprobaron. Las incidencias se muestran por resultado. Un ejecutable inexistente o una prueba no aplicable se omite. Problemas de infraestructura, tiempos agotados y análisis incompletos no se registran como aprobados.

## Contratos

GET /api/projects, POST /api/projects/import-zip, POST /api/projects/import-folder, POST /api/projects/local, PATCH /api/projects/{id}
GET /api/projects/{id}/catalog, POST/PUT/DELETE /api/projects/{id}/automations
POST /api/runs, GET /api/runs, GET /api/runs/{id}, POST /api/runs/{id}/cancel
GET /api/runs/{id}/report.pdf, GET /api/runs/{id}/report.json
GET /api/session, DELETE /api/session

Las mutaciones requieren X-QA-Client: workspace. La aplicación cliente usa el mismo origen. No se autoriza su uso desde otro sitio.

## Rendimiento

Sin framework de compilación frontend, fuente WOFF2 local, CSS y JS estáticos; sin bibliotecas de gráficos. Inspección por archivos, límites de lectura y salida. Una ejecución activa a la vez evita competencia por CPU entre suites; máximo diez ejecuciones en cola/activas y cuarenta comprobaciones por ejecución.

Las importaciones de ZIP admiten hasta 150 MB comprimidos, 350 MB extraídos, 15.000 entradas y 20 MB por archivo. La selección de carpeta en navegador se limita a 900 archivos y 150 MB. Para repositorios grandes se recomienda registrar una ruta local. El análisis estático limita el recorrido a 12.000 archivos y la lectura textual a 1 MB por archivo.
