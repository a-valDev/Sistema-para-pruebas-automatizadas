"""Test definitions and technology-specific suggestions. Nothing executes on discovery."""
import json
from pathlib import Path
import shutil
from .projects import safe_regular

STATIC = [
    ("inventory", "Inventario del proyecto", "Archivos y extensiones detectados; comprueba que el proyecto tenga contenido."),
    ("documentation", "Documentación básica", "Comprueba README y documentación de uso."),
    ("json", "Sintaxis JSON", "Valida el formato de los archivos JSON del código fuente."),
    ("python", "Sintaxis Python", "Analiza el AST de los archivos .py sin importarlos ni ejecutarlos."),
    ("html", "Estructura HTML", "Verifica título, idioma y texto alternativo en HTML estático; no es una certificación WCAG."),
    ("secrets", "Indicadores de secretos", "Detecta posibles claves y tokens por patrones; nunca muestra los valores."),
    ("lockfile", "Reproducibilidad de dependencias", "Comprueba la presencia de lockfiles en proyectos Node.js."),
]
KINDS = {
    "http": "Disponibilidad HTTP",
    "json_api": "Contrato JSON",
    "headers": "Cabeceras de seguridad",
    "latency": "Latencia HTTP",
    "command": "Comando local",
}

def task(id, name, kind, description, config=None, selected=False, group="Código fuente", requires_trust=False):
    return {"id":id, "name":name, "kind":kind, "description":description, "config":config or {},
            "selected":selected, "group":group, "requires_trust":requires_trust}

def suggestions(root):
    root = Path(root)
    items = []
    def command(id, name, exe, args, desc, group="Pruebas de proyecto", cwd="."):
        items.append(task(id,name,"command",desc,{"executable":exe,"args":args,"timeout":180,"cwd":cwd},False,group,True))
    p = root / "package.json"
    if safe_regular(p,root) and p.stat().st_size <= 1024*1024:
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
            scripts = data.get("scripts", {})
            pm = "pnpm" if (root/"pnpm-lock.yaml").exists() else "yarn" if (root/"yarn.lock").exists() else "bun" if (root/"bun.lock").exists() else "npm"
            for script, title in [("test","Pruebas del proyecto"),("test:unit","Pruebas unitarias"),("test:integration","Pruebas de integración"),("test:e2e","Pruebas E2E"),("lint","Análisis lint"),("typecheck","Validación de tipos"),("check","Verificación del proyecto"),("format:check","Formato de código"),("build","Compilación")]:
                if script in scripts:
                    command("script-"+script,title,pm,["run",script],f"Ejecuta el script {script} declarado por el proyecto.")
            deps = set(data.get("dependencies",{})) | set(data.get("devDependencies",{}))
            # Use only already installed local binaries, never automatic npx downloads.
            for dep, name, executable_args in [
                ("cypress","Cypress E2E",["cypress","run"]),
                ("vitest","Vitest",["vitest","run"]),
                ("@playwright/test","Playwright",["playwright","test"]),
                ("jest","Jest",["jest","--ci"]),
                ("eslint","ESLint",["eslint","."]),
                ("prettier","Prettier",["prettier","--check","."]),
            ]:
                if dep in deps:
                    command("tool-"+dep,name,"node_modules/.bin/"+executable_args[0],executable_args[1:], "Requiere herramienta local instalada. No instala paquetes automáticamente.")
        except (ValueError, TypeError, OSError, AttributeError):
            pass
    if any((root / x).exists() for x in ("pyproject.toml","requirements.txt","pytest.ini","setup.py")):
        command("python-pytest","Pytest","python",["-m","pytest","-q"],"Ejecuta pruebas existentes; debe estar instalado pytest.")
    if list(root.glob("*.sln")) or list(root.glob("*.csproj")):
        command("dotnet-test",".NET Test","dotnet",["test","--no-restore"],"Ejecuta pruebas .NET; requiere SDK y dependencias restauradas.")
        command("dotnet-build",".NET Build","dotnet",["build","--no-restore"],"Compila el proyecto sin restauración automática.")
    if (root/"pom.xml").exists():
        command("maven-test","Maven Test","mvn",["-o","test"],"Ejecuta pruebas Java sin descargar dependencias.")
    if (root/"build.gradle").exists() or (root/"build.gradle.kts").exists():
        command("gradle-test","Gradle Test","gradle",["--offline","test"],"Ejecuta pruebas del proyecto sin resolver dependencias por red.")
    if (root/"go.mod").exists():
        command("go-test","Go Test","go",["test","./..."],"Ejecuta pruebas de paquetes Go.")
    if (root/"CMakeLists.txt").exists():
        command("ctest","CTest","ctest",["--test-dir","build","--output-on-failure"],"Requiere CMake/CTest y una compilación local previamente configurada en build.")
    if (root/"composer.json").exists():
        command("composer-test","Composer Test","composer",["run-script","test"],"Requiere que el proyecto declare y tenga instalado su script test.")
    if (root/"Cargo.toml").exists():
        command("cargo-test","Cargo Test","cargo",["test","--offline"],"Ejecuta pruebas Rust con dependencias locales.")
    return items

def catalog(project, custom):
    result = [task("builtin-"+kind,name,kind,desc,selected=True) for kind,name,desc in STATIC]
    if project["base_url"]:
        result.extend([
            task("builtin-http","Disponibilidad de la aplicación","http","Comprueba el estado HTTP esperado (200).",{"path":"/","expected":200},True,"Servicios HTTP"),
            task("builtin-latency","Tiempo de respuesta","latency","Tres peticiones GET secuenciales, umbral de 1500 ms.",{"path":"/","threshold_ms":1500,"samples":3},False,"Servicios HTTP"),
            task("builtin-headers","Cabeceras HTTP","headers","Verifica dos cabeceras recomendadas; configure las requeridas en un caso personalizado.",{"path":"/","headers":["X-Content-Type-Options","Content-Security-Policy"]},False,"Servicios HTTP"),
        ])
    result.extend(suggestions(project["root"]))
    result.extend(task(item["id"],item["name"],item["kind"],"Automatización personalizada",item["config"],False,"Personalizadas",item["kind"]=="command") for item in custom)
    return result

def availability():
    names = ["node","npm","pnpm","yarn","python","dotnet","java","mvn","gradle","go","cargo","cmake","k6","cypress","lighthouse","newman","ctest","composer"]
    return [{"name":n,"available":bool(shutil.which(n))} for n in names]
