"""Read-only inspections and bounded HTTP tests; no source code is imported."""
import ast
import json
import re
import time
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx

from . import config
from .projects import walk_files, ImportProblem

SECRET_PATTERNS = [
    ("Clave privada", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("Token GitHub", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,})\b")),
    ("Clave de acceso AWS", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("Posible clave de API", re.compile(r"(?i)\b(?:api[_-]?key|client[_-]?secret|access[_-]?token|password)\s*[:=]\s*['\"][^'\"]{12,}['\"]")),
]
PATTERN_DENY = re.compile(r"(?i)(password|secret|token|api[_-]?key|authorization|cookie|credential|private[_-]?key)\s*[:=]", re.I)
TEXT_SUFFIX = {".py",".js",".mjs",".cjs",".ts",".tsx",".jsx",".json",".yaml",".yml",".toml",".ini",".cfg",".conf",".env",".txt",".md",".html",".xml",".properties",".cs",".java",".go",".rs",".cpp",".c",".h",".php",".sh",".ps1",".sql"}

def detail(message, *, file="", line=None, expected="", actual="", severity="info"):
    d = {"message":str(message)[:600], "severity":severity}
    if file: d["file"] = str(file)[:300]
    if line is not None: d["line"] = line
    if expected: d["expected"] = str(expected)[:400]
    if actual: d["actual"] = str(actual)[:400]
    return d

def outcome(state, summary, details=None, log=""):
    return {"state":state,"summary":summary,"details":(details or [])[:100],"log":log}

def sanitize_log(value):
    # Opt-in command output can contain secrets; redact common patterns and
    # suppress entire lines that look like credential assignments.
    out = []
    for line in str(value).splitlines():
        if PATTERN_DENY.search(line):
            out.append("[línea omitida: posible dato sensible]")
            continue
        for _, pattern in SECRET_PATTERNS:
            line = pattern.sub("[REDACTADO]", line)
        line = re.sub(r"(?i)Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTADO]", line)
        line = re.sub(r"(?i)(https?://)[^/@\s]+:[^/@\s]+@", r"\1[REDACTADO]@", line)
        out.append(line[:1200])
    return "\n".join(out)[:32000]

def read_text(path):
    try:
        if path.stat().st_size > config.MAX_TEXT: return None
        return path.read_text(encoding="utf-8-sig")
    except (UnicodeError, OSError):
        return None

class HtmlAudit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.issues = []
        self.title = False
        self.lang = False
        self.html = False
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html":
            self.html = True
            self.lang = bool(attrs.get("lang"))
        if tag == "title": self.title = True
        if tag == "img" and "alt" not in attrs:
            self.issues.append((self.getpos()[0], "Imagen sin atributo alt."))
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

def inspect(kind, project, cancel):
    root = Path(project["root"])
    if not root.is_dir():
        return outcome("error","La carpeta del proyecto ya no está disponible.")
    if kind == "documentation":
        exists = any(x.is_file() for x in root.iterdir() if x.name.casefold().startswith("readme"))
        return outcome("passed" if exists else "failed","README encontrado." if exists else "No se encontró un README en la raíz.",
                       [] if exists else [detail("Añada instrucciones de instalación, ejecución y pruebas.",severity="low",expected="README en la raíz")])
    if kind == "lockfile":
        if not (root / "package.json").is_file(): return outcome("skipped","No aplica: proyecto sin package.json.")
        locks = [x for x in ["package-lock.json","pnpm-lock.yaml","yarn.lock","bun.lock","bun.lockb"] if (root/x).is_file()]
        return outcome("passed" if len(locks)==1 else "failed","Lockfile: "+locks[0] if len(locks)==1 else "No hay exactamente un lockfile reconocido.",
                       [] if len(locks)==1 else [detail("Conserve el lockfile del gestor utilizado.",actual=", ".join(locks) or "Ninguno",severity="medium")])
    count, checked, unreadable, findings, total_findings = 0,0,0,[],0
    ext_counts=Counter()
    try:
        for path in walk_files(root):
            if cancel.is_set(): return outcome("cancelled","Inspección cancelada.")
            count += 1
            ext = path.suffix.casefold()
            ext_counts[ext or "(sin extensión)"] += 1
            if kind == "inventory": continue
            targets = {"json":{".json"},"python":{".py"},"html":{".html",".htm"},"secrets":TEXT_SUFFIX}[kind]
            if ext not in targets: continue
            content=read_text(path)
            if content is None:
                unreadable += 1
                continue
            checked += 1
            relative=path.relative_to(root).as_posix()
            current=[]
            if kind == "json":
                try: json.loads(content)
                except json.JSONDecodeError as exc: current.append(detail("JSON inválido: "+exc.msg,file=relative,line=exc.lineno,severity="medium",expected="Sintaxis JSON válida"))
                except (ValueError,RecursionError): current.append(detail("JSON no procesable",file=relative,severity="medium"))
            elif kind == "python":
                try: ast.parse(content, filename=relative)
                except (SyntaxError,ValueError) as exc: current.append(detail("Error de sintaxis Python",file=relative,line=getattr(exc,"lineno",None),severity="medium",expected="Código Python sintácticamente válido"))
            elif kind == "html":
                parser=HtmlAudit()
                try:
                    parser.feed(content)
                    parser.close()
                    for line,message in parser.issues: current.append(detail(message,file=relative,line=line,severity="medium"))
                    if parser.html:
                        if not parser.lang: current.append(detail("El documento no declara lang.",file=relative,severity="low"))
                        if not parser.title: current.append(detail("El documento no declara title.",file=relative,severity="low"))
                except (ValueError,AssertionError): current.append(detail("El HTML no pudo analizarse.",file=relative,severity="medium"))
            elif kind == "secrets":
                for label, pattern in SECRET_PATTERNS:
                    for match in pattern.finditer(content):
                        current.append(detail(label+"; revise si es un secreto real. Valor omitido.",file=relative,line=content.count("\n",0,match.start())+1,severity="high"))
                        if len(current)>=100: break
            total_findings += len(current)
            if len(findings)<100: findings.extend(current[:100-len(findings)])
    except (ImportProblem,OSError):
        return outcome("error","No se completó la inspección por permisos o límite de archivos.",findings)
    if kind=="inventory":
        return outcome("passed" if count else "failed",f"{count} archivos inspeccionables.",[detail(f"{ext}: {n} archivos") for ext,n in ext_counts.most_common(20)])
    if checked==0:
        return outcome("skipped" if not unreadable else "error","No se encontraron archivos analizables." if not unreadable else "Ningún archivo pudo leerse dentro del límite.")
    if total_findings:
        return outcome("failed",f"Hallazgos: {total_findings}. Archivos analizados: {checked}. Omitidos: {unreadable}. Máximo 100 evidencias.",findings)
    if unreadable:
        return outcome("error",f"Sin hallazgos en {checked} archivos, pero {unreadable} quedaron sin analizar.")
    return outcome("passed",f"Archivos analizados: {checked}. Sin hallazgos dentro del alcance de esta comprobación.")

def validate_base(base):
    if not base: return ""
    parsed=urlsplit(base.strip())
    if parsed.scheme not in ("http","https") or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("URL HTTP/HTTPS válida, sin usuario, contraseña, consulta ni fragmento.")
    try: parsed.port
    except ValueError as exc: raise ValueError("Puerto inválido.") from exc
    return urlunsplit((parsed.scheme,parsed.netloc,parsed.path.rstrip("/"),"",""))

def target_url(base,path):
    base=validate_base(base)
    if not base: raise ValueError("Configure la URL del proyecto.")
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        raise ValueError("La ruta debe empezar por / y pertenecer al mismo servidor.")
    parsed=urlsplit(path)
    if parsed.netloc or parsed.scheme or parsed.fragment: raise ValueError("Ruta relativa inválida.")
    # Query credentials are intentionally unsupported.
    if parsed.query: raise ValueError("No se aceptan parámetros de consulta para evitar exponer credenciales.")
    return base + path

def http_check(kind, cfg, project, cancel):
    try: url=target_url(project["base_url"],cfg.get("path","/"))
    except ValueError as exc: return outcome("skipped",str(exc))
    samples=cfg.get("samples",3) if kind=="latency" else 1
    times=[]
    try:
        # No proxy, redirects, cookies from browser, authentication, or response body logging.
        with httpx.Client(timeout=httpx.Timeout(10,connect=5), follow_redirects=False,trust_env=False,
                          headers={"User-Agent":"QA-Workbench/1.0","Accept":"application/json, text/html, */*"}) as client:
            for _ in range(samples):
                if cancel.is_set(): return outcome("cancelled","Solicitud cancelada.")
                client.cookies.clear()
                start=time.perf_counter()
                with client.stream("GET",url) as response:
                    elapsed=round((time.perf_counter()-start)*1000,1)
                    times.append(elapsed)
                    status=response.status_code
                    expected=cfg.get("expected",200)
                    if status!=expected:
                        return outcome("failed",f"HTTP {status}; se esperaba HTTP {expected}.",[detail("Código de estado distinto al esperado.",expected=str(expected),actual=str(status),severity="medium")])
                    if kind=="headers":
                        missing=[x for x in cfg.get("headers",[]) if not response.headers.get(x)]
                        return outcome("failed" if missing else "passed","Cabeceras ausentes: "+", ".join(missing) if missing else "Cabeceras configuradas presentes.",
                            [detail("Cabecera ausente.",expected=x,severity="medium") for x in missing])
                    if kind=="json_api":
                        raw=bytearray()
                        for chunk in response.iter_bytes(65536):
                            raw.extend(chunk)
                            if len(raw)>config.MAX_TEXT: return outcome("error","Respuesta JSON supera el límite de 1 MB; no se almacenó.")
                        try: value=json.loads(raw)
                        except (ValueError,UnicodeError,RecursionError): return outcome("failed","La respuesta no es JSON válido.")
                        missing=[]
                        for key in cfg.get("keys",[]):
                            current=value
                            for part in key.split("."):
                                if not isinstance(current,dict) or part not in current: missing.append(key); break
                                current=current[part]
                        return outcome("failed" if missing else "passed","Propiedades ausentes: "+", ".join(missing) if missing else "Contrato JSON válido.",
                            [detail("Propiedad requerida ausente.",expected=x,severity="medium") for x in missing])
        if kind=="latency":
            threshold=cfg.get("threshold_ms",1500)
            peak=max(times)
            return outcome("passed" if peak<=threshold else "failed",f"Máximo {peak:.1f} ms para {samples} solicitudes (límite {threshold} ms).",
                            [detail(f"Solicitud {i+1}",actual=f"{t:.1f} ms",expected=f"≤ {threshold} ms",severity="medium" if t>threshold else "info") for i,t in enumerate(times)])
        return outcome("passed",f"HTTP {status}; cabeceras recibidas en {times[0]:.1f} ms.")
    except (httpx.HTTPError,OSError):
        return outcome("error","No se pudo conectar al objetivo HTTP dentro del plazo; revise URL, certificado TLS y disponibilidad.")
