# Seguridad y tratamiento de datos

## Modelo de uso

QA Workbench es una utilidad de escritorio local accesible en el navegador. Se presupone un único usuario confiable del equipo, sin publicación remota. No es un SaaS, un sistema multiusuario ni un sandbox de ejecución.

## Controles implementados

- Escucha fija en 127.0.0.1, validación de host/origen y bloqueo de clientes no locales. Sin CORS, documentación pública de la API ni proxy headers.
- Cabecera de cliente obligatoria en mutaciones para reducir solicitudes entre sitios. CSP de origen propio, sin contenido remoto, anti-framing, no-referrer y respuestas no-store.
- Parámetros SQL enlazados, modelos de entrada estrictos y escape de texto en HTML/PDF.
- ZIP: validación de rutas, nombres reservados, colisiones, enlaces y tamaño. No se restauran carpetas de dependencias, archivos .env ni extensiones comunes de claves privadas.
- Lecturas estáticas acotadas, sin ejecutar código fuente ni seguir enlaces simbólicos. El análisis de secretos solo informa tipo, ubicación y severidad orientativa.
- Autorización explícita antes de comandos o peticiones HTTP; no se ejecutan automáticamente tras importar.
- Comandos sin shell de texto, argumentos separados, límite de duración y salida, filtrado en Windows para .cmd/.bat y entorno de variables reducido. Se intenta terminar el grupo de procesos al cancelar.
- HTTP GET con timeout, sin credenciales configurables, sin redirecciones, sin proxy de entorno y sin archivar cuerpos. Las consultas JSON se limitan a 1 MB.
- SQLite en memoria; sin historial persistente ni almacenamiento web. Archivos temporales eliminados al cerrar normalmente. Exportaciones solamente bajo demanda.

## Límites y responsabilidades

1. Un proceso local con los mismos permisos puede interactuar con el servicio. No existe autenticación multiusuario. No se debe exponer mediante LAN, proxy, túnel, Vercel ni plataforma pública.
2. El motor de comandos no aísla llamadas al sistema: los scripts pueden acceder a archivos, iniciar otros procesos, leer configuración propia de herramientas, modificar el proyecto o hacer conexiones de red. La autorización significa que el usuario confía en ese código. Un límite de tiempo no equivale a aislamiento de seguridad.
3. Los filtros de extensiones y patrones no garantizan identificar todos los secretos. El contenido importado puede tener información sensible en nombres o archivos no reconocidos. Revisá los proyectos antes de importarlos y los informes antes de compartirlos.
4. SQLite en memoria no evita posibles mecanismos de paginación del sistema operativo. Los ZIP y carpetas importados requieren archivos temporales; si el proceso termina abruptamente pueden quedar restos. No existe garantía de borrado criptográfico.
5. Las herramientas externas y el intérprete tienen sus propias configuraciones, actualización, privacidad y vulnerabilidades. En su caso deben auditarse por separado. No se ejecutó un pentest formal ni una auditoría de dependencias remota.
6. Las pruebas de cabeceras, HTML y secretos son comprobaciones limitadas, no certificaciones OWASP, WCAG, ISTQB ni un análisis de vulnerabilidades exhaustivo.
