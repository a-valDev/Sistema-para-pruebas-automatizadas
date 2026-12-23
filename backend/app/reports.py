"""On-demand PDF report, written directly to memory."""
from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

SEVERITY={"info":"Información","low":"Baja","medium":"Media","high":"Alta"}
STATUS={"passed":"Aprobada","failed":"Fallida","error":"Error","skipped":"Omitida","cancelled":"Cancelada","running":"En curso","queued":"En cola","completed":"Finalizada"}

def pdf(run):
    buffer=BytesIO()
    doc=SimpleDocTemplate(buffer,pagesize=A4,leftMargin=19*mm,rightMargin=19*mm,topMargin=20*mm,bottomMargin=18*mm,title="Informe de ejecución QA",author="QA Workbench")
    styles=getSampleStyleSheet()
    navy=colors.HexColor("#14233A")
    gray=colors.HexColor("#475569")
    styles.add(ParagraphStyle(name="TitleQA",fontName="Helvetica-Bold",fontSize=24,leading=28,textColor=navy,spaceAfter=10))
    styles.add(ParagraphStyle(name="LabelQA",fontName="Helvetica-Bold",fontSize=9,leading=12,textColor=gray,spaceBefore=8,spaceAfter=4))
    styles.add(ParagraphStyle(name="BodyQA",fontName="Helvetica",fontSize=9.5,leading=14,textColor=navy,spaceAfter=4,splitLongWords=True))
    styles.add(ParagraphStyle(name="HeadQA",fontName="Helvetica-Bold",fontSize=13,leading=17,textColor=navy,spaceBefore=12,spaceAfter=5,keepWithNext=True))
    styles.add(ParagraphStyle(name="StatusQA",fontName="Helvetica-Bold",fontSize=10,leading=14,textColor=navy))
    def p(value,style="BodyQA"):
        return Paragraph(escape(str(value)).replace("\n","<br/>"),styles[style])
    flow=[p("QA WORKBENCH","LabelQA"),p("Informe de ejecución","TitleQA"),
          p(run["project_name"],"HeadQA"),p("Identificador: "+run["id"]),p("Creado (UTC): "+run["created_at"]),
          p("Inicio (UTC): "+str(run.get("started_at") or "—")),p("Cierre (UTC): "+str(run.get("ended_at") or "—")),
          p("Estado: "+STATUS.get(run["state"],run["state"])),Spacer(1,7)]
    counts=run["counts"]
    data=[[p(t,"LabelQA") for t in ("Aprobadas","Fallidas","Errores","Omitidas","Canceladas")],
          [p(counts.get(k,0),"StatusQA") for k in ("passed","failed","error","skipped","cancelled")]]
    table=Table(data,colWidths=[34*mm]*5)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#E8EFF8")),("BACKGROUND",(0,1),(-1,1),colors.HexColor("#F5F8FC")),("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#D0DAE7")),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),8)]))
    flow+=[table,Spacer(1,8),p("Alcance y resultados","HeadQA"),p("Los resultados describen las comprobaciones configuradas. Una aprobación no certifica ausencia de defectos ni seguridad integral. Los estados omitido y error no equivalen a aprobación.")]
    for i,result in enumerate(run["results"],1):
        flow.append(p(f"{i}. {result['name']}","HeadQA"))
        flow.append(p(f"{STATUS.get(result['state'],result['state'])} · {result['duration_ms']/1000:.2f} s · {result['kind']}","LabelQA"))
        flow.append(p(result["summary"]))
        for d in result["details"]:
            text=f"[{SEVERITY.get(d.get('severity','info'),'Información').upper()}] {d['message']}"
            if d.get("file"): text+=" | Archivo: "+d["file"]+(f":{d['line']}" if d.get("line") else "")
            if d.get("expected"): text+=" | Esperado: "+d["expected"]
            if d.get("actual"): text+=" | Obtenido: "+d["actual"]
            flow.append(p(text))
        if result["log"]:
            flow.append(p("Salida filtrada (limitada)","LabelQA"))
            for line in result["log"].splitlines():
                flow.append(p(line))
        flow.append(Spacer(1,3))
    flow.extend([p("Privacidad y retención","HeadQA"),p("El informe se generó bajo demanda. La herramienta conserva los resultados en memoria durante la sesión; las salidas de comandos son opcionales y filtradas. Revise el informe antes de compartirlo.")])
    def footer(canvas,doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#D0DAE7"))
        canvas.line(19*mm,15*mm,191*mm,15*mm)
        canvas.setFont("Helvetica",8)
        canvas.setFillColor(gray)
        canvas.drawString(19*mm,10*mm,"QA Workbench | Informe local")
        canvas.drawRightString(191*mm,10*mm,f"Página {doc.page}")
        canvas.restoreState()
    doc.build(flow,onFirstPage=footer,onLaterPages=footer)
    return buffer.getvalue()
