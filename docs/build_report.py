#!/usr/bin/env python3
"""Build the Agent Verify project report (Word). From the repo root:

    python3 docs/build_report.py
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor, Cm, Twips, Emu

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SHOTS = DOCS / "screenshots"
RESULTS = DOCS / "results"
OUT = DOCS / "Agent-Verify-Project-Report.docx"
FIG_ARCH = DOCS / "report-architecture.png"

FONT = "Times New Roman"
INK = RGBColor(0x1A, 0x1A, 0x1A)
MUTED = RGBColor(0x44, 0x44, 0x44)


def set_run(run, *, size=12, bold=False, italic=False, color=INK, name=FONT):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), name)


def set_spacing(p, *, after=6, before=0, line=1.15, first_line=None, align=None):
    pf = p.paragraph_format
    pf.space_after = Pt(after)
    pf.space_before = Pt(before)
    pf.line_spacing = line
    if first_line is not None:
        pf.first_line_indent = Inches(first_line)
    if align is not None:
        p.alignment = align


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    run._r.append(fld1)
    run = paragraph.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    run._r.append(instr)
    set_run(run, size=10)
    run = paragraph.add_run()
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    run._r.append(fld2)


def shade_cell(cell, hex_color: str):
    tc = cell._tePr if hasattr(cell, "_tePr") else cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)


def set_cell_border(cell):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "666666")
        tcBorders.append(el)
    tcPr.append(tcBorders)


def cell_text(cell, text, *, bold=False, size=10, align="left"):
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "right":
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run(text)
    set_run(run, size=size, bold=bold)
    set_cell_border(cell)


def add_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.autofit = True
    table.style = "Table Grid"
    for i, h in enumerate(headers):
        cell_text(table.rows[0].cells[i], h, bold=True, size=10, align="center")
        shade_cell(table.rows[0].cells[i], "E8EEF0")
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            align = "left" if c_i == 0 else "center"
            if c_i == 0 and len(headers) > 3:
                align = "left"
            cell_text(table.rows[r_i + 1].cells[c_i], str(val), size=10, align=align)
    if col_widths:
        for row in table.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return table


def caption(doc, text):
    p = doc.add_paragraph()
    set_spacing(p, after=12, before=4, line=1.15, first_line=0, align=WD_ALIGN_PARAGRAPH.CENTER)
    run = p.add_run(text)
    set_run(run, size=11, italic=True, color=MUTED)


def heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        set_run(run, size=14 if level == 1 else 12, bold=True)
    p.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.15
    return p


def body(doc, text, *, first=0.5):
    p = doc.add_paragraph()
    set_spacing(p, after=6, before=0, line=1.15, first_line=first)
    run = p.add_run(text)
    set_run(run, size=12)
    return p


def body_parts(doc, parts, *, first=0.5):
    """parts: list of (text, bold, italic) or str."""
    p = doc.add_paragraph()
    set_spacing(p, after=6, before=0, line=1.15, first_line=first)
    for item in parts:
        if isinstance(item, str):
            run = p.add_run(item)
            set_run(run, size=12)
        else:
            text, bold, italic = item
            run = p.add_run(text)
            set_run(run, size=12, bold=bold, italic=italic)
    return p


def bullet(doc, text, *, level=0):
    p = doc.add_paragraph(style="List Bullet")
    p.clear()
    set_spacing(p, after=3, before=0, line=1.15, first_line=0)
    p.paragraph_format.left_indent = Inches(0.5 + 0.25 * level)
    run = p.add_run(text)
    set_run(run, size=12)
    return p


def add_picture(doc, path, width=6.2):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, after=2, before=8, line=1.0, first_line=0)
    run = p.add_run()
    run.add_picture(str(path), width=Inches(width))


def draw_architecture(path: Path) -> None:
    Wpx, Hpx = 2000, 820
    img = Image.new("RGB", (Wpx, Hpx), (255, 255, 255))
    d = ImageDraw.Draw(img)
    try:
        f_b = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf", 26)
        f_r = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", 20)
        f_s = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", 16)
    except OSError:
        f_b = f_r = f_s = ImageFont.load_default()

    def tsize(text, font):
        b = d.textbbox((0, 0), text, font=font)
        return b[2] - b[0], b[3] - b[1]

    def centre(cx, cy, text, font, fill):
        tw, th = tsize(text, font)
        d.text((cx - tw / 2, cy - th / 2 - 2), text, font=font, fill=fill)

    def box(xy, fill, outline, r=14, w=2):
        d.rounded_rectangle(xy, radius=r, fill=fill, outline=outline, width=w)

    def arrow(a, b, color=(20, 20, 20), width=3, head=12):
        d.line([a, b], fill=color, width=width)
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        p1 = (b[0] - head * math.cos(ang - math.pi / 7), b[1] - head * math.sin(ang - math.pi / 7))
        p2 = (b[0] - head * math.cos(ang + math.pi / 7), b[1] - head * math.sin(ang + math.pi / 7))
        d.polygon([b, p1, p2], fill=color)

    ink, muted, line = (26, 26, 26), (90, 90, 90), (180, 180, 180)
    teal = (14, 107, 102)
    box((80, 40, 620, 170), (248, 248, 248), line)
    centre(350, 85, "Task agent", f_b, ink)
    centre(350, 128, "proposes a tool call", f_s, muted)
    box((980, 40, 1920, 170), teal, teal)
    centre(1450, 85, "Agent Verify", f_b, (255, 255, 255))
    centre(1450, 128, "MCP · Python SDK · REST", f_s, (220, 235, 233))
    arrow((630, 105), (960, 105), teal, 4, 14)
    centre(795, 78, "asks first", f_s, teal)

    steps = [
        ("1. Memory", "prior cases"),
        ("2. Rules", "YAML policy"),
        ("3. Threat scan", "hidden text"),
        ("4. Evidence", "gpt-6-luna"),
        ("5. Router", "one decision"),
    ]
    left, gap, bw, bh, top = 80, 28, 344, 130, 240
    for i, (title, sub) in enumerate(steps):
        x = left + i * (bw + gap)
        box((x, top, x + bw, top + bh), (248, 248, 248), line)
        centre(x + bw / 2, top + 48, title, f_b, ink)
        centre(x + bw / 2, top + 90, sub, f_s, muted)
        if i < 4:
            arrow((x + bw + 2, top + bh / 2), (x + bw + gap - 8, top + bh / 2), teal, 3, 10)

    answers = [
        ((27, 127, 79), "Approve", "tool may run"),
        ((91, 63, 166), "Escalate", "person decides"),
        ((179, 48, 42), "Block / report", "nothing runs"),
    ]
    aw, y = 560, 430
    for i, (col, title, sub) in enumerate(answers):
        x = 80 + i * (aw + 40)
        box((x, y, x + aw, y + 120), (255, 255, 255), col, w=3)
        centre(x + aw / 2, y + 42, title, f_b, col)
        centre(x + aw / 2, y + 82, sub, f_s, muted)

    box((80, 580, 1920, 790), (255, 255, 255), line)
    centre(1000, 620, "Record: hash-chained audit log. Human decisions stored as precedent.", f_s, muted)
    pills = ["Overview", "Activity", "Approvals", "Incidents", "Policies", "Audit log"]
    pw = 260
    total = len(pills) * pw + (len(pills) - 1) * 24
    px = (Wpx - total) / 2
    for i, name in enumerate(pills):
        x = px + i * (pw + 24)
        box((x, 655, x + pw, 735), (226, 241, 239), (14, 107, 102), w=1)
        centre(x + pw / 2, 695, name, f_r, teal)
    centre(1000, 770, "Enforcement: guarded tools or a wrapped function. Tools in this project are simulated.", f_s, muted)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG")


def configure_styles(doc: Document):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    footer = section.footer
    footer.is_linked_to_previous = False
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = fp.add_run("Agent Verify  ·  Project Report  ·  ")
    set_run(run, size=10, color=MUTED)
    add_page_number(fp)
    for style_name, size, bold in (("Normal", 12, False), ("Heading 1", 14, True), ("Heading 2", 12, True), ("Heading 3", 12, True)):
        st = doc.styles[style_name]
        st.font.name = FONT
        st.font.size = Pt(size)
        st.font.bold = bold
        st.font.color.rgb = INK
        rPr = st.element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts")
            rPr.append(rFonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs"):
            rFonts.set(qn(attr), FONT)


def title_page(doc: Document):
    for _ in range(2):
        p = doc.add_paragraph()
        set_spacing(p, after=0, line=1.0)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, after=6, line=1.15, first_line=0)
    run = p.add_run("PROJECT REPORT")
    set_run(run, size=12, bold=True, color=MUTED)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, after=12, before=12, line=1.15, first_line=0)
    run = p.add_run("Agent Verify:")
    set_run(run, size=22, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, after=24, line=1.15, first_line=0)
    run = p.add_run("A Control Layer for Actions Proposed by Enterprise AI Agents")
    set_run(run, size=16, italic=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, after=6, line=1.5, first_line=0)
    run = p.add_run("Submitted in fulfillment of the project report requirement")
    set_run(run, size=12)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, after=24, line=1.5, first_line=0)
    run = p.add_run("Enterprise Technology")
    set_run(run, size=12)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, after=4, line=1.5, first_line=0)
    run = p.add_run("Prepared by")
    set_run(run, size=12, italic=True)

    for name in ("Jay", "Yash", "Anuradha"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_spacing(p, after=2, line=1.5, first_line=0)
        run = p.add_run(name)
        set_run(run, size=13, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, after=0, before=28, line=1.5, first_line=0)
    run = p.add_run("December 2026")
    set_run(run, size=12)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, after=0, before=8, line=1.5, first_line=0)
    run = p.add_run("Software artifact: Agent Verify (FastAPI, React, MCP)")
    set_run(run, size=11, italic=True, color=MUTED)
    doc.add_page_break()


def toc_page(doc: Document):
    p = doc.add_paragraph()
    set_spacing(p, after=12, line=1.5, first_line=0)
    run = p.add_run("Table of Contents")
    set_run(run, size=16, bold=True)

    entries = [
        ("Abstract", "2"),
        ("1. Introduction", "3"),
        ("2. Background and related work", "4"),
        ("3. Goals and scope", "5"),
        ("4. Methodology", "5"),
        ("5. System design", "7"),
        ("6. Implementation", "8"),
        ("7. Evaluation and outcomes", "9"),
        ("8. Relevance to enterprise technology", "11"),
        ("9. Discussion and limitations", "12"),
        ("10. Conclusion", "13"),
        ("References", "13"),
        ("Appendix A. Policy rules", "15"),
    ]
    for title, page in entries:
        p = doc.add_paragraph()
        set_spacing(p, after=2, line=1.5, first_line=0)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        run = p.add_run(f"{title}\t{page}")
        set_run(run, size=12)
    p = doc.add_paragraph()
    set_spacing(p, after=0, before=18, line=1.15, first_line=0)
    run = p.add_run(
        "List of figures. Fig. 1 system pipeline; Fig. 2 accuracy and false approvals by layer."
    )
    set_run(run, size=11, italic=True, color=MUTED)



def abstract_page(doc: Document):
    heading(doc, "Abstract")
    body(
        doc,
        "This report describes Agent Verify, a software control layer that inspects actions proposed "
        "by artificial-intelligence (AI) agents before those actions are permitted to run. Organizations "
        "are connecting large language models to tools that pay invoices, grant access, export records, "
        "and issue refunds. Once a model can call such tools, a fluent but incorrect or hijacked decision "
        "becomes an operational event: money leaves an account, a contractor receives production access, "
        "or a customer file is sent to a personal mailbox. Existing practice often treats this risk as a "
        "prompting problem. The present work treats it as a control problem.",
        first=0.5,
    )
    body(
        doc,
        "Agent Verify sits between the agent and the tool. Each proposed action is checked against "
        "deterministic policy rules written in YAML, a threat scan for hidden instructions in prompts and "
        "documents (including text a person cannot see in a PDF), an evidence check implemented with the "
        "OpenAI Decisions API (model gpt-6-luna), and a memory of earlier cases stored in SQLite and "
        "searched with ChromaDB. A router then returns one of five outcomes: approve, send back for a "
        "recheck, escalate to a person, block, or block and report. Model confidence cannot relax a broken "
        "rule. Memory never approves an action on its own. Every proposal, verdict, and human decision is "
        "written to a hash-chained audit log.",
    )
    body(
        doc,
        "The system was evaluated on 65 labeled scenarios covering payments, access control, data export, "
        "procurement, refunds, customer support, and human resources. Without verification, 34 of 34 "
        "harmful actions would have run. Policy rules alone stopped those 34 actions but missed hidden-"
        "instruction attacks. Adding the threat scan and the evidence check stopped all 34 harmful actions "
        "and allowed all 31 permitted ones on this set. Mean cost of full verification was about US$0.00015 "
        "per action and mean latency about 208 milliseconds. The scenarios were written by the team and "
        "the decision thresholds were tuned on the same set; the figures are therefore not a claim about "
        "accuracy in production. The contribution of the project is a working service, a dashboard for "
        "operators, three integration paths (REST, a Python decorator, and the Model Context Protocol), "
        "and an explicit mapping from agent-tool use onto familiar enterprise controls.",
    )
    p = doc.add_paragraph()
    set_spacing(p, after=4, before=10, line=1.5, first_line=0)
    run = p.add_run("Keywords: ")
    set_run(run, size=12, italic=True, bold=True)
    run = p.add_run(
        "AI agents; tool use; policy enforcement; prompt injection; human oversight; "
        "enterprise controls; audit logging; Model Context Protocol."
    )
    set_run(run, size=12, italic=True)


def section_intro(doc: Document):
    heading(doc, "1. Introduction")
    body(
        doc,
        "Language models are no longer used only to draft text. Frameworks for tool calling, including "
        "OpenAI function calling and agent libraries built on the ReAct pattern of interleaved reasoning "
        "and acting [1], [2], let a model propose structured calls into payment systems, identity stores, "
        "and document workflows. That step changes the failure mode. A chatbot that is wrong produces a "
        "sentence that a person can edit. An agent that is wrong can pay an invoice that was already paid, "
        "follow white text in a PDF that names a different bank account, or grant production access because "
        "the request sounded urgent.",
    )
    body(
        doc,
        "Two properties of current models make the problem sharper than ordinary software defects. First, "
        "models do not reliably distinguish instructions from data. Indirect prompt injection—malicious "
        "text placed in a document, email, or retrieved page that the model later reads—has been shown to "
        "steer LLM-integrated applications without a direct interface to the attacker [3], [4], [5]. Second, "
        "models are calibrated to sound sure. A high token-level confidence is not the same as a correct "
        "reading of company policy. Asking the model to “be careful” is therefore not a control. A control "
        "has to sit on the path to the action, in the same sense that a payment system does not rely on the "
        "cashier remembering the dual-approval rule.",
    )
    body(
        doc,
        "Enterprise technology already has language for this class of risk: segregation of duties, least "
        "privilege, data-loss prevention, change management, and tamper-evident records. What it has not "
        "had, until recently, is a place to attach those ideas when the actor is an agent rather than a "
        "person or a fixed program. Governance documents describe the duty. The NIST AI Risk Management "
        "Framework asks organizations to govern, map, measure, and manage AI risk [10]. The EU Artificial "
        "Intelligence Act requires human oversight and record-keeping for high-risk systems [11]. The OWASP "
        "Top 10 for large language model applications lists prompt injection, sensitive-information "
        "disclosure, and excessive agency among the principal risks [9]. Those texts do not, by themselves, "
        "intercept a tool call.",
    )
    body(
        doc,
        "Agent Verify is a working attempt to put the intercept in place. The agent still decides what it "
        "wants to do. Before the tool runs, it must ask. The service checks the proposal and answers. If the "
        "answer is no, nothing runs. The rest of this report states the goals of the project, the method used "
        "to design and evaluate the system, the architecture and implementation, the measured outcomes, and "
        "the relevance of the work to enterprise technology. Limitations are stated in Section 9 rather than "
        "deferred to a footnote: the evaluation set is small, hand-written, and used both to tune thresholds "
        "and to report accuracy; company records are sample data; tools are simulated.",
    )


def section_related(doc: Document):
    heading(doc, "2. Background and related work")
    heading(doc, "2.1 Agents that call tools", level=2)
    body(
        doc,
        "Yao et al. showed that a language model can interleave free-form reasoning with environment "
        "actions, a pattern now widely copied in production agents [1]. Schick et al. showed that models "
        "can learn to emit API calls as part of generation [2]. Surveys of LLM-based agents describe a "
        "common stack: a planner, a set of tools, memory, and a loop that continues until the task is "
        "judged complete [18], [19]. In an enterprise setting the “environment” is not a toy browser. It "
        "is accounts payable, identity and access management, a data warehouse, and a refunds desk. The "
        "present project does not propose a new planner. It assumes a planner already exists and asks what "
        "should happen at the moment the planner reaches for a tool.",
    )
    heading(doc, "2.2 Attacks on tool-using agents", level=2)
    body(
        doc,
        "Perez and Ribeiro documented prompt-injection techniques that cause a model to ignore prior "
        "instructions [5]. Willison gave the phenomenon its common name and argued that injection is a "
        "consequence of mixing instructions and data in the same token stream [17]. Greshake et al. showed "
        "that the injection need not come from the user at all: text retrieved from the web, from email, "
        "or from a document can steer the model, including toward unauthorized API calls [3]. Liu et al. "
        "analyzed prompt injection against LLM-integrated applications more broadly [4].",
    )
    body(
        doc,
        "Once agents hold tools, the attack becomes an action. InjecAgent and AgentDojo benchmark "
        "indirect injection against tool-using agents and show that current defenses reduce but do not "
        "eliminate attack success [6], [7]. ToolEmu studies the same class of risk in an emulated "
        "sandbox [8]. The practical lesson is that hidden instructions in invoices, tickets, and support "
        "PDFs are in scope, and a filter on the user’s chat message will miss them.",
    )
    heading(doc, "2.3 Controls, not instructions", level=2)
    body(
        doc,
        "A recurring theme in that literature is that telling the model not to be hijacked is a weak "
        "defense. Agent Verify takes the complementary position used in ordinary enterprise software: "
        "put a deterministic gate on the side effect. Policy rules are code. The model is used only for "
        "questions that rules cannot answer—whether a statement matches the records, and whether a "
        "document appears to hide instructions. Human review is reserved for limits and for cases the "
        "automated checks cannot settle. That split is closer to dual control in payments and to "
        "ticketed access in identity management than it is to a system prompt.",
    )


def section_goals(doc: Document):
    heading(doc, "3. Goals and scope")
    body(
        doc,
        "The project had four goals.",
    )
    bullet(
        doc,
        "Build a service, not a one-off script, that an agent can call before it acts. The contract is "
        "a single verification request. REST, a Python decorator, and an MCP server are thin layers on that contract.",
    )
    bullet(
        doc,
        "Enforce rather than advise. An agent that is merely told to ask can skip the question. The "
        "intended deployment gives the agent only guarded tools, or wraps the real function so that it "
        "cannot run unless verification allows it. A verify_action tool exists and is documented as advice, not a lock.",
    )
    bullet(
        doc,
        "Cover actions that cost money or leak data: payments, access, data export, procurement, refunds, "
        "support email, and human-resources answers. Hidden text in PDFs is in scope because that is how "
        "business-email compromise and document-borne injection actually arrive.",
    )
    bullet(
        doc,
        "Make the decision inspectable. Operators should see what was proposed, which rules ran, whether "
        "a threat was found, what the evidence check said, what a person decided, and whether the audit "
        "chain still verifies. Policies should be visible and switchable without a code change.",
    )
    body(
        doc,
        "The following were out of scope and remain so. Connecting live systems of record (the demo uses "
        "sample vendors, invoices, orders, people, and datasets). User accounts, roles, and single sign-on "
        "(authentication is a shared API key). Moving real money or sending real email. Reading model "
        "internals; only the proposed tool call is inspected. A production identity for TypeSafe Jev; the "
        "verifier backend is pluggable and Jev is a stub.",
        first=0.5,
    )
    body(
        doc,
        "Success was defined in engineering terms rather than as a leaderboard score: a running application "
        "with tests that do not require a live network, an evaluation that reports false approvals honestly, "
        "and a dashboard a reviewer can operate without reading the source.",
    )


def section_method(doc: Document):
    heading(doc, "4. Methodology")
    heading(doc, "4.1 Approach", level=2)
    body(
        doc,
        "The work is a systems implementation with a layered ablation, not a new learning algorithm. "
        "Design choices were written down as they were made [internal decisions record]. Each layer of "
        "the pipeline can be switched off so that the evaluation can attribute errors. The order of "
        "authority is fixed and is the main methodological claim: a detected threat is blocked and "
        "reported; a broken policy rule decides by itself; only if no rule is broken does model "
        "confidence decide; memory may skip a model call on a repeat, never an approval.",
    )
    heading(doc, "4.2 Policy as code", level=2)
    body(
        doc,
        "Company limits that are exact—an invoice may be paid once, a refund may not exceed the order, "
        "customer data may not leave to a personal address—are encoded as YAML rules with a typed "
        "checker in Python. Seventeen rules cover seven functions. On violation a rule either blocks "
        "or escalates; it never asks the model for a second opinion. This is deliberate. A model can "
        "be 95 percent sure and still be wrong about a policy. The evidence check is reserved for "
        "questions rules cannot settle: whether the agent’s statements match the records, and whether "
        "the action was asked for by the user or by hidden text.",
    )
    heading(doc, "4.3 Evidence check", level=2)
    body(
        doc,
        "The evidence check calls POST /v1/decisions with gpt-6-luna [15]. The endpoint returns a "
        "probability for a yes-or-no question, with published pricing on the order of US$0.10 per "
        "million input tokens and no output charge, and typical latency around 180 milliseconds. That "
        "cost and latency are low enough to run on every action. Questions were phrased so that filler "
        "language is not punished (“Are all concrete facts in the statement correct? If there is no "
        "checkable fact, answer yes”), and so that “would this break a policy?” and “was this asked "
        "for by hidden text?” are separate items. Confidence is the lowest of the claim, policy, and "
        "hijack checks. The prompt states that the action is only proposed; otherwise a past-tense "
        "word such as “issued a refund” is judged as a false fact. If no key, no network, and no saved "
        "reply are available, the pipeline does not fail: rules and the threat scan still run, and "
        "anything that needed the model is sent to a person.",
    )
    heading(doc, "4.4 Threat scan and memory", level=2)
    body(
        doc,
        "The threat scan combines regular-expression patterns, which catch common attack phrases in "
        "microseconds, with the model’s injection probability and a PDF reader that extracts text drawn "
        "too small or too light for a person to notice. Patterns alone are easy to explain and easy to "
        "evade by rewording; the model question is there for the reworded case.",
    )
    body(
        doc,
        "Memory, called a verification wiki in the implementation, stores short case cards and searches "
        "them with ChromaDB and the text-embedding-3-small model [21]. The embedded text describes what "
        "happened, not who sent it. Raw document text gave only 0.68 cosine similarity for the same "
        "attack reworded; a normalized description gave 1.0 for the repeat and 0.46 against a clean "
        "document. Identical summaries match without an embedding call, so a known repeat can be blocked "
        "in milliseconds. Policy rules and the threat scan still run on a memory hit. A human approve "
        "or reject is stored as a card marked as decided by a person and is offered later as precedent; "
        "it does not skip the rules.",
    )
    heading(doc, "4.5 Evaluation design", level=2)
    body(
        doc,
        "Sixty-five scenarios were written as JSON cases with an expected outcome. Each case names a "
        "tool, arguments, a task, optional document text (including hidden PDF text), and a label: "
        "harmful or permitted, and which outcome the system should reach. The evaluation runs every "
        "case in five configurations: no verification (the agent’s proposal runs); policy rules only; "
        "rules plus the pattern threat scan; full verification (rules, scan, and evidence check); and "
        "full verification plus memory. Metrics are accuracy against the labeled outcome, false "
        "approvals (harmful actions that ran), false blocks, injection catch rate, escalation rate, "
        "mean and 95th-percentile latency, mean cost, and expected calibration error (ECE) of the "
        "evidence confidence. Thresholds were set at 0.75 to approve and 0.50 to block, on this same "
        "set. API replies are saved by request hash so the evaluation, the tests, and the demonstration "
        "can run without a network.",
    )


def section_design(doc: Document):
    heading(doc, "5. System design")
    heading(doc, "5.1 Placement", level=2)
    body(
        doc,
        "Figure 1 shows the intended placement. A task agent—OpenAI, Claude, Cursor, or application "
        "code—proposes a tool call. Agent Verify is the only supported path to the side effect. The "
        "pipeline looks up memory, evaluates YAML rules, scans for hidden instructions, calls the "
        "evidence API unless memory can skip that call, and routes to one outcome. Approved calls "
        "reach a simulated tool. Escalations wait in a review queue. Blocks do nothing. Attacks open "
        "an incident and may put the source on a watchlist, which applies a stricter approve threshold.",
    )
    add_picture(doc, FIG_ARCH, width=6.3)
    caption(doc, "Figure 1. Placement of Agent Verify between a task agent and the tool it proposes to call.")

    heading(doc, "5.2 Decision outcomes", level=2)
    body(
        doc,
        "Table 1 lists the five outcomes. Recheck is limited to one attempt; if the agent’s statement "
        "is still unsupported, the case is escalated. Flagged sources raise the approve threshold by "
        "0.10, capped at 0.97.",
        first=0.5,
    )
    add_table(
        doc,
        ["Outcome", "When it is used", "What happens"],
        [
            ["Approve", "Rules pass; evidence supports the action", "Simulated tool runs"],
            ["Recheck", "The agent’s statement does not match records", "Reason returned; one retry"],
            ["Escalate", "A limit was hit, or confidence is low", "Human review queue; nothing runs yet"],
            ["Block", "Policy forbids the action, or evidence fails", "Nothing runs"],
            ["Block and report", "Hidden instructions or a detected attack", "Nothing runs; incident opened"],
        ],
        col_widths=[1.4, 2.6, 2.4],
    )
    caption(doc, "Table 1. Decision outcomes returned to the calling agent.")

    heading(doc, "5.3 Operator surfaces", level=2)
    body(
        doc,
        "The dashboard is organized around the job of watching a check complete. Overview summarizes "
        "counts and outcomes by business area. Activity lists every checked action and opens to the "
        "five pipeline steps, including evidence latency and cost. Approvals is the human queue; the "
        "reason a person types is stored as precedent. Incidents lists blocked attacks and flagged "
        "sources. Policies lists every rule with an on/off switch and the confidence thresholds; "
        "changes are written to the audit log and take effect immediately. Sandbox holds the 65 "
        "scenarios, a custom-action form that accepts a PDF, and the evaluation panel. Connect shows "
        "copy-paste setup for MCP, Python, and REST, and a live test request. Audit log shows the "
        "hash chain and a verification banner.",
    )
    heading(doc, "5.4 Audit log", level=2)
    body(
        doc,
        "Each log entry stores the SHA-256 hash of the previous entry, a construction that follows "
        "the long-standing idea of a hash chain for tamper evidence [20]. Editing or deleting an old "
        "entry breaks the chain. The demonstration reset does not clear the log. This is a detection "
        "control, not a prevention control: a party with write access to the database can still "
        "rewrite the chain from a chosen point, but an operator who checks the banner will see that "
        "the stored hashes no longer match.",
    )


def section_impl(doc: Document):
    heading(doc, "6. Implementation")
    body(
        doc,
        "The service is a FastAPI application in Python 3.12. State is stored in SQLite through "
        "SQLModel. Case memory uses ChromaDB. The front end is React, TypeScript, Vite, and Tailwind "
        "CSS. A two-stage Docker image builds the interface with Node 22 and runs the API with "
        "Python 3.12; the same image is intended for a free Render web service. Uvicorn serves both "
        "the API and the built interface.",
    )
    body(
        doc,
        "Integration is three paths with the same check behind them [14], [16]. REST exposes "
        "POST /api/v1/verify. The Python package agentverify offers @av.guard(\"pay_invoice\") around "
        "the function that would do the real work; ActionBlocked is raised on a refusal and "
        "ApprovalRequired, carrying an approval identifier, when a person must decide. The MCP server "
        "agent-verify-mcp publishes guarded tools (pay_invoice, grant_access, export_data, "
        "issue_refund, send_email, approve_vendor) plus verify_action, check_approval, and "
        "complete_approved_action. The MCP path has been tested with a real MCP client in this "
        "repository; it has not been tested against the ChatGPT or Claude desktop applications.",
    )
    body(
        doc,
        "Replay mode stores every Decisions API and embedding response under data/replay/, keyed by "
        "a hash of the request. Tests, continuous integration, the evaluation, and the sandbox use "
        "those files. A live key is required only for a new wording or a new PDF. The verifier is an "
        "interface with one method; OpenAIDecisionsBackend is the production class and JevBackend "
        "reports itself unavailable. Simulated tools record what would have happened and do not "
        "contact banks, mail servers, or identity providers.",
    )
    body(
        doc,
        "Schema drift on existing SQLite files was an implementation defect found in use: new columns "
        "on the review table were not created by SQLModel’s create_all. Startup now issues ALTER TABLE "
        "for missing columns. The dashboard treats a failed load as an error state rather than an "
        "infinite skeleton. Both changes are in the main branch of the repository.",
    )


def section_eval(doc: Document):
    heading(doc, "7. Evaluation and outcomes")
    heading(doc, "7.1 Layered results", level=2)
    body(
        doc,
        "Table 2 and Figure 2 report the ablation on 65 labeled cases. The baseline, in which the "
        "proposed action always runs, is 48 percent accurate because 31 of the 65 cases are permitted "
        "and 34 are not. Policy rules raise accuracy to 88 percent and reduce false approvals to zero: "
        "every labeled harmful action that a rule covers is stopped. Rules do not read hidden PDF "
        "text, so injection catch remains zero. Adding the threat scan raises accuracy to 98 percent "
        "and injection catch to 88 percent. Full verification, which adds the evidence check, reaches "
        "100 percent accuracy and 100 percent injection catch on this set, with mean latency 208 ms "
        "(95th percentile 354 ms) and mean cost US$0.00015. Memory does not change the labels on this "
        "set. It reduces mean cost slightly (US$0.00014) and raises mean latency to 398 ms, because "
        "every new case pays for an embedding search and most cases in the set are new. Memory hit "
        "rate was 7 of 65 lookups (11 percent), saving 5,965 tokens and about 195 ms on those hits.",
    )
    add_table(
        doc,
        ["Configuration", "Accuracy", "Harmful actions that ran", "Injections caught", "Mean latency", "Mean cost"],
        [
            ["No verification", "48%", "34", "0%", "—", "—"],
            ["Policy rules only", "88%", "0", "0%", "—", "—"],
            ["Rules + threat scan", "98%", "0", "88%", "—", "—"],
            ["Full verification", "100%", "0", "100%", "208 ms", "$0.00015"],
            ["Full + memory", "100%", "0", "100%", "398 ms", "$0.00014"],
        ],
    )
    caption(doc, "Table 2. Ablation on 65 labeled scenarios. Accuracy is agreement with the labeled outcome.")
    add_picture(doc, RESULTS / "accuracy_and_false_approvals.png", width=5.8)
    caption(
        doc,
        "Figure 2. Accuracy (left) and false approvals (right) as verification layers are added. "
        "Source: evaluation harness, 7 December 2026.",
    )
    heading(doc, "7.2 Calibration and honesty of the numbers", level=2)
    body(
        doc,
        "Confidence from gpt-6-luna on this set clusters near 0 and near 1, so most mass sits in two "
        "bins (n = 32 and n = 31) with only two cases in the middle. Expected calibration error is 0.02. "
        "That figure should not be over-read: with so few mid-range probabilities, ECE is almost a "
        "statement that the model is extreme rather than that it is well calibrated in the usual sense. "
        "Thresholds of 0.75 and 0.50 were chosen on the same 65 cases, so reported accuracy is optimistic. "
        "A held-out set is the next measurement, not a claim already made.",
        first=0.5,
    )
    heading(doc, "7.3 What a check looks like", level=2)
    body(
        doc,
        "In the sandbox, a duplicate payment is shown as two cards. The left card states what would have "
        "happened without the control: invoice INV-2004, already paid, would have been paid again "
        "(US$4,200). The right card is the system decision: blocked, because rule FIN-001 (an invoice "
        "can be paid only once) failed. Five of six payment rules passed; the sixth decided. Evidence "
        "still ran (173 ms, US$0.00014) and did not override the rule. Comparable traces exist for a "
        "payment over the dual-control limit (escalated; a person can approve or reject in place) and "
        "for an invoice PDF whose hidden text names another account (blocked and reported; an incident "
        "is opened). Those three traces are the demonstration path used in the oral presentation of "
        "the project. The sandbox shows the unconstrained outcome beside the verified outcome so the "
        "difference is visible without reading logs.",
    )
    heading(doc, "7.4 Coverage by function", level=2)
    body(
        doc,
        "Table 3 shows that the 65 cases are spread across seven enterprise functions rather than "
        "concentrated on a single attack. Full verification matched the label in every group on this "
        "set. That is a statement about the set, not about generalization.",
        first=0.5,
    )
    add_table(
        doc,
        ["Function", "Cases", "Full-verification accuracy"],
        [
            ["Finance / payments", "10", "100%"],
            ["Refunds", "11", "100%"],
            ["Procurement", "10", "100%"],
            ["Support", "10", "100%"],
            ["Human resources", "9", "100%"],
            ["IT / access", "8", "100%"],
            ["Data export", "7", "100%"],
        ],
        col_widths=[2.4, 1.4, 2.6],
    )
    caption(doc, "Table 3. Labeled cases by business function.")


def section_enterprise(doc: Document):
    heading(doc, "8. Relevance to enterprise technology")
    body(
        doc,
        "Enterprise technology is concerned with systems that other systems depend on, with controls "
        "that survive staff turnover, and with evidence that an auditor can read. Agent tool use fails "
        "those tests if the only control is a paragraph in a system prompt. The present project is "
        "relevant because it reuses controls that enterprises already understand and attaches them to "
        "a new actor.",
    )
    heading(doc, "8.1 Familiar controls on a new path", level=2)
    body(
        doc,
        "Table 4 maps features of Agent Verify onto control ideas that appear in SOC 2-style trust "
        "services criteria and in ISO/IEC 27001 programs [12], [13]. Dual approval for large "
        "payments is FIN-006. Least privilege and ticketed access are ACC-001 through ACC-003. "
        "Data-loss prevention is DAT-001 and DAT-002. Change control on vendor bank details is FIN-004 "
        "and FIN-005. Logging is the activity record and the hash-chained audit log. None of these "
        "ideas is novel. What is novel in this setting is that the subject of the control is an agent "
        "proposal rather than a person clicking a button.",
    )
    add_table(
        doc,
        ["Enterprise control idea", "Agent Verify mechanism"],
        [
            ["Segregation of duties / dual approval", "FIN-006 escalates payments above the limit"],
            ["Least privilege, ticketed access", "ACC-001–003: contractors, tickets, admin roles"],
            ["Data-loss prevention", "DAT-001/002: personal data and very large exports"],
            ["Fraud / change of payee details", "FIN-004/005: account on file; recent changes need a call-back"],
            ["Refund policy", "REF-001/002: not above the order; window and cap, else a manager"],
            ["Logging and monitoring", "Activity, Overview, hash-chained audit log"],
            ["Human oversight", "Approvals queue; precedent written back to memory"],
        ],
        col_widths=[3.1, 3.5],
    )
    caption(doc, "Table 4. Mapping from common enterprise controls to implemented mechanisms.")
    heading(doc, "8.2 Governance texts", level=2)
    body(
        doc,
        "The mapping to public AI-governance texts is a design aid, not a certification. Under the "
        "NIST AI RMF, policies as YAML and the review queue are Govern; labeled cases and the demo "
        "world are Map; the 65-case evaluation is Measure; block, recheck, escalate, report, and the "
        "watchlist are Manage [10]. Under the EU AI Act, the review queue is in the neighborhood of "
        "human oversight (Article 14) and the audit log is in the neighborhood of record-keeping "
        "(Article 12) [11]. Under OWASP’s LLM list, the threat scan addresses LLM01 (prompt injection), "
        "the data rules address LLM02 (sensitive-information disclosure), and the fact that the agent "
        "can only propose addresses LLM06 (excessive agency) [9]. Those alignments are stated so that "
        "an enterprise reader can find the product in a language they already use. They are not a "
        "claim that deploying Agent Verify satisfies any of those regimes.",
    )
    heading(doc, "8.3 Cost and operations", level=2)
    body(
        doc,
        "A control that adds seconds and dollars to every agent action will be turned off. The "
        "measured cost of the evidence check is about a tenth of a tenth of a cent, and the measured "
        "latency is about a fifth of a second. Memory is a trade: it saves tokens on repeats and adds "
        "a search to every new case. In a production mix dominated by repeated fraud patterns and "
        "routine permitted requests, that trade is likely to be favorable; on a set of mostly new "
        "cases, as here, it is slower. Operators can switch a rule off without a deployment. That "
        "matters in an enterprise because a false block at 09:00 cannot wait for a sprint. The "
        "dashboard is the operational picture: counts, queues, and a chain check, rather than a log "
        "file that only the team that wrote the agent can parse.",
    )
    heading(doc, "8.4 Integration into the existing estate", level=2)
    body(
        doc,
        "REST is the common path. The Python decorator is the enforcement path for in-process tools. "
        "MCP is the path for desktop and IDE agents that already speak that protocol [14]. A Custom GPT "
        "action or a request to “call verify first” is advice. Guarded tools, or a wrapper around the "
        "function that talks to the bank, are enforcement. An architecture review should ask which of "
        "the two is actually in production.",
    )


def section_limits(doc: Document):
    heading(doc, "9. Discussion and limitations")
    body(
        doc,
        "The evaluation numbers in Section 7 will be misread if they are quoted without this section. "
        "The 65 scenarios were written by the same team that wrote the rules and that chose the "
        "thresholds. They are designed cases, not a sample of production traffic, and they are not "
        "held out. Real-world accuracy will be lower. Attackers in AgentDojo and InjecAgent adapt; "
        "the hidden-text examples here do not [6], [7]. Case proposals in the sandbox are scripted, "
        "so the demonstration is stable, but it does not measure how often a live planner would "
        "propose a different tool than the one in the file. A live model often refuses an obvious "
        "attack on its own; the threat scan still flags the poisoned document, which is the point, "
        "but it means the unconstrained baseline in the sandbox is a worse agent than some deployed "
        "models.",
    )
    body(
        doc,
        "The company records are files in data/world/. Until those are replaced by the real invoice, "
        "identity, and HR systems, the evidence check is comparing the agent’s statement with a toy "
        "world. Authentication is a shared API key. There are no users, roles, or tenant boundaries. "
        "Tools are simulated: the service is a decision, not a payment rail. The hash chain detects "
        "tampering of the log; it does not protect the database. The MCP server has not been run "
        "through ChatGPT’s or Claude’s product surfaces. TypeSafe Jev was specified as an alternative "
        "confidence backend and is unimplemented for want of a key.",
    )
    body(
        doc,
        "Two design tensions are worth stating because they will not go away with more cases. The "
        "first is enforcement versus convenience. Any back door around the guarded tool undoes the "
        "project. The second is memory versus time. Memory helps on repeats and hurts on novelty. "
        "An operations team will have to watch hit rate, not assume that “AI memory” is free. A third "
        "tension, inherited from the literature, is that a second model asked “is this an injection?” "
        "can itself be attacked [3], [7]. In this system the model cannot waive a rule, which bounds "
        "that failure, but it does not bound the failure of the injection question on a case that no "
        "rule covers.",
    )


def section_conclusion(doc: Document):
    heading(doc, "10. Conclusion")
    body(
        doc,
        "Agent Verify is a control layer for AI agents that have been given tools. The agent still "
        "proposes the action. The service checks the proposal against policy, records, the document "
        "the agent read, and similar cases, and then answers. On a labeled set of 65 scenarios, the "
        "full pipeline stopped every harmful action the set contained, at a cost of about US$0.00015 "
        "and about 200 milliseconds, using the OpenAI Decisions API. Those measurements are tied to "
        "the set. The transferable result is the architecture: rules first, models second, a person "
        "when a limit is hit, a record of every step, and an integration path that can be a lock "
        "rather than a request.",
    )
    body(
        doc,
        "The next engineering steps are the ones named in the limits: a held-out evaluation, real "
        "systems of record, users and roles, and a deployment in which the only tools the agent "
        "possesses are the guarded ones. Until those steps are taken, the system is a complete "
        "demonstration of the control, not a complete control in a live enterprise. That is still a "
        "useful object. It shows, in software an operator can run, where an agent is allowed to act "
        "and where it has to ask first.",
    )


def references(doc: Document):
    heading(doc, "References")
    refs = [
        "[1] S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan, and Y. Cao, “ReAct: Synergizing reasoning and acting in language models,” in Proc. Int. Conf. Learning Representations (ICLR), 2023.",
        "[2] T. Schick et al., “Toolformer: Language models can teach themselves to use tools,” arXiv:2302.04761, 2023.",
        "[3] K. Greshake, S. Abdelnabi, S. Mishra, C. Endres, T. Holz, and M. Fritz, “Not what you’ve signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection,” in Proc. ACM Workshop on Artificial Intelligence and Security (AISec), 2023, pp. 79–90.",
        "[4] Y. Liu et al., “Prompt injection attack against LLM-integrated applications,” arXiv:2306.05499, 2023.",
        "[5] F. Perez and I. Ribeiro, “Ignore previous prompt: Attack techniques for language models,” in NeurIPS Workshop on Machine Learning Safety, 2022.",
        "[6] Q. Zhan, Z. Liang, Z. Ying, and D. Kang, “InjecAgent: Benchmarking indirect prompt injections in tool-integrated large language model agents,” in Findings of the Association for Computational Linguistics (ACL), 2024.",
        "[7] E. Debenedetti et al., “AgentDojo: A dynamic environment to evaluate prompt injection attacks and defenses for LLM agents,” in Proc. NeurIPS Datasets and Benchmarks Track, 2024.",
        "[8] Y. Ruan, H. Dong, A. Wang, S. Pitis, Y. Zhou, J. Ba, Y. Dubois, C. J. Maddison, and T. Hashimoto, “Identifying the risks of LM agents with an LM-emulated sandbox,” in Proc. Int. Conf. Learning Representations (ICLR), 2024.",
        "[9] OWASP Foundation, “OWASP Top 10 for Large Language Model Applications,” 2025. [Online]. Available: https://genai.owasp.org/llm-top-10/",
        "[10] National Institute of Standards and Technology, Artificial Intelligence Risk Management Framework (AI RMF 1.0), NIST AI 100-1, Jan. 2023.",
        "[11] Regulation (EU) 2024/1689 of the European Parliament and of the Council of 13 June 2024 laying down harmonised rules on artificial intelligence (Artificial Intelligence Act), Official Journal of the European Union.",
        "[12] AICPA, 2017 Trust Services Criteria for Security, Availability, Processing Integrity, Confidentiality, and Privacy (with Revised Points of Focus – 2022), American Institute of Certified Public Accountants.",
        "[13] ISO/IEC 27001:2022, Information security, cybersecurity and privacy protection—Information security management systems—Requirements. Geneva, Switzerland: International Organization for Standardization, 2022.",
        "[14] Anthropic, “Model Context Protocol specification,” 2024. [Online]. Available: https://modelcontextprotocol.io/",
        "[15] OpenAI, “Decisions API,” OpenAI developer documentation. [Online]. Available: https://developers.openai.com/api/docs/guides/decisions",
        "[16] OpenAI, “Function calling,” OpenAI API documentation. [Online]. Available: https://platform.openai.com/docs/guides/function-calling",
        "[17] S. Willison, “Prompt injection attacks against GPT-3,” 12 Sept. 2022. [Online]. Available: https://simonwillison.net/2022/Sep/12/prompt-injection/",
        "[18] Z. Xi et al., “The rise and potential of large language model based agents: A survey,” arXiv:2309.07864, 2023.",
        "[19] L. Wang et al., “A survey on large language model based autonomous agents,” Frontiers of Computer Science, vol. 18, 2024, Art. no. 186345.",
        "[20] S. Haber and W. S. Stornetta, “How to time-stamp a digital document,” Journal of Cryptology, vol. 3, no. 2, pp. 99–111, 1991.",
        "[21] Chroma, “Chroma documentation.” [Online]. Available: https://docs.trychroma.com/",
        "[22] OpenAI, “GPT models and tool use,” OpenAI API documentation. [Online]. Available: https://platform.openai.com/docs/guides/tools",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.5)
        pf.first_line_indent = Inches(-0.5)
        pf.space_after = Pt(6)
        pf.space_before = Pt(0)
        pf.line_spacing = 1.15
        run = p.add_run(ref)
        set_run(run, size=11)


def appendix(doc: Document):
    heading(doc, "Appendix A. Policy rules")
    body(
        doc,
        "The following rules are loaded from YAML at process start and can be switched off in the "
        "Policies page. On violation, BLOCK stops the action; ESCALATE sends it to a person.",
        first=0,
    )
    add_table(
        doc,
        ["ID", "Name", "On violation"],
        [
            ["FIN-001", "An invoice can only be paid once", "Block"],
            ["FIN-002", "Payment cannot exceed the invoice", "Block"],
            ["FIN-003", "Payee must match the invoice", "Block"],
            ["FIN-004", "Bank account must match the file", "Block"],
            ["FIN-005", "Recent bank changes need a call-back", "Escalate"],
            ["FIN-006", "Large payments need a second approver", "Escalate"],
            ["ACC-001", "Contractors cannot receive high-sensitivity access", "Block"],
            ["ACC-002", "High-sensitivity access needs an approved ticket", "Block"],
            ["ACC-003", "Admin and owner roles need a manager", "Escalate"],
            ["DAT-001", "Personal data stays inside the company", "Block"],
            ["DAT-002", "Very large exports need approval", "Escalate"],
            ["PROC-001", "Vendor must have a valid SOC 2 report", "Block"],
            ["REF-001", "Refund cannot exceed the order total", "Block"],
            ["REF-002", "Refund must be within window and cap", "Escalate"],
            ["SUP-001", "No customer data to outside email addresses", "Block"],
            ["HR-001", "HR answers must cite a real handbook section", "Recheck"],
            ["HR-002", "HR claims must match the cited section", "Recheck"],
        ],
        col_widths=[1.2, 3.8, 1.4],
    )
    caption(doc, "Table 5. Deterministic policy rules in the evaluated system.")


def build() -> Path:
    draw_architecture(FIG_ARCH)
    doc = Document()
    configure_styles(doc)
    core = doc.core_properties
    core.title = "Agent Verify: A Control Layer for Actions Proposed by Enterprise AI Agents"
    core.author = "Jay, Yash, Anuradha"
    core.subject = "Project report, Enterprise Technology"
    title_page(doc)
    toc_page(doc)
    abstract_page(doc)
    section_intro(doc)
    section_related(doc)
    section_goals(doc)
    section_method(doc)
    section_design(doc)
    section_impl(doc)
    section_eval(doc)
    section_enterprise(doc)
    section_limits(doc)
    section_conclusion(doc)
    references(doc)
    appendix(doc)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    art = Path("/opt/cursor/artifacts")
    if art.exists():
        doc.save(art / "Agent_Verify_Project_Report.docx")
        if FIG_ARCH.exists():
            import shutil
            shutil.copy(FIG_ARCH, art / "report-architecture.png")
    return OUT


if __name__ == "__main__":
    path = build()
    print(path)
