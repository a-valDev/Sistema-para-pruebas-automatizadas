"""Loopback-only API; the frontend and API share one local origin."""
from contextlib import asynccontextmanager
from pathlib import Path
import json
import re
import shutil
from threading import Lock
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from starlette.concurrency import run_in_threadpool

from . import catalog, checks, config, projects, reports, runner, storage

@asynccontextmanager
async def lifespan(app):
    config.start_session()
    storage.initialize()
    runner.start()
    try:
        yield
    finally:
        runner.stop()
        storage.close()
        config.close_session()

app=FastAPI(title="QA Workbench", version="1.0.0",docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
MUTATION=Lock()
LOCAL_HOSTS={"localhost","127.0.0.1","[::1]","::1"}

@app.middleware("http")
async def local_guard(request:Request,call_next):
    host=request.headers.get("host","")
    try: hostname=urlsplit("http://"+host).hostname
    except ValueError: hostname=None
    if hostname not in LOCAL_HOSTS:
        return JSONResponse({"detail":"Solo se permiten conexiones locales."},status_code=403)
    if request.client and request.client.host not in {"127.0.0.1","::1"}:
        return JSONResponse({"detail":"Acceso remoto deshabilitado."},status_code=403)
    origin=request.headers.get("origin")
    if origin and origin != "http://"+host:
        return JSONResponse({"detail":"Origen no autorizado."},status_code=403)
    if request.method not in {"GET","HEAD","OPTIONS"}:
        if request.headers.get("x-qa-client")!="workspace":
            return JSONResponse({"detail":"Solicitud local no autorizada."},status_code=403)
        length=request.headers.get("content-length")
        cap=config.MAX_UPLOAD+5*1024*1024 if request.url.path.startswith("/api/projects/import") else 1024*1024
        try: n=int(length if length is not None else ("0" if request.method=="DELETE" else "-1"))
        except ValueError: n=-1
        if n<0 or n>cap or request.headers.get("transfer-encoding"):
            return JSONResponse({"detail":"Tamaño de solicitud inválido o demasiado grande."},status_code=413)
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Cross-Origin-Resource-Policy"]="same-origin"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response

@app.exception_handler(RequestValidationError)
async def validation_error(request,exc):
    return JSONResponse({"detail":[{"loc":list(item["loc"]),"msg":item["msg"]} for item in exc.errors()]},status_code=422)

@app.exception_handler(projects.ImportProblem)
async def import_error(request,exc):
    return JSONResponse({"detail":str(exc)},status_code=400)

class StrictModel(BaseModel):
    model_config=ConfigDict(extra="forbid")

class LocalProject(StrictModel):
    path:str=Field(min_length=1,max_length=1000)
    name:str=Field(default="",max_length=120)

class ProjectSettings(StrictModel):
    name:str=Field(min_length=1,max_length=120)
    base_url:str=Field(default="",max_length=800)

class Automation(StrictModel):
    name:str=Field(min_length=1,max_length=120)
    kind:Literal["http","json_api","headers","latency","command"]
    path:str=Field(default="/",max_length=500)
    expected:int=Field(default=200,ge=100,le=599)
    keys:list[str]=Field(default_factory=list,max_length=20)
    headers:list[str]=Field(default_factory=list,max_length=20)
    threshold_ms:int=Field(default=1500,ge=50,le=60000)
    samples:int=Field(default=3,ge=1,le=10)
    executable:str=Field(default="",max_length=120)
    args:list[str]=Field(default_factory=list,max_length=30)
    cwd:str=Field(default=".",max_length=250)
    timeout:int=Field(default=180,ge=1,le=600)

class RunRequest(StrictModel):
    project_id:str=Field(min_length=1,max_length=50)
    task_ids:list[str]=Field(min_length=1,max_length=40)
    allow_commands:bool=False
    allow_http:bool=False
    retain_output:bool=False

def require_project(pid):
    p=storage.project(pid)
    if not p: raise HTTPException(404,"Proyecto no encontrado.")
    return p

def require_run(rid):
    r=storage.run(rid)
    if not r: raise HTTPException(404,"Ejecución no encontrada.")
    return r

def automation_config(payload,project):
    if payload.kind=="command":
        if not re.fullmatch(r"(?:node_modules/\.bin/)?[A-Za-z0-9_.-]+",payload.executable):
            raise HTTPException(400,"Indique un ejecutable en PATH o node_modules/.bin/herramienta; no un comando de shell.")
        if any(not a or len(a)>300 or "\x00" in a or "\n" in a or "\r" in a for a in payload.args):
            raise HTTPException(400,"Argumentos vacíos, demasiado largos o inválidos.")
        if any(re.search(r"(?i)(password|secret|token|api[-_]?key|authorization|cookie|credential|bearer|https?://[^/@\s]+:[^/@\s]+@)",a) for a in payload.args):
            raise HTTPException(400,"No se admiten argumentos que parezcan credenciales.")
        root=Path(project["root"]).resolve()
        cwd=Path(payload.cwd)
        if cwd.is_absolute() or not (root/cwd).resolve().is_relative_to(root):
            raise HTTPException(400,"El directorio debe pertenecer al proyecto.")
        return {"executable":payload.executable,"args":payload.args,"cwd":payload.cwd,"timeout":payload.timeout}
    try: checks.target_url("http://127.0.0.1",payload.path)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    if payload.kind=="json_api":
        if not payload.keys or any(not re.fullmatch(r"[\w.-]{1,120}",key) for key in payload.keys):
            raise HTTPException(400,"Indique una o más propiedades JSON válidas, separadas por puntos.")
    if payload.kind=="headers":
        if not payload.headers or any(not re.fullmatch(r"[A-Za-z0-9-]{1,100}",key) for key in payload.headers):
            raise HTTPException(400,"Indique cabeceras HTTP válidas.")
    return {k:getattr(payload,k) for k in ("path","expected","keys","headers","threshold_ms","samples")}

@app.get("/api/session")
def session():
    return {"storage":"memory","telemetry":False,"max_zip_mb":150,"max_extract_mb":350,"max_scan":config.MAX_SCAN,"tools":catalog.availability()}

@app.get("/api/projects")
def list_projects():
    return storage.projects()

@app.post("/api/projects/local",status_code=201)
def add_local(p:LocalProject):
    with MUTATION:
        return projects.local_project(p.path,p.name)

@app.post("/api/projects/demo",status_code=201)
def add_demo():
    with MUTATION:
        return projects.demo()

async def close_uploads(files):
    for file in files: await file.close()

@app.post("/api/projects/import-zip",status_code=201)
async def upload_zip(file:UploadFile=File(...),name:str=Form(default="")):
    if not file.filename or not file.filename.lower().endswith(".zip"):
        await file.close()
        raise HTTPException(400,"Seleccione un archivo ZIP.")
    pid=storage.uid()
    import_root=config.PROJECTS / pid
    zip_tmp=config.DATA / (pid+".zip")
    import_root.mkdir()
    try:
        with zip_tmp.open("xb") as out:
            length=0
            while chunk:=await file.read(1024*1024):
                length+=len(chunk)
                if length>config.MAX_UPLOAD: raise projects.ImportProblem("El ZIP supera 150 MB.")
                out.write(chunk)
        await run_in_threadpool(projects.extract_zip,zip_tmp,import_root)
        return projects.register(name[:120] or Path(file.filename).stem,"zip",projects.unwrap(import_root),pid)
    except BaseException:
        shutil.rmtree(import_root,ignore_errors=True)
        raise
    finally:
        zip_tmp.unlink(missing_ok=True)
        await file.close()

@app.post("/api/projects/import-folder",status_code=201)
async def upload_folder(files:list[UploadFile]=File(...),name:str=Form(default="")):
    pid=storage.uid()
    dest=config.PROJECTS/pid
    dest.mkdir()
    seen=set()
    length=0
    try:
        if len(files)>config.MAX_FILES: raise projects.ImportProblem("Demasiados archivos.")
        for file in files:
            parts=projects.safe_parts(file.filename or "")
            if projects.ignored(parts): continue
            key="/".join(parts).casefold()
            if key in seen: raise projects.ImportProblem("Nombre de archivo duplicado.")
            seen.add(key)
            remaining=min(config.MAX_FILE,config.MAX_EXTRACT-length)
            if remaining<0: raise projects.ImportProblem("Tamaño máximo de importación excedido.")
            length+=await run_in_threadpool(projects.copy_limited,file.file,dest.joinpath(*parts),remaining)
        if not seen: raise projects.ImportProblem("No se encontraron archivos importables.")
        root=projects.unwrap(dest)
        return projects.register(name[:120] or root.name,"folder",root,pid)
    except (OSError,projects.ImportProblem) as exc:
        shutil.rmtree(dest,ignore_errors=True)
        raise projects.ImportProblem(str(exc) if isinstance(exc,projects.ImportProblem) else "No se pudo copiar la carpeta.") from exc
    except BaseException:
        shutil.rmtree(dest,ignore_errors=True); raise
    finally: await close_uploads(files)

@app.get("/api/projects/{pid}")
def get_project(pid:str):
    return require_project(pid)

@app.patch("/api/projects/{pid}")
def update_project(pid:str,settings:ProjectSettings):
    require_project(pid)
    try: base=checks.validate_base(settings.base_url)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    if not settings.name.strip(): raise HTTPException(400,"Nombre requerido.")
    storage.write("UPDATE projects SET name=?,base_url=? WHERE id=?",(settings.name.strip(),base,pid))
    return require_project(pid)

@app.get("/api/projects/{pid}/catalog")
def get_catalog(pid:str):
    return catalog.catalog(require_project(pid),storage.automations(pid))

@app.post("/api/projects/{pid}/automations",status_code=201)
def create_automation(pid:str,payload:Automation):
    p=require_project(pid)
    cfg=automation_config(payload,p)
    if not payload.name.strip(): raise HTTPException(400,"Nombre requerido.")
    aid=storage.uid()
    storage.write("INSERT INTO automations(id,project_id,name,kind,config,created_at) VALUES(?,?,?,?,?,?)",
                  (aid,pid,payload.name.strip(),payload.kind,storage.encode(cfg),storage.now()))
    return {"id":aid}

@app.put("/api/projects/{pid}/automations/{aid}")
def edit_automation(pid:str,aid:str,payload:Automation):
    p=require_project(pid)
    if not storage.one("SELECT id FROM automations WHERE id=? AND project_id=?",(aid,pid)):
        raise HTTPException(404,"Automatización no encontrada.")
    if not payload.name.strip(): raise HTTPException(400,"Nombre requerido.")
    cfg=automation_config(payload,p)
    storage.write("UPDATE automations SET name=?,kind=?,config=? WHERE id=? AND project_id=?",(payload.name.strip(),payload.kind,storage.encode(cfg),aid,pid))
    return {"id":aid}

@app.delete("/api/projects/{pid}/automations/{aid}",status_code=204)
def delete_automation(pid:str,aid:str):
    require_project(pid)
    storage.write("DELETE FROM automations WHERE id=? AND project_id=?",(aid,pid))
    return Response(status_code=204)

@app.get("/api/runs")
def list_runs():
    return storage.runs()

@app.get("/api/runs/{rid}")
def get_run(rid:str):
    run=require_run(rid)
    # Command arguments are not exposed with results; task snapshots live in memory only.
    run.pop("plan",None)
    return run

@app.post("/api/runs",status_code=201)
def create_run(payload:RunRequest):
    with MUTATION:
        p=require_project(payload.project_id)
        available={t["id"]:t for t in catalog.catalog(p,storage.automations(p["id"]))}
        if any(tid not in available for tid in payload.task_ids): raise HTTPException(400,"Una prueba no existe en el catálogo.")
        selected=[available[tid] for tid in dict.fromkeys(payload.task_ids)]
        if any(t["requires_trust"] for t in selected) and not payload.allow_commands:
            raise HTTPException(400,"Confirme explícitamente que confía en el código del proyecto antes de ejecutar comandos.")
        if any(t["kind"] in {"http","json_api","headers","latency"} for t in selected):
            if not payload.allow_http: raise HTTPException(400,"Autorice explícitamente las solicitudes HTTP al destino configurado.")
            if not p["base_url"]: raise HTTPException(400,"Configure una URL base antes de ejecutar pruebas HTTP.")
        if len(runner.ACTIVE)>=10: raise HTTPException(409,"Límite de diez ejecuciones activas o pendientes.")
        return {"id":runner.submit(p,selected,payload.retain_output)}

@app.post("/api/runs/{rid}/cancel")
def cancel(rid:str):
    require_run(rid)
    if not runner.cancel_run(rid): raise HTTPException(409,"La ejecución ya finalizó.")
    return {"cancel_requested":True}

@app.get("/api/runs/{rid}/report.pdf")
def report(rid:str):
    run=require_run(rid)
    if run["state"] in {"queued","running"}: raise HTTPException(409,"Espere a que termine la ejecución.")
    return Response(reports.pdf(run),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="qa-{rid[:12]}.pdf"'})

@app.get("/api/runs/{rid}/report.json")
def report_json(rid:str):
    run=require_run(rid)
    if run["state"] in {"queued","running"}: raise HTTPException(409,"Espere a que termine la ejecución.")
    run.pop("plan",None)
    return Response(json.dumps(run,ensure_ascii=False,indent=2),media_type="application/json",headers={"Content-Disposition":f'attachment; filename="qa-{rid[:12]}.json"'})

@app.delete("/api/projects/{pid}",status_code=204)
def delete_project(pid:str):
    with MUTATION:
        p=require_project(pid)
        if storage.one("SELECT id FROM runs WHERE project_id=? AND state IN ('queued','running')",(pid,)):
            raise HTTPException(409,"Cancele o espere las ejecuciones activas.")
        with storage.connection() as conn:
            conn.execute("DELETE FROM runs WHERE project_id=?",(pid,))
            conn.execute("DELETE FROM projects WHERE id=?",(pid,))
        if p["source"]!="local": shutil.rmtree(config.PROJECTS/pid,ignore_errors=True)
    return Response(status_code=204)

@app.delete("/api/session",status_code=204)
def clear_session():
    with MUTATION:
        if runner.ACTIVE: raise HTTPException(409,"Cancele o espere las ejecuciones activas antes de limpiar.")
        with storage.connection() as conn:
            conn.execute("DELETE FROM runs")
            conn.execute("DELETE FROM projects")
        for path in config.PROJECTS.iterdir():
            if path.is_dir(): shutil.rmtree(path,ignore_errors=True)
    return Response(status_code=204)

app.mount("/assets",StaticFiles(directory=config.FRONTEND/"assets"),name="assets")

@app.get("/",include_in_schema=False)
def home():
    return FileResponse(config.FRONTEND/"index.html")
