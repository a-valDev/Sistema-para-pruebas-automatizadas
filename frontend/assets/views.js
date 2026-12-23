import {e,icon,date,labels,status,statuses,source,tags,button,heading,stat,empty,panel,selectProject,reportLinks,field} from "./ui.js";

const asNum = n=>Number(n)||0;
const active = r=>["queued","running"].includes(r.state);
const current = s=>s.projects.find(p=>p.id===s.projectId);
const runStatus = r=>r.state==="completed"&&(r.failed||r.errors) ? '<span class="status failed">Con incidencias</span>':status(r.state);

export function runsTable(runs,limit=200,withReports=false){
  if(!runs.length)return empty("No hay ejecuciones","Los resultados aparecerán aquí cuando ejecutes una automatización.",button("Ver automatizaciones","go-automations",{sym:"checks"}),"activity");
  return '<div class="table-wrap"><table><thead><tr><th>Proyecto / ejecución</th><th>Estado</th><th>Aprobadas</th><th>Incidencias</th><th>Fecha</th><th></th></tr></thead><tbody>'+runs.slice(0,limit).map(r=>'<tr><td><strong>'+e(r.project_name)+'</strong><div class="subtle">'+e(r.id.slice(0,12).toUpperCase())+'</div></td><td>'+runStatus(r)+'</td><td>'+asNum(r.passed)+' / '+asNum(r.total)+'</td><td>'+asNum(r.failed+r.errors)+'</td><td>'+e(date(r.created_at))+'</td><td class="right">'+(withReports&&!active(r)?reportLinks(r.id):button("Ver detalle","open-run",{tone:"ghost small",id:r.id,sym:"arrow"}))+'</td></tr>').join("")+'</tbody></table></div>';
}

export function dashboard(s){
  const totals=s.runs.reduce((sum,r)=>({passed:sum.passed+asNum(r.passed),failed:sum.failed+asNum(r.failed),errors:sum.errors+asNum(r.errors),skipped:sum.skipped+asNum(r.skipped),total:sum.total+asNum(r.total)}),{passed:0,failed:0,errors:0,skipped:0,total:0});
  const complete=totals.passed+totals.failed+totals.errors;
  const rate=complete?Math.round(totals.passed/complete*100)+"%":"—";
  const metrics=[["Aprobadas",totals.passed,"green"],["Fallidas",totals.failed,"red"],["Errores",totals.errors,"orange"],["Omitidas",totals.skipped,""]];
  const distribution=metrics.map(([label,n,color])=>'<div class="metric-row"><span>'+label+'</span><progress class="bar-track '+color+'" max="'+Math.max(1,totals.total)+'" value="'+n+'" aria-label="'+label+'"></progress><strong>'+n+'</strong></div>').join("")+'<p class="subtle">Los resultados omitidos no se contabilizan como aprobados.</p>';
  const quick=s.projects.length?'<div class="start-card"><div><h3>'+e(current(s)?.name||"Proyecto activo")+'</h3><p>Seleccioná las comprobaciones del catálogo y ejecutalas de forma local. El código nunca se inicia sin autorización.</p><div class="action-row">'+button("Configurar ejecución","go-automations",{tone:"primary",sym:"play"})+button("Ver proyectos","go-projects",{sym:"folder"})+'</div></div><span class="start-icon">'+icon("checks")+'</span></div>':
    '<div class="start-card"><div><h3>Importá tu primer proyecto</h3><p>Elegí un ZIP, una carpeta o una ruta local. El catálogo se ajustará a las tecnologías detectadas.</p><div class="action-row">'+button("Importar proyecto","import",{tone:"primary",sym:"upload"})+button("Abrir ejemplo de QA","demo",{sym:"folder"})+'</div></div><span class="start-icon">'+icon("folder")+'</span></div>';
  return heading("Vista general","Controlá la calidad del código, las pruebas y las incidencias de tus proyectos.",button("Nueva ejecución","go-automations",{tone:"primary",sym:"play",disabled:!s.projects.length}))+
    '<div class="stats">'+stat("Proyectos",s.projects.length,"Disponibles en esta sesión","folder")+stat("Ejecuciones",s.runs.length,s.runs.filter(active).length+" activas o en cola","activity")+stat("Tasa de aprobación",rate,complete+" pruebas evaluadas","check","good")+stat("Incidencias",totals.failed+totals.errors,"Fallos y errores registrados","alert","warn")+'</div>'+
    '<div class="grid-two">'+panel("Preparar una ejecución","Importación y configuración",quick)+panel("Distribución de resultados","Resultados de la sesión actual",distribution)+'</div>'+
    panel("Ejecuciones recientes","Seguimiento de las últimas verificaciones",runsTable(s.runs,6),button("Ver historial","go-runs",{tone:"ghost small",sym:"arrow"}),false);
}

export function projectsView(s){
  const project=current(s);
  const cards=s.projects.map(p=>'<article class="project-card '+(p.id===s.projectId?"selected":"")+'"><div class="project-title"><span class="project-symbol">'+icon("folder")+'</span><div><h3>'+e(p.name)+'</h3><small>'+e(source(p.source))+' · '+e(date(p.created_at))+'</small></div></div>'+tags(p.stack)+'<div class="subtle">'+e(p.base_url?"Destino HTTP: "+p.base_url:"Sin destino HTTP configurado")+'</div><div class="action-row">'+button("Abrir","select-project",{tone:p.id===s.projectId?"primary small":"secondary small",id:p.id})+button("Automatizaciones","project-automations",{tone:"ghost small",sym:"arrow",id:p.id})+button("Quitar","remove-project",{tone:"danger small",sym:"trash",id:p.id})+'</div></article>').join("");
  const settings=project?panel("Configuración del proyecto","Los cambios no modifican los archivos del proyecto.",'<form id="project-settings"><div class="form-grid">'+field("Nombre del proyecto","name",project.name,"text","",true)+field("URL base (opcional)","base_url",project.base_url,"url","Solo pruebas HTTP autorizadas. Ej.: http://localhost:3000")+'</div><div class="form-actions"><button class="primary" type="submit">'+icon("check")+' Guardar configuración</button></div></form>'):"";
  return heading("Proyectos","Importá, configurá y administrá los proyectos de esta sesión.",button("Importar proyecto","import",{tone:"primary",sym:"upload"}))+
    (cards?'<div class="project-grid">'+cards+'</div>':'<section class="panel">'+empty("No hay proyectos","Importá un archivo ZIP o seleccioná una carpeta del equipo.",button("Importar","import",{tone:"primary",sym:"upload"}))+'</section>')+
    (settings?'<div class="panel-offset">'+settings+'</div>':"");
}

const kindLabels={inventory:"Inventario",documentation:"Documentación",json:"JSON",python:"Python",html:"HTML",secrets:"Patrones",lockfile:"Dependencias",http:"HTTP",json_api:"JSON API",headers:"Cabeceras",latency:"Latencia",command:"CLI"};
export function catalogRows(s){
  const filter=s.filter.toLowerCase().trim(),group=s.group;
  const list=s.catalog.filter(t=>(!group||t.group===group)&&(!filter||(t.name+" "+t.description+" "+t.kind+" "+t.group).toLowerCase().includes(filter)));
  let prior="";
  let result="";
  for(const task of list){
    if(task.group!==prior){prior=task.group;result+='<tr class="catalog-group"><td colspan="5">'+e(prior)+'</td></tr>'}
    const command=task.kind==="command"?'<code>'+e(task.config.executable+" "+task.config.args.join(" "))+'</code>':"";
    result+='<tr><td class="select-col"><input type="checkbox" data-task="'+e(task.id)+'" aria-label="Seleccionar '+e(task.name)+'" '+(s.selected.has(task.id)?"checked":"")+'></td><td><div class="case-name"><div><strong>'+e(task.name)+'</strong><div class="subtle">'+e(task.description)+'</div>'+command+'</div></div></td><td><span class="pill">'+e(kindLabels[task.kind]||task.kind)+'</span></td><td>'+(task.requires_trust?'<span class="case-trust">Requiere autorización</span>':'<span class="subtle">'+(task.group==="Servicios HTTP"||["http","headers","json_api","latency"].includes(task.kind)?"HTTP autorizado":"Solo lectura")+'</span>')+'</td><td class="right">'+(task.group==="Personalizadas"?'<div class="action-row">'+button("Editar","edit-automation",{tone:"ghost small",id:task.id,sym:"edit"})+button("Quitar","delete-automation",{tone:"danger small",id:task.id,sym:"trash"})+'</div>':"")+'</td></tr>';
  }
  return result||'<tr><td colspan="5" class="muted">No hay comprobaciones que coincidan con la búsqueda.</td></tr>';
}
export function automationsView(s){
  const project=current(s);
  if(!project)return heading("Automatizaciones","Definí y ejecutá comprobaciones de calidad.")+'<section class="panel">'+empty("Elegí un proyecto","Importá un proyecto para detectar las herramientas compatibles.",button("Importar proyecto","import",{tone:"primary",sym:"upload"}),"checks")+'</section>';
  const groups=[...new Set(s.catalog.map(t=>t.group))];
  return heading("Automatizaciones","Catálogo adaptable, comprobaciones de código y pruebas personalizadas.",button("Nueva automatización","new-automation",{tone:"secondary",sym:"plus"})+button("Ejecutar","run-selected",{tone:"primary",sym:"play",disabled:!s.selected.size}))+
    selectProject(s.projects,s.projectId)+(!project.base_url?'<div class="notice">'+icon("info")+'<span>Para comprobar una aplicación o API, configurá su URL base en <button class="ghost small" data-action="go-projects">Proyectos</button>. Las inspecciones de archivos no requieren un servidor.</span></div>':"")+
    panel("Catálogo de comprobaciones",e(s.catalog.length)+" disponibles para este proyecto",
      '<div class="toolbar"><div class="search">'+icon("search")+'<input id="filter-catalog" type="search" placeholder="Buscar automatización" aria-label="Buscar automatización" value="'+e(s.filter)+'"></div><select id="group-filter" aria-label="Categoría"><option value="">Todas las categorías</option>'+groups.map(g=>'<option value="'+e(g)+'" '+(s.group===g?"selected":"")+'>'+e(g)+'</option>').join("")+'</select><div class="toolbar-right">'+button("Seleccionar visibles","select-visible",{tone:"secondary small"})+button("Limpiar selección","deselect",{tone:"ghost small"})+'</div></div>'+
      '<div class="table-wrap"><table><thead><tr><th class="select-col">Usar</th><th>Comprobación</th><th>Tipo</th><th>Modalidad</th><th></th></tr></thead><tbody id="catalog-rows">'+catalogRows(s)+'</tbody></table></div><div class="runbar"><div><strong id="selection-count">'+s.selected.size+' seleccionadas</strong><small>Solo se ejecutarán las comprobaciones marcadas.</small></div><button class="primary" data-action="run-selected" id="run-selected" '+(!s.selected.size?"disabled":"")+'>'+icon("play")+' Ejecutar seleccionadas</button></div>',"",false);
}

export function runsView(s){
  return heading("Ejecuciones","Historial temporal de ejecuciones y evidencias.",button("Nueva ejecución","go-automations",{tone:"primary",sym:"play",disabled:!s.projects.length}))+
    panel("Historial",s.runs.length+" ejecuciones en esta sesión",runsTable(s.runs),"",false);
}
export function runDetail(s){
  const r=s.run;
  if(!r)return heading("Detalle de ejecución","Cargando los resultados…")+'<div class="loading">Cargando…</div>';
  const terminal=!active(r);
  const count=r.results.length;
  const done=r.results.filter(x=>!["queued","running"].includes(x.state)).length;
  const by=r.counts;
  const filtered=s.resultFilter?r.results.filter(x=>x.state===s.resultFilter):r.results;
  const results=filtered.map(result=>{
    const findings=result.details.map(d=>'<div class="finding"><p class="finding-title">'+e(d.message)+'</p><small>Severidad: '+e(({info:"Informativa",low:"Baja",medium:"Media",high:"Alta"})[d.severity]||"Informativa")+'</small>'+(d.file?'<small><strong>Ubicación:</strong> '+e(d.file)+(d.line?':'+e(d.line):"")+'</small>':"")+(d.expected?'<small><strong>Esperado:</strong> '+e(d.expected)+'</small>':"")+(d.actual?'<small><strong>Obtenido:</strong> '+e(d.actual)+'</small>':"")+'</div>').join("");
    return '<details class="result" data-result="'+e(result.id)+'" '+(s.openResults.has(result.id)?"open":"")+'><summary>'+status(result.state)+'<span class="result-info"><strong>'+e(result.name)+'</strong><small>'+e(result.summary||"Pendiente de ejecución")+'</small></span><span class="subtle">'+(result.duration_ms/1000).toFixed(2)+' s</span><span class="detail-chevron">'+icon("chevron")+'</span></summary><div class="result-details">'+(findings||'<p class="muted">'+e(result.summary||"Aún no hay evidencia.")+'</p>')+(result.log?'<p><strong>Salida filtrada (limitada)</strong></p><pre class="code-log">'+e(result.log)+'</pre>':"")+'</div></details>';
  }).join("");
  return heading("Detalle de ejecución",r.project_name+" · "+date(r.created_at),button("Volver","go-runs",{sym:"back"})+(terminal?reportLinks(r.id):button("Cancelar ejecución","cancel-run",{tone:"danger",sym:"stop",id:r.id})))+
    '<div class="run-summary">'+status(r.state)+'<span class="subtle">ID: '+e(r.id.slice(0,12).toUpperCase())+'</span><div class="run-progress"><progress class="bar-track" value="'+done+'" max="'+Math.max(1,count)+'"></progress><span>'+done+' / '+count+'</span></div></div>'+
    '<div class="stats">'+stat("Aprobadas",by.passed||0,"Comprobaciones satisfactorias","check","good")+stat("Fallidas",by.failed||0,"Condición no satisfecha","alert","warn")+stat("Errores",by.error||0,"No se pudo completar","alert","warn")+stat("Omitidas / canceladas",(by.skipped||0)+(by.cancelled||0),"No cuentan como aprobación","clock")+'</div>'+
    '<div class="result-head"><h2>Resultados y evidencia</h2><select id="result-filter" aria-label="Filtrar resultados"><option value="">Todos los estados</option>'+[...statuses,"queued","running"].map(k=>'<option value="'+k+'" '+(s.resultFilter===k?"selected":"")+'>'+labels[k]+'</option>').join("")+'</select></div><div class="result-list">'+(results||empty("Sin resultados","No hay resultados con este filtro."))+'</div>';
}
export function reportsView(s){
  const finished=s.runs.filter(r=>!active(r));
  return heading("Informes","Descargá los resultados detallados y la evidencia en PDF o JSON.")+
    '<div class="notice">'+icon("shield")+'<span>Los informes se generan bajo demanda. Se guardan únicamente si los descargás; revisá su contenido antes de compartirlo.</span></div>'+
    panel("Informes disponibles",finished.length+" ejecuciones terminadas",runsTable(finished,200,true),"",false);
}
export function settingsView(s){
  const toolCards=(s.session?.tools||[]).map(t=>'<div class="tool"><strong>'+e(t.name)+'</strong>'+status(t.available?"passed":"skipped")+'</div>').join("");
  return heading("Privacidad y sistema","Controles del entorno local, almacenamiento y herramientas.")+
    '<div class="grid-two">'+panel("Privacidad de la sesión","No se guarda historial después de cerrar el proceso.",
      '<div class="settings-list"><div class="setting-row"><div><strong>Almacenamiento de resultados</strong><small>SQLite en memoria. Sin archivos de base de datos.</small></div><span class="status passed">En memoria</span></div><div class="setting-row"><div><strong>Telemetría y servicios externos</strong><small>Sin cuentas, publicidad, rastreadores ni analítica.</small></div><span class="status passed">Desactivados</span></div><div class="setting-row"><div><strong>Importaciones</strong><small>Copias temporales, depuradas al cerrar normalmente.</small></div><span class="status passed">Temporal</span></div><div class="setting-row"><div><strong>Comandos y peticiones HTTP</strong><small>Solo se ejecutan si se autorizan de forma explícita.</small></div><span class="status passed">Restringidos</span></div></div>')+
      panel("Limpiar espacio de trabajo","Acción irreversible en esta sesión.",'<p class="subtle">Elimina proyectos importados, automatizaciones e historial en memoria. No elimina los archivos de las carpetas locales registradas.</p>'+button("Limpiar sesión","clear-session",{tone:"danger",sym:"trash",disabled:!s.projects.length}))+'</div>'+
    panel("Herramientas disponibles en PATH","La detección no instala software. Los binarios locales del proyecto pueden requerir instalación previa.",'<div class="tool-grid">'+toolCards+'</div>',button("Actualizar","refresh-settings",{tone:"secondary small",sym:"refresh"}))+
    '<div class="warning-box panel-offset">'+icon("alert")+'<span>Los comandos autorizados se ejecutan con los permisos de tu usuario, no dentro de una máquina virtual. No ejecutes código desconocido. Para aislamiento fuerte usá una VM o contenedor separado. El sistema no es un escáner de seguridad completo.</span></div>';
}
