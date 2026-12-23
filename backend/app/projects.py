"""Import projects without following links, executing code or restoring secret files."""
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from . import config, storage

class ImportProblem(ValueError):
    pass

def ignored(parts):
    for part in parts:
        name = part.casefold()
        if name in config.IGNORE_DIRS or name.startswith(".env") or name in {".npmrc", ".pypirc", ".netrc", ".ds_store", "thumbs.db"}:
            return True
        if name.endswith((".pem", ".key", ".pfx", ".p12", ".jks", ".pyc")) or name in {"id_rsa", "id_ed25519"}:
            return True
    return False

def safe_parts(name):
    name = name.replace("\\", "/")
    if not name or name.startswith("/") or "\x00" in name or ":" in name:
        raise ImportProblem("El archivo contiene una ruta absoluta o inválida.")
    parts = PurePosixPath(name).parts
    if not parts or any(p in {"..", "."} or p.endswith((".", " ")) or re.search(r'[<>:"|?*\x00-\x1f]', p) for p in parts):
        raise ImportProblem("El archivo contiene una ruta insegura.")
    for part in parts:
        if re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", part):
            raise ImportProblem("El archivo contiene un nombre reservado por Windows.")
    return parts

def copy_limited(src, dst, cap):
    size = 0
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("xb") as output:
        while chunk := src.read(1024 * 1024):
            size += len(chunk)
            if size > cap:
                raise ImportProblem("Se superó el límite de tamaño de importación.")
            output.write(chunk)
    return size

def extract_zip(zip_path, dest):
    try:
        with zipfile.ZipFile(zip_path) as archive:
            total, count = 0, 0
            seen = set()
            entries = archive.infolist()
            if len(entries) > config.MAX_FILES:
                raise ImportProblem("Demasiados elementos en el ZIP.")
            for info in entries:
                parts = safe_parts(info.filename)
                mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(mode) or (stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)):
                    raise ImportProblem("No se permiten enlaces simbólicos ni dispositivos en un ZIP.")
                if info.flag_bits & 1:
                    raise ImportProblem("Los ZIP cifrados no están admitidos.")
                if info.is_dir() or ignored(parts):
                    continue
                if info.file_size > config.MAX_FILE:
                    raise ImportProblem("Un archivo individual supera 20 MB.")
                if total + info.file_size > config.MAX_EXTRACT:
                    raise ImportProblem("El ZIP supera 350 MB de contenido extraído.")
                key = "/".join(parts).casefold()
                if key in seen:
                    raise ImportProblem("El ZIP contiene archivos duplicados.")
                seen.add(key)
                with archive.open(info) as src:
                    total += copy_limited(src, dest.joinpath(*parts), min(config.MAX_FILE, config.MAX_EXTRACT - total))
                count += 1
            if not count:
                raise ImportProblem("El ZIP no contiene archivos importables.")
            return count
    except (zipfile.BadZipFile, RuntimeError, OSError, NotImplementedError) as exc:
        raise ImportProblem("No se pudo extraer el ZIP: archivo corrupto, inválido o no compatible.") from exc

def walk_files(root, limit=config.MAX_SCAN):
    count = 0
    def on_error(_):
        raise ImportProblem("Una carpeta no es accesible.")
    for current, dirs, files in os.walk(root, followlinks=False, onerror=on_error):
        base = Path(current)
        dirs[:] = sorted(d for d in dirs if not ignored([d]) and not (base / d).is_symlink() and not junction(base / d))
        for name in sorted(files):
            path = base / name
            if ignored([name]) or path.is_symlink() or junction(path):
                continue
            try:
                if not path.is_file():
                    continue
            except OSError:
                continue
            count += 1
            if count > limit:
                raise ImportProblem(f"Se superó el límite de {limit:,} archivos inspeccionables.")
            yield path

def junction(path):
    return getattr(path, "is_junction", lambda: False)()

def unwrap(root):
    entries = [p for p in root.iterdir() if not ignored([p.name])]
    while len(entries) == 1 and entries[0].is_dir():
        root = entries[0]
        entries = [p for p in root.iterdir() if not ignored([p.name])]
    return root

def safe_regular(path,root):
    try:
        return path.is_file() and not path.is_symlink() and not junction(path) and path.resolve().is_relative_to(root.resolve())
    except OSError:
        return False

def detect(root):
    signals = []
    def add(label):
        if label not in signals:
            signals.append(label)
    root = Path(root)
    package = root / "package.json"
    if safe_regular(package,root) and package.stat().st_size <= config.MAX_TEXT:
        add("JavaScript / Node.js")
        try:
            data = json.loads(package.read_text(encoding="utf-8-sig"))
            deps = set(data.get("dependencies", {})) | set(data.get("devDependencies", {}))
            for key, label in [("typescript", "TypeScript"), ("react","React"), ("next","Next.js"), ("astro","Astro"),
                               ("vue","Vue"), ("@angular/core","Angular"), ("cypress","Cypress"), ("vitest","Vitest"),
                               ("@playwright/test","Playwright"), ("jest","Jest"), ("express","Express")]:
                if key in deps:
                    add(label)
        except (ValueError, OSError, TypeError):
            pass
    if any((root / file).exists() for file in ["pyproject.toml","requirements.txt","setup.py","Pipfile"]):
        add("Python")
    if list(root.glob("*.sln")) or list(root.glob("*.csproj")) or list(root.glob("*/*.csproj")):
        add(".NET / C#")
    if (root / "pom.xml").exists(): add("Java / Maven")
    if (root / "build.gradle").exists() or (root / "build.gradle.kts").exists(): add("Java / Gradle")
    if (root / "go.mod").exists(): add("Go")
    if (root / "Cargo.toml").exists(): add("Rust")
    if (root / "CMakeLists.txt").exists(): add("C / C++")
    if (root / "composer.json").exists(): add("PHP")
    if (root / "index.html").exists(): add("HTML / Web")
    if not signals:
        try:
            for path in walk_files(root, limit=1000):
                ext = path.suffix.lower()
                for suffixes, label in [({".py"},"Python"),({".js",".ts",".tsx",".jsx"},"JavaScript / TypeScript"),({".html",".css"},"HTML / Web"),({".cs"},"C#"),({".cpp",".c",".h"},"C / C++"),({".java"},"Java")]:
                    if ext in suffixes: add(label)
        except ImportProblem:
            pass
    return signals or ["Proyecto general"]

def register(name, source, root, pid=None):
    pid = pid or storage.uid()
    stack = detect(root)
    storage.write("INSERT INTO projects(id,name,source,root,stack,created_at) VALUES(?,?,?,?,?,?)",
                  (pid, name.strip()[:120] or root.name, source, str(root), storage.encode(stack), storage.now()))
    return storage.project(pid)

def local_project(path, name):
    path = Path(path).expanduser()
    if not path.is_absolute():
        raise ImportProblem("Introduzca una ruta absoluta a una carpeta del equipo.")
    if path.is_symlink() or junction(path):
        raise ImportProblem("Seleccione la carpeta real, no un acceso enlazado.")
    path = path.resolve()
    if not path.is_dir():
        raise ImportProblem("La carpeta no existe o no es accesible.")
    if path == Path(path.anchor) or path == Path.home().resolve() or path == config.ROOT or path == config.DATA or path.is_relative_to(config.DATA):
        raise ImportProblem("Seleccione una carpeta de proyecto específica, no la raíz del sistema ni del espacio de trabajo.")
    return register(name or path.name, "local", path)

def demo():
    pid = storage.uid()
    root = config.PROJECTS / pid
    root.mkdir(parents=True)
    (root / "README.md").write_text("# Inventario de ejemplo\nProyecto ficticio para probar el motor QA.\n", encoding="utf-8")
    (root / "index.html").write_text('<!doctype html><html lang="es"><head><title>Inventario</title><meta name="viewport" content="width=device-width"></head><body><h1>Inventario</h1><img src="example.png"></body></html>', encoding="utf-8")
    (root / "settings.json").write_text('{"name":"demo","items": [1, 2,]}', encoding="utf-8")
    (root / "model.py").write_text("def total(items):\n    return sum(items)\n", encoding="utf-8")
    return register("Inventario · demo QA", "demo", root, pid)
