"""Builds the downloadable project brief PDF with ReportLab."""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (ListFlowable, ListItem, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

INK = colors.HexColor("#14213D")
GREEN = colors.HexColor("#1F8F68")
AMBER = colors.HexColor("#B97A10")
RED = colors.HexColor("#C4344D")
MUTED = colors.HexColor("#5B6577")
LINE = colors.HexColor("#D9DEE7")


def _p(text, style):
    return Paragraph(escape(text or ""), style)


def build_pdf(analysis):
    result, checked = analysis["result"], set(analysis.get("checked", []))
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"{result['project_title']} - Project Brief")
    base = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=base["BodyText"], fontSize=10, leading=14, textColor=INK)
    small = ParagraphStyle("small", parent=body, fontSize=9, leading=12, textColor=MUTED)
    title = ParagraphStyle("title", parent=base["Title"], fontSize=22, leading=26, alignment=0, textColor=INK)
    h2 = ParagraphStyle("h2", parent=base["Heading2"], fontSize=13, leading=16, textColor=INK,
                        spaceBefore=14, spaceAfter=6)
    kicker = ParagraphStyle("kicker", parent=small, textColor=GREEN)

    s = []
    s.append(_p("BriefReady AI - Project brief", kicker))
    s.append(_p(result["project_title"], title))
    s.append(_p(result["summary"], body))
    s.append(Spacer(1, 6))

    intel = result["intelligence"]
    stats = Table([[
        _p(f"Clarity score\n{result['clarity_score']}/100", body),
        _p(f"Complexity\n{intel['complexity']} ({intel['complexity_score']}/10)", body),
        _p(f"Estimated effort\n{intel['estimated_effort']}", body),
    ]], colWidths=[55 * mm, 55 * mm, 64 * mm])
    stats.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.6, LINE),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    s.append(stats)

    def bullets(items):
        return ListFlowable([ListItem(i, leftIndent=12) for i in items], bulletType="bullet",
                            bulletFontSize=7, leftIndent=12)

    s.append(_p("Confirmed requirements", h2))
    if result["confirmed"]:
        s.append(bullets([Paragraph(f"<b>{escape(c['requirement'])}</b>"
                                    + (f"<br/><font color='#5B6577' size=9>{escape(c['evidence'])}</font>" if c['evidence'] else ""),
                                    body) for c in result["confirmed"]]))
    else:
        s.append(_p("Nothing was clearly confirmed.", small))

    s.append(_p("Unclear requirements", h2))
    if result["unclear"]:
        s.append(bullets([Paragraph(f"<b>{escape(u['statement'])}</b><br/>{escape(u['why_unclear'])}"
                                    f"<br/><font color='#B97A10' size=9>To clarify: {escape(u['clarification'])}</font>", body)
                          for u in result["unclear"]]))
    else:
        s.append(_p("No unclear statements found.", small))

    s.append(_p("Missing decisions", h2))
    if result["missing"]:
        rows = [[_p("Decision", small), _p("Category", small), _p("Priority", small), _p("Why it matters", small)]]
        for m in result["missing"]:
            rows.append([_p(m["decision"], body), _p(m["category"], small), _p(m["priority"], small),
                         _p(m["why_it_matters"], small)])
        t = Table(rows, colWidths=[48 * mm, 25 * mm, 18 * mm, 83 * mm], repeatRows=1)
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F3F7"))]))
        s.append(t)
    else:
        s.append(_p("No missing decisions found.", small))

    s.append(_p("Questions to ask the client", h2))
    s.append(ListFlowable([ListItem(Paragraph(f"{escape(q['question'])}<br/><font color='#5B6577' size=9>"
                                              f"{escape(q['why'])}</font>", body), leftIndent=14)
                           for q in result["questions"]], bulletType="1", leftIndent=14))

    s.append(_p("Deliverables", h2))
    done = len(checked)
    s.append(_p(f"{done} of {len(result['deliverables'])} complete", small))
    for phase in ["Discovery", "Design", "Development", "Testing", "Launch"]:
        items = [(i, d) for i, d in enumerate(result["deliverables"]) if d["phase"] == phase]
        if items:
            s.append(Spacer(1, 4))
            s.append(_p(phase, ParagraphStyle("ph", parent=body, fontName="Helvetica-Bold")))
            for i, d in items:
                mark = "[x]" if i in checked else "[ ]"
                s.append(_p(f"{mark}  {d['task']}", body))
    other = [d for d in result["deliverables"] if d["phase"] not in
             ("Discovery", "Design", "Development", "Testing", "Launch")]
    for d in other:
        s.append(_p(f"[ ]  {d['task']}", body))

    s.append(_p("Assumptions to confirm", h2))
    s.append(bullets([_p(a, body) for a in result["assumptions"]]) if result["assumptions"]
             else _p("None listed.", small))

    s.append(_p("Project intelligence", h2))
    if intel["risks"]:
        rows = [[_p("Risk", small), _p("Severity", small), _p("Mitigation", small)]]
        for r in intel["risks"]:
            rows.append([_p(r["risk"], body), _p(r["severity"], small), _p(r["mitigation"], small)])
        t = Table(rows, colWidths=[70 * mm, 20 * mm, 84 * mm], repeatRows=1)
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F3F7"))]))
        s.append(t)
    if intel["observations"]:
        s.append(Spacer(1, 6))
        s.append(bullets([_p(o, body) for o in intel["observations"]]))

    s.append(Spacer(1, 14))
    s.append(_p("Generated by BriefReady AI", small))

    doc.build(s)
    buf.seek(0)
    return buf
