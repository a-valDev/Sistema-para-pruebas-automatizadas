# QA Workbench

Herramienta local para preparar y ejecutar comprobaciones de calidad de software. Separa la gestión de proyectos, el catálogo de automatizaciones, la ejecución, la evidencia y la generación de informes.

El proyecto es una evolución independiente del enfoque de un centro de QA. No contiene rutas, fuentes, datos, credenciales, nombres de clientes ni pruebas específicas de organizaciones.

## Requisitos

- Python 3.12.
- Un navegador moderno.
- Para comandos externos: las herramientas del proyecto deben estar instaladas previamente. No se instalan dependencias de proyectos automáticamente.

## Inicio en Windows

Abrir PowerShell en la carpeta raíz y ejecutar:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\INICIAR.ps1
```

También se puede abrir `INICIAR.cmd`. El script crea un entorno virtual de Python e instala las dependencias fijadas la primera vez (esta instalación sí necesita conexión al registro de paquetes). No cambia la política de ejecución del sistema de forma permanente.

Abrir **http://127.0.0.1:8765**. Detener el proceso con Ctrl+C.

## Inicio manual

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -B -m backend
```

Linux/macOS con Python 3.12: `sh scripts/start.sh`.

Si el puerto 8765 está ocupado, ejecutar `python -B -m backend --port 8766` dentro del entorno virtual y usar esa URL local.

## Flujo de trabajo

1. Importar un ZIP, seleccionar una carpeta o registrar una ruta local. Si el proyecto ya tiene sus dependencias instaladas, la ruta local es la opción más práctica.
2. Revisar las tecnologías detectadas y configurar, si aplica, la URL del servidor de desarrollo o entorno de pruebas.
3. Seleccionar comprobaciones del catálogo; crear otras desde **Nueva automatización**.
4. Confirmar expresamente las solicitudes HTTP o los comandos que formen parte de la ejecución.
5. Revisar el estado de cada prueba y sus hallazgos, incluidos ubicación, severidad orientativa, resultado esperado y obtenido cuando corresponda.
6. Descargar PDF o JSON si se necesita conservar evidencia. El historial de la aplicación se pierde al cerrar el proceso.

## Alcance de las comprobaciones

| Comprobación | Implementación |
| --- | --- |
| Inventario y README | Lectura acotada de la estructura |
| JSON y Python | Validadores de sintaxis sin ejecutar código |
| HTML | Idioma, título y atributo alt en archivos HTML estáticos |
| Posibles secretos | Patrones heurísticos, sin exponer coincidencias |
| Dependencias Node | Presencia de lockfile reconocido |
| HTTP/JSON | Estado esperado, propiedades JSON, cabeceras, latencia |
| Compilación y pruebas existentes | Scripts y ejecutables locales detectados; autorización obligatoria |

La plataforma no genera automáticamente los casos funcionales específicos de una aplicación desconocida. No interpreta reglas de negocio ni sustituye una auditoría de seguridad. Los marcos Cypress, Playwright, Vitest, Selenium, k6, Newman, Lighthouse, axe, ESLint y Prettier se pueden configurar por CLI. Las pruebas que dependen de ellos requieren su instalación, sus propios casos y una configuración válida.

Consultá [docs/AUTOMATIZACIONES.md](docs/AUTOMATIZACIONES.md) para ejemplos y adaptación a otros stacks.

## Organización

```text
backend/
  app/
    main.py          API local y validaciones
    config.py        límites y directorio temporal
    projects.py      importación segura y detección
    catalog.py       catálogo y adaptadores
    checks.py        inspecciones y pruebas HTTP
    runner.py        cola, comandos y cancelación
    storage.py       acceso a SQLite en memoria
    reports.py       generación PDF
database/
  migrations/        esquema relacional
frontend/
  index.html         estructura de la interfaz
  assets/            estilos, módulos JS, fuentes locales
tests/               integración y regresiones de seguridad
docs/                arquitectura, operación y validación
scripts/             inicio para Linux/macOS
.github/             CI y plantilla de PR
```

## Privacidad

El servidor escucha exclusivamente en loopback. No hay cuentas, telemetría, analítica, cookies propias ni almacenamiento del navegador. SQLite existe en memoria durante la sesión; las copias de importación son temporales. La opción **Limpiar sesión** elimina el contenido administrado por la herramienta. La aplicación no altera ni elimina los proyectos registrados mediante ruta local; un comando de proyecto expresamente autorizado puede hacerlo, porque se ejecuta con los permisos del usuario.

El proceso debe cerrarse normalmente para limpiar las copias temporales. Un apagado forzoso puede dejar archivos en el directorio temporal del sistema; no se garantiza borrado seguro a nivel de disco, aislamiento de código ni protección frente a otros procesos con los mismos permisos. La captura de salida de comandos es optativa y limitada; los patrones de redacción no detectan todos los secretos posibles.

Las pruebas HTTP y comandos pueden realizar conexiones si los autorizás. No publiques el servicio en Internet, ni lo expongas mediante túneles o proxies. Para proyectos o dependencias desconocidos, usá una VM o un contenedor aislado.

[SECURITY.md](SECURITY.md) · [Arquitectura](docs/ARQUITECTURA.md) · [Validación](docs/QA.md)

## Validación

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

El repositorio incluye pruebas de integración que ejecutan REST, SQLite, importaciones válidas e inválidas, pruebas HTTP contra un servidor local controlado, comandos, cancelación, informes y limpieza de sesión.
