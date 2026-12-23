const paths = {
  dashboard: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
  checks: '<rect x="5" y="3" width="15" height="18" rx="2"/><path d="m8 9 1.5 1.5L12 8m-4 8 1.5 1.5L12 15m2-5h3m-3 7h3"/>',
  activity: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
  file: '<path d="M6 3h8l5 5v12a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Zm8 0v6h5M8 13h8m-8 4h8"/>',
  shield: '<path d="m12 3 8 3v6c0 5-3.6 8-8 10-4.4-2-8-5-8-10V6Zm-3 9 2 2 4-4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  chevron: '<path d="m7 10 5 5 5-5"/>',
  arrow: '<path d="M5 12h14m-6-6 6 6-6 6"/>',
  back: '<path d="M19 12H5m6 6-6-6 6-6"/>',
  upload: '<path d="M12 16V4m-5 5 5-5 5 5M4 16v4h16v-4"/>',
  download: '<path d="M12 4v12m-5-5 5 5 5-5M4 17v4h16v-4"/>',
  search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>',
  play: '<path d="m8 5 12 7-12 7Z"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="1"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  alert: '<path d="m12 3 10 17H2Z"/><path d="M12 9v4m0 4h.01"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  edit: '<path d="m4 20 4-1L20 7l-4-4L4 15Zm10-15 4 4"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 10v7m4-7v7"/>',
  terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 9 3 3-3 3m6 0h4"/>',
  link: '<path d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1m2 4a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>',
  refresh: '<path d="M20 11a8 8 0 1 0-2 6m2-12v6h-6"/>',
};
export const icon = (name) => '<svg aria-hidden="true" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">'+(paths[name] || paths.file)+'</svg>';
export function staticIcons(){document.querySelectorAll("[data-icon]").forEach(e=>{e.innerHTML=icon(e.dataset.icon)})}
export const e = (value) => String(value ?? "").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
export const date = (s) => s ? new Intl.DateTimeFormat("es-CR",{dateStyle:"short",timeStyle:"short"}).format(new Date(s)) : "—";
export const labels = {passed:"Aprobada",failed:"Fallida",error:"Error",skipped:"Omitida",cancelled:"Cancelada",running:"En curso",queued:"En cola",completed:"Finalizada"};
export const statuses = ["passed","failed","error","skipped","cancelled"];
export const source = s=>({local:"Carpeta local",zip:"Archivo ZIP",folder:"Copia de carpeta",demo:"Ejemplo local"}[s]||s);
export function status(s){return '<span class="status '+e(s)+'">'+e(labels[s]||s)+'</span>'}
export function tags(items){return '<div class="tags">'+items.map(t=>'<span class="pill">'+e(t)+'</span>').join("")+'</div>'}
export function button(label,action,opts={}){const {tone="secondary",id="",sym="",disabled=false,title=""}=opts;return '<button type="button" class="'+e(tone)+'" data-action="'+e(action)+'"'+(id?' data-id="'+e(id)+'"':'')+(disabled?' disabled':'')+(title?' title="'+e(title)+'"':'')+'>'+(sym?icon(sym):"")+e(label)+'</button>'}
export function heading(title,description,actions=""){return '<div class="page-heading"><div><h1>'+e(title)+'</h1><p>'+e(description)+'</p></div><div class="heading-actions">'+actions+'</div></div>'}
export function stat(label,value,meta,sym,kind=""){return '<div class="stat"><div class="stat-top"><span>'+e(label)+'</span><span class="stat-icon '+e(kind)+'">'+icon(sym)+'</span></div><p class="stat-number">'+e(value)+'</p><p class="stat-meta">'+e(meta)+'</p></div>'}
export function empty(title,message,action="",sym="folder"){return '<div class="empty"><span class="empty-icon">'+icon(sym)+'</span><h3>'+e(title)+'</h3><p>'+e(message)+'</p><div class="action-row">'+action+'</div></div>'}
export function panel(title,description,content,action="",body=true){return '<section class="panel"><div class="panel-head"><div><h2>'+e(title)+'</h2>'+(description?'<p>'+e(description)+'</p>':"")+'</div>'+action+'</div>'+(body?'<div class="panel-body">'+content+'</div>':content)+'</section>'}
export function selectProject(projects,pid){return '<div class="project-context"><label for="project-selector">Proyecto activo</label><select id="project-selector" aria-label="Proyecto activo">'+projects.map(p=>'<option value="'+e(p.id)+'" '+(p.id===pid?'selected':'')+'>'+e(p.name)+'</option>').join("")+'</select></div>'}
export function reportLinks(id){return '<div class="action-row"><a class="secondary small" href="/api/runs/'+e(id)+'/report.pdf" download>'+icon("download")+' PDF</a><a class="secondary small" href="/api/runs/'+e(id)+'/report.json" download>'+icon("download")+' JSON</a></div>'}
export function dialogHead(title,sub){return '<div class="dialog-head"><div><h2 id="dialog-title">'+e(title)+'</h2><p>'+e(sub)+'</p></div><button class="icon-button" data-action="close-dialog" aria-label="Cerrar">'+icon("close")+'</button></div>'}
export function field(label,name,value="",type="text",help="",required=false,full=false){return '<div class="field '+(full?"full":"")+'"><label for="f-'+e(name)+'">'+e(label)+'</label><input id="f-'+e(name)+'" name="'+e(name)+'" type="'+e(type)+'" value="'+e(value)+'" '+(required?"required":"")+'>'+(help?'<small>'+e(help)+'</small>':"")+'</div>'}
export function nonempty(v){return String(v??"").trim()}
