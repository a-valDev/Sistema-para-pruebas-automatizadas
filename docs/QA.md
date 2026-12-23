# Validación de la entrega v1.0

Fecha: 22 de diciembre de 2026 (Costa Rica).

Entorno de validación: Linux, Python 3.12.16, SQLite en memoria, Chromium headless y las versiones fijadas en requirements-lock.txt. El código JavaScript se comprobó con Node.js 24.24.0.

## Pruebas automatizadas

`python -B -m unittest discover -s tests -v`: **19 aprobadas, 0 fallidas**.

- Defensa de host/origen, cabecera de mutaciones, CSP y cache.
- Importación ZIP y carpeta, detección de manifiestos, exclusión de archivos privados.
- Rechazo de rutas ascendentes, absolutas, reservadas, enlaces y colisiones.
- Ejecución real de comandos Python y de un script npm detectado en un ZIP.
- Rechazo antes de autorizar comandos, ejecutables inexistentes, cancelación y timeout.
- Servidor HTTP de pruebas en loopback: contrato JSON aprobado, cabecera ausente, estado inesperado y latencia.
- Detección de un patrón ficticio de secreto sin conservar su valor.
- Generación real de PDF/JSON con hallazgos, eliminación de automatizaciones y limpieza del espacio.
- Cierre de sesión y reinicio con DB vacía; no se elimina una carpeta local original.

Las tres entradas JavaScript superaron `node --check`.

## Recorrido de interfaz

Probado en Chromium (1440 × 900 y móvil 390 × 844). En escritorio se verificó importación real de ZIP, detección de Python, búsqueda de catálogo, creación de automatización local, consentimiento, ejecución, detalle de fallos, exportación PDF, configuración y limpieza de sesión. En móvil se verificaron menú, catálogo y ausencia de desbordamiento horizontal de la página. No se observaron errores JavaScript sin capturar ni solicitudes externas durante el recorrido.

El PDF obtenido desde la interfaz tenía dos páginas A4; se renderizaron y revisaron ambas. Incluye resultados aprobados, fallos intencionales del ejemplo, una omisión y salida opcional de un comando, sin datos reales de una organización.

## Límites de esta validación

No se ejecutaron las plantillas externas de Cypress, Selenium, k6, Lighthouse ni Newman porque requieren herramientas y casos específicos del proyecto. Se validó la ejecución real de Python y npm. No se validó el iniciador PowerShell en Windows ni se efectuó un pentest independiente. El flujo CI incluye Windows y Linux para revisiones posteriores. Las dependencias exactas se comprobaron en el entorno de ejecución disponible, no se realizó una instalación limpia desde el registro externo. No se publicó el servicio en ninguna nube.
