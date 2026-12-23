# Definir automatizaciones

El catálogo inicia con siete comprobaciones genéricas. Una vez configurada la URL base, se añaden disponibilidad, tiempo de respuesta y cabeceras. Los adaptadores proponen scripts npm/pnpm/yarn/bun según los manifiestos, Pytest, .NET, Maven, Gradle, Go, Cargo, CTest y Composer cuando aplica.

Un repositorio con muchas aplicaciones puede importarse por subproyecto. Para una automatización de comando, el campo subcarpeta de trabajo permite indicar una ruta relativa al proyecto. No se ejecutan comandos por detección.

## Casos HTTP

Ejemplo de contrato JSON:

- Nombre: API de inventario
- Tipo: Contrato JSON
- Ruta: /api/items
- Estado: 200
- Propiedades: data, status

La prueba comprueba estructura y presencia, no valores ni validación completa de esquemas OpenAPI. No se conserva el cuerpo.

Ejemplo de cabeceras: X-Content-Type-Options, Content-Security-Policy. Ajustá las expectativas según tu arquitectura.

Ejemplo de latencia: tres solicitudes secuenciales, máximo 1500 ms. Es una comprobación de tiempo hasta recibir cabeceras, no una prueba de carga ni un benchmark.

## Comandos personalizados

Seleccionar tipo Comando local. Se recomienda usar las plantillas disponibles y revisar los argumentos. Cada argumento se escribe en una línea diferente.

| Herramienta | Ejecutable | Argumentos de ejemplo |
| --- | --- | --- |
| Node.js | npm | run / test |
| Cypress | node_modules/.bin/cypress | run |
| Vitest | node_modules/.bin/vitest | run |
| Playwright | node_modules/.bin/playwright | test |
| Prettier | node_modules/.bin/prettier | --check / . |
| ESLint | node_modules/.bin/eslint | . |
| Python / Selenium | python | -m / pytest / -q |
| .NET | dotnet | test / --no-restore |
| Java Maven | mvn | -o / test |
| k6 | k6 | run / tests/performance.js |
| Newman | newman | run / tests/collection.json |
| Lighthouse | lighthouse | URL del entorno de pruebas / --quiet / --output=json / --output-path=stdout |
| axe CLI | axe | URL del entorno de pruebas |

Las rutas son ejemplos: se deben sustituir por las reales del proyecto, y las herramientas deben estar instaladas antes de ejecutar. No se descargan Cypress, k6, navegadores ni dependencias de los proyectos. Los procesos externos pueden tener políticas propias de red y archivos; revisar sus opciones.

El resultado del comando se interpreta exclusivamente a partir del código de salida. La salida filtrada se conserva en memoria solo si se habilita explícitamente; no se analizan automáticamente todos los formatos de reporte nativos de cada herramienta.

## Evidencias

Para comprobaciones internas, la herramienta describe el hallazgo y su ubicación sin copiar líneas originales ni valores de credenciales. Para comandos, el reporte incluye el código de salida y, si se activó, una salida acotada y filtrada. No se inventan casos de prueba ni resultados.
