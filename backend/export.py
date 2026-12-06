from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer

INK = "#202c27"
TEAL = "#125444"

def export_pdf(title, kit, settings, mode):
    buffer = BytesIO()
    home = Path(__file__).parent / "fonts"
    font = "Helvetica"
    if (home / "DejaVuSans.ttf").exists():
        pdfmetrics.registerFont(TTFont("RevisionSans", str(home / "DejaVuSans.ttf")))
        font = "RevisionSans"
    def style(name,size,leading,color,after=5,before=0):
        return ParagraphStyle(name,fontName=font,fontSize=size,leading=leading,textColor=colors.HexColor(color),spaceAfter=after,spaceBefore=before,alignment=TA_LEFT)
    body=style("body",10,14,INK)
    sub=style("sub",11,16,TEAL,5,7)
    heading=style("heading",16,21,TEAL,8,14)
    heading.keepWithNext = True
    sub.keepWithNext = True
    banner=style("banner",28,34,INK)
    small=style("small",8,12,TEAL)
    story=[]
    def p(text,st=body):
        story.append(Paragraph(escape(str(text)).replace("\n","<br/>"),st))
    p("REVISION KIT  /  LECTURE STUDY GUIDE",small)
    p(title,banner)
    p(f"{'Extractive demo' if mode=='demo' else 'AI-generated'} • {settings['level'].title()} • {settings['length'].title()} summary",small)
    p("Selected summary",heading)
    for s in kit[settings["length"]]: p("• "+s)
    p("Key concepts",heading)
    for c in kit["concepts"]:
        p(f'{c["topic"]}  [Source {c["source"]}]',sub)
        p(c["definition"])
        for point in c["points"]:
            if point != c["definition"]: p("• "+point)
        if c["example"]: p(c["example"])
    p("Glossary",heading)
    for x in kit["definitions"]: p(f'{x["term"]}: {x["meaning"]}  [Source {x["source"]}]')
    p("Flashcards",heading)
    for x in kit["cards"]:
        p(x["front"],sub);p(x["back"])
    p("Practice quiz",heading)
    for i,q in enumerate(kit["quiz"],1):
        start = len(story)
        p(f'{i}. {q["question"]}',sub)
        for letter,option in zip("ABCD",q["options"]): p(f"{letter}. {option}")
        story[start:] = [KeepTogether(story[start:])]
    p("Exam practice and model answers",heading)
    for x in kit["exam"]:
        tier = str(x["tier"])+" marks" if settings["labels"]=="marks" else {2:"Very short",5:"Short answer",10:"Long answer"}[x["tier"]]
        p(f'{tier} • {x["question"]}',sub);p(x["answer"])
    story.append(PageBreak())
    p("Last-minute revision sheet",heading)
    p("Definitions",sub)
    for x in kit["definitions"][:5]: p(f'{x["term"]}: {x["meaning"]}')
    for key,label in [("topics","Most important topics"),("points","Key points"),("formulas","Formulas and relationships"),("remember","Things to remember"),("questions","Potential exam questions")]:
        if kit["sheet"][key]:
            p(label,sub)
            for x in kit["sheet"][key]: p("• "+x)
    story.append(Spacer(1,8*mm))
    def footer(canvas,doc):
        w,h = doc.pagesize
        canvas.setStrokeColor(colors.HexColor("#d4e2db")); canvas.line(17*mm,13*mm,w-17*mm,13*mm)
        canvas.setFillColor(colors.HexColor(TEAL));canvas.setFont(font,8)
        canvas.drawString(17*mm,8*mm,"REVISION KIT")
        canvas.drawRightString(w-17*mm,8*mm,str(doc.page))
    doc=SimpleDocTemplate(buffer,leftMargin=17*mm,rightMargin=17*mm,topMargin=16*mm,bottomMargin=19*mm,title=title,author="Revision Kit")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buffer.getvalue()
