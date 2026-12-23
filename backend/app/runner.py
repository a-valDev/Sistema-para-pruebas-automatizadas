"""Single local worker; explicit consent for executing any project code."""
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import checks, storage
from .catalog import STATIC

ACTIVE = {}
LOCK = threading.Lock()
POOL = None
STATIC_KINDS = {kind for kind, _, _ in STATIC}

def start():
    global POOL
    POOL = ThreadPoolExecutor(max_workers=1,thread_name_prefix="qa-run")

def stop():
    global POOL
    with LOCK:
        for event in ACTIVE.values(): event.set()
    if POOL:
        POOL.shutdown(wait=True,cancel_futures=False)
        POOL=None

def cancel_run(rid):
    with LOCK:
        event=ACTIVE.get(rid)
        if event: event.set()
        return event is not None

def resolve_command(root,cfg):
    cwd=(root / cfg.get("cwd",".")).resolve()
    if not cwd.is_relative_to(root.resolve()) or not cwd.is_dir():
        raise ValueError("La carpeta de ejecución debe existir dentro del proyecto.")
    exe=cfg["executable"]
    if exe.startswith("node_modules/.bin/"):
        name=exe.removeprefix("node_modules/.bin/")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",name): raise ValueError("Nombre de herramienta inválido.")
        path=cwd / "node_modules" / ".bin" / (name + (".cmd" if os.name=="nt" else ""))
        if not path.is_file(): return None,cwd
        if not path.resolve().is_relative_to(root.resolve()): raise ValueError("El ejecutable local apunta fuera del proyecto.")
        command=str(path)
    else:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",exe): raise ValueError("Use un ejecutable instalado en PATH, sin rutas ni shell.")
        # No shell command strings; intentional trust is still required.
        command=shutil.which(exe)
        if not command: return None,cwd
        command=str(Path(command).resolve())
    args=cfg.get("args",[])
    if os.name=="nt" and command.lower().endswith((".cmd",".bat")):
        # Windows batch files use cmd internally. Disallow shell expansion characters.
        if any(not re.fullmatch(r"[A-Za-z0-9_./:@=,+\- ]{1,300}",arg) for arg in args) or any(c in command for c in "&|<>^%!"):
            raise ValueError("Argumento no seguro para una herramienta .cmd/.bat de Windows.")
    return [command,*args],cwd

def terminate(proc):
    try:
        if os.name=="nt":
            subprocess.run(["taskkill","/PID",str(proc.pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,check=False)
        else:
            os.killpg(proc.pid,signal.SIGKILL)
    except (OSError,subprocess.SubprocessError):
        try: proc.kill()
        except OSError: pass

def run_command(cfg,project,cancel,retain_output):
    root=Path(project["root"])
    try: argv,cwd=resolve_command(root,cfg)
    except (ValueError,OSError) as exc: return checks.outcome("error",str(exc))
    if argv is None:
        return checks.outcome("skipped","Herramienta no instalada o no disponible en PATH. Instálela de forma manual en un proyecto de confianza.")
    if cancel.is_set(): return checks.outcome("cancelled","Comando cancelado antes de iniciar.")
    env={k:v for k,v in os.environ.items() if k.upper() in {"PATH","PATHEXT","SYSTEMROOT","WINDIR","COMSPEC","TEMP","TMP","TMPDIR","HOME","USERPROFILE","APPDATA","LOCALAPPDATA","LANG","LC_ALL","JAVA_HOME","DOTNET_ROOT","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMDATA"}}
    env.update({"CI":"true","NO_COLOR":"1","GIT_TERMINAL_PROMPT":"0","PIP_DISABLE_PIP_VERSION_CHECK":"1","npm_config_audit":"false","npm_config_fund":"false","npm_config_update_notifier":"false","npm_config_offline":"true","PYTHONUNBUFFERED":"1"})
    kwargs={"start_new_session":True} if os.name!="nt" else {"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP}
    try:
        proc=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE if retain_output else subprocess.DEVNULL,
                              stderr=subprocess.STDOUT if retain_output else subprocess.DEVNULL,shell=False,**kwargs)
    except (OSError,ValueError):
        return checks.outcome("error","No se pudo iniciar el ejecutable. Revise instalación y permisos.")
    captured=bytearray()
    def drain():
        if proc.stdout is None: return
        try:
            while chunk:=proc.stdout.read(8192):
                # Bound retained output to 48 KB, preserving the tail where assertions usually appear.
                captured.extend(chunk)
                if len(captured)>49152: del captured[:-49152]
        except (OSError,ValueError): pass
    reader=threading.Thread(target=drain,daemon=True)
    reader.start()
    deadline=time.monotonic()+cfg.get("timeout",180)
    state=None
    try:
        while proc.poll() is None:
            if cancel.wait(0.12):
                state="cancelled"; terminate(proc); break
            if time.monotonic()>=deadline:
                state="error"; terminate(proc); break
        try: code=proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            terminate(proc); code=None
    finally:
        # If subprocesses inherit stdout, bound the wait and clean the process group.
        reader.join(timeout=1)
        if reader.is_alive():
            terminate(proc)
            reader.join(timeout=1)
        if proc.stdout is not None and not reader.is_alive():
            proc.stdout.close()
    log=checks.sanitize_log(captured.decode("utf-8",errors="replace")) if retain_output else ""
    if state=="cancelled": return checks.outcome("cancelled","Comando cancelado.",log=log)
    if state=="error" or code is None: return checks.outcome("error","Se agotó el tiempo de ejecución.",log=log)
    if code==0: return checks.outcome("passed","Comando finalizado con código de salida 0.",log=log)
    return checks.outcome("failed",f"Comando finalizado con código de salida {code}.",
                          [checks.detail("El ejecutable notificó un fallo. Consulte su salida si habilitó la captura.",expected="Código 0",actual=str(code),severity="medium")],log=log)

def execute_task(task,project,cancel,retain_output):
    kind=task["kind"]
    if kind in STATIC_KINDS: return checks.inspect(kind,project,cancel)
    if kind=="command": return run_command(task["config"],project,cancel,retain_output)
    if kind in {"http","json_api","headers","latency"}: return checks.http_check(kind,task["config"],project,cancel)
    return checks.outcome("error","Tipo de prueba desconocido.")

def submit(project,tasks,retain_output=False):
    if POOL is None: raise RuntimeError("El motor no está disponible.")
    rid=storage.uid()
    event=threading.Event()
    with storage.connection() as conn:
        conn.execute("INSERT INTO runs(id,project_id,project_name,state,created_at,plan) VALUES(?,?,?,?,?,?)",
                     (rid,project["id"],project["name"],"queued",storage.now(),storage.encode(tasks)))
        for pos,t in enumerate(tasks):
            conn.execute("INSERT INTO results(id,run_id,task_id,name,kind,state,position) VALUES(?,?,?,?,?,?,?)",
                         (storage.uid(),rid,t["id"],t["name"],t["kind"],"queued",pos))
    with LOCK: ACTIVE[rid]=event
    POOL.submit(process,rid,project,tasks,event,retain_output)
    return rid

def process(rid,project,tasks,cancel,retain_output):
    final="completed"
    try:
        storage.write("UPDATE runs SET state='running',started_at=? WHERE id=?",(storage.now(),rid))
        for i,task in enumerate(tasks):
            if cancel.is_set(): final="cancelled"; break
            storage.write("UPDATE results SET state='running' WHERE run_id=? AND position=?",(rid,i))
            begin=time.monotonic()
            try:
                result=execute_task(task,project,cancel,retain_output)
            except Exception:
                # Avoid returning stack traces or sensitive filesystem contents to the UI.
                result=checks.outcome("error","Error interno de la prueba. Compruebe la configuración del proyecto.")
            storage.write("UPDATE results SET state=?,duration_ms=?,summary=?,details=?,log=? WHERE run_id=? AND position=?",
                (result["state"],round((time.monotonic()-begin)*1000),result["summary"],storage.encode(result["details"]),result["log"],rid,i))
            if cancel.is_set(): final="cancelled"; break
    except Exception:
        final="error"
    finally:
        try:
            storage.write("UPDATE results SET state=?,summary=? WHERE run_id=? AND state IN ('queued','running')",
                          ("cancelled" if final=="cancelled" else "error","No se ejecutó." if final=="cancelled" else "Ejecución interrumpida.",rid))
            storage.write("UPDATE runs SET state=?,ended_at=? WHERE id=?",(final,storage.now(),rid))
        finally:
            with LOCK: ACTIVE.pop(rid,None)
