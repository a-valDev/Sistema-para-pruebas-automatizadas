import {e,icon,staticIcons,button,dialogHead,field,nonempty} from "./ui.js";
import {dashboard,projectsView,automationsView,catalogRows,runsView,runDetail,reportsView,settingsView} from "./views.js";

const state = {
  projects:[], runs:[], session:null, projectId:"", catalog:[], selected:new Set(), filter:"",group:"",
  view:"dashboard", runId:"", run:null, resultFilter:"",openResults:new Set(),
};
const view=document.querySelector("#view");
const dialog=document.querySelector("#dialog");
const dialogContent=document.querySelector("#dialog-content");
const navigationLabels={dashboard:"Vista general",projects:"Proyectos",automations:"Automatizaciones",runs:"Ejecuciones",run:"Detalle de ejecución",reports:"Informes",settings:"Privacidad y sistema"};
let toastTimer, pollBusy=false, navigationVersion=0, dialogMode="";

function apiError(payload){
  if(Array.isArray(payload?.detail))return payload.detail.map(x=>x.msg||"Campo inválido").join("; ");
  return typeof payload?.detail==="string"?payload.detail:"No se pudo completar la solicitud.";
}
async function api(path,{method="GET",body,signal}={}){
  const headers={};
  if(method!=="GET")headers["X-QA-Client"]="workspace";
  if(!(body instanceof FormData)&&body!==undefined){headers["Content-Type"]="application/json";body=JSON.stringify(body)}
  const res=await fetch("/api"+path,{method,headers,body,signal,cache:"no-store"});
  if(!res.ok){let payload;try{payload=await res.json()}catch{payload={}};throw new Error(apiError(payload))}
  return res.status===204?null:res.json();
}
function toast(message,error=false){
  const el=document.querySelector("#toast");
  el.className="toast"+(error?" error":"");el.textContent=String(message);el.hidden=false;
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>{el.hidden=true},5000);
}
function reportError(err){
  if(dialog.open){const el=dialogContent.querySelector(".dialog-error");if(el){el.textContent=err.message;return}}
  toast(err.message,true);
}
function active(r){return ["queued","running"].includes(r.state)}
function currentProject(){return state.projects.find(p=>p.id===state.projectId)}
function go(name){if(location.hash==="#"+name) navigate();else location.hash=name}
function closeMobile(){document.querySelector("#sidebar").classList.remove("open");document.querySelector("#toggle-nav").setAttribute("aria-expanded","false")}
function render(){
  const activeNav=state.view==="run"?"runs":state.view;
  document.querySelectorAll("[data-view]").forEach(a=>a.dataset.view===activeNav?a.setAttribute("aria-current","page"):a.removeAttribute("aria-current"));
  document.querySelector("#breadcrumb").textContent=navigationLabels[state.view]||"Vista general";
  document.querySelector("#project-count").textContent=state.projects.length;
  const n=state.runs.filter(active).length;
  const count=document.querySelector("#active-count");count.textContent=n;count.hidden=!n;
  if(state.view==="dashboard")view.innerHTML=dashboard(state);
  else if(state.view==="projects")view.innerHTML=projectsView(state);
  else if(state.view==="automations")view.innerHTML=automationsView(state);
  else if(state.view==="runs")view.innerHTML=runsView(state);
  else if(state.view==="run")view.innerHTML=runDetail(state);
  else if(state.view==="reports")view.innerHTML=reportsView(state);
  else if(state.view==="settings")view.innerHTML=settingsView(state);
}
async function refresh(){
  const [projects,runs]=await Promise.all([api("/projects"),api("/runs")]);
  state.projects=projects;state.runs=runs;
  if(!currentProject())state.projectId=projects[0]?.id||"";
}
async function loadCatalog(reset=true){
  if(!state.projectId){state.catalog=[];state.selected.clear();return}
  const pid=state.projectId;
  const catalog=await api("/projects/"+pid+"/catalog");
  if(pid!==state.projectId)return;
  state.catalog=catalog;
  if(reset){state.selected=new Set(catalog.filter(t=>t.selected).map(t=>t.id));state.filter="";state.group=""}
  else {const available=new Set(catalog.map(t=>t.id));state.selected=new Set([...state.selected].filter(id=>available.has(id)))}
}
async function navigate(){
  const version=++navigationVersion;
  closeMobile();const hash=location.hash.slice(1)||"dashboard";
  const [section,id]=hash.split("/");
  state.view=Object.hasOwn(navigationLabels,section)?section:"dashboard";
  if(state.view==="run"){
    if(state.runId!==id){state.run=null;state.openResults.clear();state.resultFilter=""}
    state.runId=id||"";
  }
  render();
  try{
    if(state.view==="automations"){await loadCatalog(state.catalog.length===0)}
    if(state.view==="run"){if(!state.runId){go("runs");return} else state.run=await api("/runs/"+encodeURIComponent(state.runId))}
    if(state.view==="settings")state.session=await api("/session");
    if(version===navigationVersion)render();
  }catch(err){reportError(err)}
  window.scrollTo({top:0,behavior:"instant"});
}
function showDialog(content,mode){
  dialogMode=mode;dialogContent.innerHTML=content;
  if(!dialog.open)dialog.showModal();
  dialog.querySelector("input:not([type=checkbox]),select,button")?.focus();
}
function closeDialog(){
  if(dialogContent.querySelector("form.busy"))return;
  if(dialog.open)dialog.close();
}
dialog.addEventListener("cancel",event=>{if(dialogContent.querySelector("form.busy"))event.preventDefault()});
dialog.addEventListener("close",()=>{dialogMode="";dialogContent.innerHTML=""});
function dialogError(text){const el=dialogContent.querySelector(".dialog-error");if(el)el.textContent=text}
function setBusy(form,on,label="Procesando…"){
  form.classList.toggle("busy",on);
  const submit=form.querySelector('[type="submit"]');
  if(submit){if(on){submit.dataset.originalText=submit.textContent;submit.textContent=label;submit.disabled=true}else{submit.textContent=submit.dataset.originalText||"Guardar";submit.disabled=false}}
  dialogContent.querySelectorAll("button[data-action=close-dialog]").forEach(b=>b.disabled=on);
}
function importDialog(type="zip"){
  const tabs=["zip","folder","local"].map(x=>'<button type="button" role="tab" aria-selected="'+(type===x)+'" data-action="import-tab" data-id="'+x+'">'+({zip:"Archivo ZIP",folder:"Elegir carpeta",local:"Ruta local"}[x])+'</button>').join("");
  const choose=type==="local"?field("Ruta absoluta de la carpeta","path","","text","Ejemplo: C:\\Users\\usuario\\proyecto. No se copia el contenido.",true,true):
    '<div class="file-drop"><label for="import-file">'+(type==="zip"?"Seleccioná un ZIP":"Seleccioná una carpeta de proyecto")+'</label><input id="import-file" name="files" type="file" '+(type==="zip"?'accept=".zip,application/zip"':'webkitdirectory directory multiple')+' required><small>'+ (type==="zip"?"Máximo 150 MB comprimidos. No admite ZIP cifrados.":"Se excluyen cachés, dependencias y archivos de credenciales comunes; máximo 900 archivos.")+'</small><div id="import-file-info" class="subtle"></div></div>';
  showDialog(dialogHead("Importar proyecto","Usá archivos locales. No se envían a ningún servicio remoto.")+'<div class="tabs" role="tablist" aria-label="Origen del proyecto">'+tabs+'</div><form id="import-form" data-type="'+type+'">'+choose+
    field("Nombre (opcional)","name","","text","Si lo dejás vacío se utilizará el nombre del proyecto.",false,true)+
    '<p class="subtle">No se instalarán dependencias ni se ejecutará el código durante la importación.</p><p class="dialog-error" role="alert"></p><div class="form-actions">'+button("Cancelar","close-dialog")+'<button class="primary" type="submit">'+icon("upload")+' Importar y detectar</button></div></form>',"import");
}
const excluded=new Set([".git","node_modules",".venv","venv","__pycache__",".next","dist","build","coverage","target","bin","obj",".cache",".gradle",".idea",".vs",".turbo",".vercel",".pytest_cache",".mypy_cache","__macosx",".npmrc",".pypirc",".netrc",".ds_store","thumbs.db","id_rsa","id_ed25519"]);
function folderFiles(input){
  return [...input.files].filter(f=>!(f.webkitRelativePath||f.name).split("/").some(part=>excluded.has(part.toLowerCase())||part.toLowerCase().startsWith(".env")||/\.(pem|key|pfx|p12|jks|pyc)$/i.test(part)));
}
async function submitImport(form){
  const formData=new FormData(form);
  const type=form.dataset.type,name=String(formData.get("name")||"");
  setBusy(form,true,"Importando…");
  try{
    let p;
    if(type==="local")p=await api("/projects/local",{method:"POST",body:{name,path:nonempty(formData.get("path"))}});
    else{
      const input=form.querySelector("#import-file");
      const data=new FormData();data.append("name",name);
      if(type==="zip"){
        if(!input.files.length)throw new Error("Seleccioná un ZIP.");
        if(input.files[0].size>150*1024*1024)throw new Error("El ZIP supera 150 MB.");
        data.append("file",input.files[0]);
      }else{
        const files=folderFiles(input);
        if(!files.length)throw new Error("No hay archivos importables.");
        if(files.length>900||files.reduce((n,f)=>n+f.size,0)>150*1024*1024)throw new Error("La carpeta supera 900 archivos o 150 MB. Usá la opción Ruta local.");
        if(files.some(f=>f.size>20*1024*1024))throw new Error("Un archivo supera 20 MB. Usá la opción Ruta local.");
        for(const file of files)data.append("files",file,file.webkitRelativePath||file.name);
      }
      p=await api("/projects/import-"+type,{method:"POST",body:data});
    }
    await refresh();state.projectId=p.id;await loadCatalog(true);setBusy(form,false);closeDialog();toast("Proyecto importado correctamente.");go("automations");
  }catch(err){setBusy(form,false);dialogError(err.message)}
}
const commandPresets={
  cypress:{name:"Cypress E2E",executable:"node_modules/.bin/cypress",args:["run"]},
  vitest:{name:"Vitest",executable:"node_modules/.bin/vitest",args:["run"]},
  playwright:{name:"Playwright",executable:"node_modules/.bin/playwright",args:["test"]},
  jest:{name:"Jest",executable:"node_modules/.bin/jest",args:["--ci"]},
  eslint:{name:"ESLint",executable:"node_modules/.bin/eslint",args:["."]},
  prettier:{name:"Prettier",executable:"node_modules/.bin/prettier",args:["--check","."]},
  k6:{name:"k6 · rendimiento",executable:"k6",args:["run","tests/performance.js"]},
  newman:{name:"Newman · Postman",executable:"newman",args:["run","tests/collection.json"]},
  lighthouse:{name:"Lighthouse",executable:"lighthouse",args:[]},
  axe:{name:"axe CLI",executable:"axe",args:[]},
  selenium:{name:"Selenium / Pytest",executable:"python",args:["-m","pytest","-q"]},
  dotnet:{name:".NET Test",executable:"dotnet",args:["test","--no-restore"]},
  maven:{name:"Maven Test",executable:"mvn",args:["-o","test"]}
};
function presetPicker(){
  return '<div class="field spaced"><label for="automation-preset">Plantilla opcional</label><select id="automation-preset"><option value="">Configurar manualmente</option>'+Object.entries(commandPresets).map(([key,p])=>'<option value="'+key+'">'+e(p.name)+'</option>').join("")+'</select><small>Las plantillas requieren herramientas instaladas y rutas reales del proyecto. Podés editar cada argumento antes de guardar.</small></div>';
}
function automationFields(kind,cfg={}){
  if(kind==="command")return presetPicker()+'<div class="warning-box">'+icon("alert")+'<span>Ejecuta código con los permisos del usuario. Solo se admite un ejecutable y argumentos separados, sin instalar herramientas ni enviar credenciales automáticamente.</span></div><div class="form-grid">'+
    field("Ejecutable","executable",cfg.executable||"","text","Ej.: npm, python, dotnet, k6 o node_modules/.bin/cypress.",true,true)+
    '<div class="field full"><label for="f-args">Argumentos (un argumento por línea)</label><textarea id="f-args" name="args" placeholder="run&#10;test">'+e((cfg.args||[]).join("\n"))+'</textarea><small>No uses credenciales ni operadores de shell.</small></div>'+
    field("Subcarpeta de trabajo","cwd",cfg.cwd||".","text","Relativa a la raíz del proyecto.",true)+field("Tiempo máximo (segundos)","timeout",cfg.timeout||180,"number","Entre 1 y 600.",true)+'</div>';
  const extra=kind==="json_api"?field("Propiedades requeridas","keys",(cfg.keys||[]).join(", "),"text","Ej.: data.id, status",true,true):
    kind==="headers"?field("Cabeceras requeridas","headers",(cfg.headers||[]).join(", "),"text","Ej.: X-Content-Type-Options, Content-Security-Policy",true,true):
    kind==="latency"?field("Umbral máximo (ms)","threshold_ms",cfg.threshold_ms||1500,"number","Entre 50 y 60000.",true)+field("Número de solicitudes","samples",cfg.samples||3,"number","Entre 1 y 10 solicitudes secuenciales.",true):"";
  return '<div class="form-grid">'+field("Ruta HTTP","path",cfg.path||"/","text","Ruta del mismo servidor, sin parámetros ni credenciales.",true)+field("Estado esperado","expected",cfg.expected||200,"number","Código HTTP entre 100 y 599.",true)+extra+'</div>';
}
function automationDialog(existing=null){
  const kind=existing?.kind||"http";
  const options=[["http","Disponibilidad HTTP"],["json_api","Contrato JSON"],["headers","Cabeceras de seguridad"],["latency","Latencia HTTP"],["command","Comando local"]];
  showDialog(dialogHead(existing?"Editar automatización":"Nueva automatización","Definí una comprobación reutilizable para el proyecto activo.")+'<form id="automation-form" data-id="'+e(existing?.id||"")+'">'+field("Nombre de la automatización","name",existing?.name||"","text","",true,true)+'<div class="field spaced"><label for="automation-kind">Tipo</label><select id="automation-kind" name="kind">'+options.map(([k,label])=>'<option value="'+k+'" '+(kind===k?"selected":"")+'>'+label+'</option>').join("")+'</select></div><div id="automation-fields">'+automationFields(kind,existing?.config||{})+'</div><p class="dialog-error" role="alert"></p><div class="form-actions">'+button("Cancelar","close-dialog")+'<button class="primary" type="submit">'+icon("check")+' Guardar automatización</button></div></form>',"automation");
}
const csv=value=>String(value||"").split(",").map(s=>s.trim()).filter(Boolean);
async function submitAutomation(form){
  const d=new FormData(form),kind=d.get("kind");
  const body={name:nonempty(d.get("name")),kind};
  if(kind==="command")Object.assign(body,{executable:nonempty(d.get("executable")),args:String(d.get("args")||"").split("\n").map(x=>x.trim()).filter(Boolean),cwd:nonempty(d.get("cwd"))||".",timeout:Number(d.get("timeout"))});
  else Object.assign(body,{path:nonempty(d.get("path")),expected:Number(d.get("expected")),keys:csv(d.get("keys")),headers:csv(d.get("headers")),threshold_ms:Number(d.get("threshold_ms")||1500),samples:Number(d.get("samples")||3)});
  const id=form.dataset.id;
  setBusy(form,true,"Guardando…");
  try{
    const path="/projects/"+state.projectId+"/automations"+(id?"/"+id:"");
    const created=await api(path,{method:id?"PUT":"POST",body});
    await loadCatalog(false);state.selected.add(created.id);setBusy(form,false);closeDialog();render();toast("Automatización guardada.");
  }catch(err){setBusy(form,false);dialogError(err.message)}
}
function runDialog(){
  const tasks=state.catalog.filter(t=>state.selected.has(t.id));
  if(!tasks.length)return;
  const commands=tasks.some(t=>t.requires_trust);
  const network=tasks.some(t=>["http","json_api","headers","latency"].includes(t.kind));
  if(network&&!currentProject()?.base_url){toast("Configurá una URL base en Proyectos.",true);return}
  showDialog(dialogHead("Confirmar ejecución",tasks.length+" comprobaciones seleccionadas · "+currentProject().name)+'<form id="run-form">'+
    '<div class="notice">'+icon("shield")+'<span>Los resultados se conservarán únicamente durante esta sesión. Las inspecciones de archivos no ejecutan código.</span></div>'+
    (commands?'<div class="warning-box">'+icon("alert")+'<span>Los comandos pueden modificar archivos, iniciar procesos o conectar a otras redes. No son un entorno aislado. Ejecutá únicamente proyectos y comandos de confianza.</span></div><label class="checkline"><input type="checkbox" name="allow_commands" required><span><strong>Confío en este proyecto y autorizo los comandos seleccionados.</strong></span></label><label class="checkline"><input type="checkbox" name="retain_output"><span><strong>Incluir salida filtrada del comando en memoria</strong>Opcional. El filtrado de secretos no es infalible; verificá el informe antes de compartirlo.</span></label>':"")+
    (network?'<label class="checkline"><input type="checkbox" name="allow_http" required><span><strong>Autorizo solicitudes HTTP GET a '+e(currentProject().base_url)+'</strong>Solo contra un sistema propio o con autorización. Sin credenciales ni redirecciones.</span></label>':"")+
    '<p class="dialog-error" role="alert"></p><div class="form-actions">'+button("Cancelar","close-dialog")+'<button class="primary" type="submit">'+icon("play")+' Iniciar ejecución</button></div></form>',"run");
}
async function submitRun(form){
  const data=new FormData(form);
  setBusy(form,true,"Iniciando…");
  try{
    const created=await api("/runs",{method:"POST",body:{project_id:state.projectId,task_ids:[...state.selected],allow_commands:data.has("allow_commands"),allow_http:data.has("allow_http"),retain_output:data.has("retain_output")}});
    setBusy(form,false);closeDialog();await refresh();go("run/"+created.id);toast("Ejecución iniciada.");
  }catch(err){setBusy(form,false);dialogError(err.message)}
}
function confirmDialog(title,description,action,id=""){
  showDialog(dialogHead(title,description)+'<p class="dialog-error" role="alert"></p><div class="form-actions">'+button("Cancelar","close-dialog")+button("Confirmar",action,{tone:"danger",id})+'</div>',"confirm");
}
function updateSelected(){
  const count=document.querySelector("#selection-count"),run=document.querySelector("#run-selected");
  if(count)count.textContent=state.selected.size+" seleccionadas";
  document.querySelectorAll('[data-action="run-selected"]').forEach(b=>b.disabled=!state.selected.size);
}
function renderCatalogRows(){
  const el=document.querySelector("#catalog-rows");
  if(el)el.innerHTML=catalogRows(state);
  updateSelected();
}
async function selectProject(pid,nextView){
  if(!state.projects.some(p=>p.id===pid))return;
  state.projectId=pid;state.catalog=[];state.selected.clear();await loadCatalog(true);
  if(nextView)go(nextView);else render();
}
async function handleAction(action,id){
  if(action.startsWith("go-")){go(action.slice(3));return}
  switch(action){
    case "import":importDialog();break;
    case "import-tab":importDialog(id);break;
    case "close-dialog":closeDialog();break;
    case "demo":{const p=await api("/projects/demo",{method:"POST"});await refresh();state.projectId=p.id;await loadCatalog(true);go("automations");toast("Ejemplo local creado. Contiene fallos intencionales para demostrar el informe.");break}
    case "select-project":await selectProject(id);break;
    case "project-automations":await selectProject(id,"automations");break;
    case "remove-project":confirmDialog("Quitar proyecto","Se eliminarán sus resultados temporales y las copias importadas. La carpeta local original no se modifica.","confirm-remove",id);break;
    case "confirm-remove":await api("/projects/"+id,{method:"DELETE"});state.catalog=[];state.selected.clear();await refresh();closeDialog();render();toast("Proyecto eliminado.");break;
    case "new-automation":automationDialog();break;
    case "edit-automation":{const item=state.catalog.find(x=>x.id===id);if(item)automationDialog(item);break}
    case "delete-automation":confirmDialog("Eliminar automatización","Se quitará esta definición personalizada. Las ejecuciones anteriores conservan sus resultados.","confirm-delete-automation",id);break;
    case "confirm-delete-automation":await api("/projects/"+state.projectId+"/automations/"+id,{method:"DELETE"});await loadCatalog(false);closeDialog();render();toast("Automatización eliminada.");break;
    case "select-visible":document.querySelectorAll("[data-task]").forEach(box=>{state.selected.add(box.dataset.task);box.checked=true});updateSelected();break;
    case "deselect":state.selected.clear();document.querySelectorAll("[data-task]").forEach(box=>box.checked=false);updateSelected();break;
    case "run-selected":runDialog();break;
    case "open-run":go("run/"+id);break;
    case "cancel-run":await api("/runs/"+id+"/cancel",{method:"POST",body:{}});toast("Cancelación solicitada.");break;
    case "clear-session":confirmDialog("Limpiar la sesión","Se perderán todas las automatizaciones y resultados en memoria. Descargá los informes que necesités antes de continuar.","confirm-clear");break;
    case "confirm-clear":await api("/session",{method:"DELETE"});state.projectId="";state.catalog=[];state.selected.clear();state.run=null;await refresh();closeDialog();render();toast("Sesión limpiada.");break;
    case "refresh-settings":state.session=await api("/session");render();break;
  }
}
document.addEventListener("click",event=>{
  const trigger=event.target.closest("[data-action]");
  if(!trigger||trigger.disabled)return;
  if(trigger.tagName==="BUTTON")event.preventDefault();
  handleAction(trigger.dataset.action,trigger.dataset.id||"").catch(reportError);
});
document.addEventListener("submit",async event=>{
  const form=event.target;
  if(!["project-settings","import-form","automation-form","run-form"].includes(form.id))return;
  event.preventDefault();
  if(form.classList.contains("busy"))return;
  if(form.id==="import-form")return submitImport(form);
  if(form.id==="automation-form")return submitAutomation(form);
  if(form.id==="run-form")return submitRun(form);
  try{
    const d=new FormData(form);
    await api("/projects/"+state.projectId,{method:"PATCH",body:{name:nonempty(d.get("name")),base_url:nonempty(d.get("base_url"))}});
    await refresh();await loadCatalog(true);render();toast("Configuración guardada.");
  }catch(err){reportError(err)}
});
document.addEventListener("change",event=>{
  const el=event.target;
  if(el.matches("[data-task]")){el.checked?state.selected.add(el.dataset.task):state.selected.delete(el.dataset.task);updateSelected()}
  else if(el.id==="group-filter"){state.group=el.value;renderCatalogRows()}
  else if(el.id==="project-selector"){selectProject(el.value).catch(reportError)}
  else if(el.id==="result-filter"){state.resultFilter=el.value;render()}
  else if(el.id==="automation-kind"){document.querySelector("#automation-fields").innerHTML=automationFields(el.value)}
  else if(el.id==="automation-preset"){
    const p=commandPresets[el.value];
    if(p){
      document.querySelector("#f-name").value=p.name;
      document.querySelector("#f-executable").value=p.executable;
      const args=[...p.args];
      if(["lighthouse","axe"].includes(el.value))args.push(currentProject()?.base_url||"http://localhost:3000");
      if(el.value==="lighthouse")args.push("--quiet","--output=json","--output-path=stdout");
      document.querySelector("#f-args").value=args.join("\n");
    }
  }
  else if(el.id==="import-file"){
    const output=document.querySelector("#import-file-info");
    const files=dialogContent.querySelector("#import-form").dataset.type==="folder"?folderFiles(el):[...el.files];
    output.textContent=files.length+" archivos seleccionados · "+(files.reduce((a,f)=>a+f.size,0)/1024/1024).toFixed(2)+" MB";
  }
});
document.addEventListener("input",event=>{if(event.target.id==="filter-catalog"){state.filter=event.target.value;renderCatalogRows()}});
document.addEventListener("toggle",event=>{const el=event.target;if(el.matches?.("[data-result]"))el.open?state.openResults.add(el.dataset.result):state.openResults.delete(el.dataset.result)},true);
document.querySelector("#toggle-nav").addEventListener("click",()=>{const open=document.querySelector("#sidebar").classList.toggle("open");document.querySelector("#toggle-nav").setAttribute("aria-expanded",String(open))});
window.addEventListener("hashchange",navigate);
async function poll(){
  if(pollBusy||document.hidden)return;
  // No recurring tracking or remote requests. Only local state refresh.
  pollBusy=true;
  try{
    const old=JSON.stringify(state.runs);
    state.runs=await api("/runs");
    const changed=old!==JSON.stringify(state.runs);
    if(state.view==="run"&&state.runId&&!dialog.open){
      const next=await api("/runs/"+encodeURIComponent(state.runId));
      if(JSON.stringify(next)!==JSON.stringify(state.run)){
        state.openResults=new Set([...document.querySelectorAll("details[data-result][open]")].map(x=>x.dataset.result));
        state.run=next;render();
      }
    }else if(changed&&!dialog.open&&["dashboard","runs","reports"].includes(state.view))render();
    document.querySelector("#connection").textContent="Local";
    const count=document.querySelector("#active-count");const n=state.runs.filter(active).length;count.hidden=!n;count.textContent=n;
  }catch{document.querySelector("#connection").textContent="Sin conexión"}finally{pollBusy=false}
}
staticIcons();
document.querySelector("#toast").hidden=true;
(async()=>{try{await refresh();await navigate();setInterval(poll,1200)}catch(err){view.innerHTML='<section class="panel">'+e(err.message)+'</section>';reportError(err)}})();
