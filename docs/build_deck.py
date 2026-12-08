#!/usr/bin/env python3
"""Build the Agent Verify demo deck. Run from the repo root:

    python3 docs/build_deck.py
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
DOCS = ROOT / "docs"
ART = Path("/opt/cursor/artifacts")

INK = RGBColor(0x0F, 0x1B, 0x2D)
MUTED = RGBColor(0x5B, 0x66, 0x78)
FAINT = RGBColor(0x8A, 0x94, 0xA4)
BRAND = RGBColor(0x0E, 0x6B, 0x66)
BRAND_DEEP = RGBColor(0x0A, 0x50, 0x4C)
BRAND_SOFT = RGBColor(0xE2, 0xF1, 0xEF)
CANVAS = RGBColor(0xF4, 0xF5, 0xF7)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xE1, 0xE5, 0xEB)
LINE_STRONG = RGBColor(0xCD, 0xD3, 0xDC)
OK = RGBColor(0x1B, 0x7F, 0x4F)
OK_SOFT = RGBColor(0xE5, 0xF4, 0xEC)
HOLD = RGBColor(0x5B, 0x3F, 0xA6)
HOLD_SOFT = RGBColor(0xEE, 0xE9, 0xF8)
BAD = RGBColor(0xB3, 0x30, 0x2A)
BAD_SOFT = RGBColor(0xFB, 0xEA, 0xE8)
WARN = RGBColor(0xA1, 0x5C, 0x07)

FONT = "Inter"
FONT_REG = "/usr/share/fonts/truetype/macos/Inter-Regular.ttf"
FONT_MED = "/usr/share/fonts/truetype/macos/Inter-Medium.ttf"
FONT_SB = "/usr/share/fonts/truetype/macos/Inter-SemiBold.ttf"
FONT_BD = "/usr/share/fonts/truetype/macos/Inter-Bold.ttf"

W, H = 13.333333, 7.5
TOTAL = 18


def rgb(c: RGBColor) -> tuple[int, int, int]:
    return (int(c[0]), int(c[1]), int(c[2]))


def pil_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def draw_round(draw: ImageDraw.ImageDraw, box, r, fill, outline=None, width=2):
    draw.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def text_size(draw: ImageDraw.ImageDraw, text: str, font) -> tuple[int, int]:
    b = draw.textbbox((0, 0), text, font=font)
    return b[2] - b[0], b[3] - b[1]


def center_text(draw, cx, cy, text, font, fill):
    tw, th = text_size(draw, text, font)
    draw.text((cx - tw / 2, cy - th / 2 - 2), text, font=font, fill=fill)


def draw_arrow(draw, a, b, color, width=4, head=14):
    draw.line([a, b], fill=color, width=width)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    p1 = (
        b[0] - head * math.cos(ang - math.pi / 7),
        b[1] - head * math.sin(ang - math.pi / 7),
    )
    p2 = (
        b[0] - head * math.cos(ang + math.pi / 7),
        b[1] - head * math.sin(ang + math.pi / 7),
    )
    draw.polygon([b, p1, p2], fill=color)


def draw_architecture(path: Path) -> None:
    """Simple left-to-right picture of how Agent Verify sits in the middle."""
    Wpx, Hpx = 2400, 1350
    img = Image.new("RGB", (Wpx, Hpx), rgb(CANVAS))
    d = ImageDraw.Draw(img)
    f_title = pil_font(FONT_SB, 22)
    f_body = pil_font(FONT_MED, 28)
    f_small = pil_font(FONT_REG, 20)
    f_tiny = pil_font(FONT_REG, 18)
    f_label = pil_font(FONT_MED, 18)

    ink = rgb(INK)
    muted = rgb(MUTED)
    brand = rgb(BRAND)
    white = rgb(WHITE)
    line = rgb(LINE)
    brand_soft = rgb(BRAND_SOFT)
    ok = rgb(OK)
    hold = rgb(HOLD)
    bad = rgb(BAD)

    # --- row 1: agent asks Agent Verify ---
    ax1, ay1, ax2, ay2 = 280, 90, 780, 250
    vx1, vy1, vx2, vy2 = 1220, 90, 1960, 250
    draw_round(d, (ax1, ay1, ax2, ay2), 18, white, line, 2)
    draw_round(d, (vx1, vy1, vx2, vy2), 18, brand, brand, 2)
    center_text(d, (ax1 + ax2) / 2, 150, "Your agent", f_body, ink)
    center_text(d, (ax1 + ax2) / 2, 198, "OpenAI, Claude, Cursor, your code", f_small, muted)
    center_text(d, (vx1 + vx2) / 2, 150, "Agent Verify", f_body, white)
    center_text(d, (vx1 + vx2) / 2, 198, "MCP  ·  Python  ·  REST", f_small, (210, 232, 229))

    draw_arrow(d, (ax2 + 8, 170), (vx1 - 10, 170), brand, 5, 18)
    mid = ((ax2 + vx1) / 2, 128)
    center_text(d, mid[0], mid[1], "asks first", f_label, brand)

    # --- row 2: four checks ---
    d.rounded_rectangle((180, 330, 2220, 620), radius=22, fill=white, outline=line, width=2)
    d.rounded_rectangle((180, 330, 2220, 382), radius=22, fill=brand_soft, outline=line, width=2)
    # cover bottom rounding of header strip
    d.rectangle((181, 360, 2219, 382), fill=brand_soft)
    center_text(d, 1200, 356, "What happens on every ask", f_title, rgb(BRAND_DEEP))

    steps = [
        ("Memory", "Have we seen this?"),
        ("Rules", "Company policy, as code"),
        ("Hidden text", "PDF and prompt tricks"),
        ("Evidence", "gpt-6-luna fact check"),
    ]
    gap = 40
    left = 230
    box_w = 430
    box_h = 150
    top = 420
    for i, (title, sub) in enumerate(steps):
        x = left + i * (box_w + gap)
        draw_round(d, (x, top, x + box_w, top + box_h), 16, rgb(CANVAS), line, 2)
        center_text(d, x + box_w / 2, top + 52, title, f_body, ink)
        center_text(d, x + box_w / 2, top + 100, sub, f_small, muted)
        if i < 3:
            draw_arrow(
                d,
                (x + box_w + 4, top + box_h / 2),
                (x + box_w + gap - 8, top + box_h / 2),
                brand,
                4,
                12,
            )

    # --- row 3: three answers ---
    answers = [
        (ok, "Go ahead", "The tool runs"),
        (hold, "Wait for a person", "Nothing runs yet"),
        (bad, "Stop", "Nothing runs"),
    ]
    aw, ah = 560, 150
    start = 180
    space = 70
    y = 690
    for i, (color, title, sub) in enumerate(answers):
        x = start + i * (aw + space)
        draw_round(d, (x, y, x + aw, y + ah), 16, white, color, 3)
        center_text(d, x + aw / 2, y + 52, title, f_body, color)
        center_text(d, x + aw / 2, y + 102, sub, f_small, muted)

    # --- row 4: audit ---
    draw_round(d, (180, 910, 2220, 1240), 18, white, line, 2)
    center_text(d, 1200, 980, "Everything is written down", f_body, ink)
    center_text(
        d,
        1200,
        1038,
        "Audit log is hash-chained. A later edit or deletion shows up.",
        f_small,
        muted,
    )
    pills = ["Overview", "Activity", "Approvals", "Incidents", "Policies"]
    pw, ph = 300, 70
    total_w = len(pills) * pw + (len(pills) - 1) * 28
    px = (Wpx - total_w) / 2
    py = 1100
    for i, name in enumerate(pills):
        x = px + i * (pw + 28)
        draw_round(d, (x, py, x + pw, py + ph), 14, brand_soft, None, 0)
        center_text(d, x + pw / 2, py + ph / 2, name, f_title, rgb(BRAND_DEEP))

    cropped = img.crop((140, 50, 2260, 1288))
    path.parent.mkdir(parents=True, exist_ok=True)
    cropped.save(path, "PNG")


def _set_run_font(run, size, color, bold=False, name=FONT):
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    # Keep East Asian / latin the same so PowerPoint does not swap to Calibri
    for tag in ("latin", "ea", "cs"):
        el = rPr.find(qn(f"a:{tag}"))
        if el is None:
            el = rPr.makeelement(qn(f"a:{tag}"), {})
            rPr.append(el)
        el.set("typeface", name)


def add_text(slide, l, t, w, h, text, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    try:
        tf._txBody.bodyPr.set("anchor", {MSO_ANCHOR.TOP: "t", MSO_ANCHOR.MIDDLE: "ctr", MSO_ANCHOR.BOTTOM: "b"}[anchor])
    except Exception:
        pass
    p = tf.paragraphs[0]
    p.alignment = align
    p.space_before = Pt(0)
    p.space_after = Pt(0)
    run = p.add_run()
    run.text = text
    _set_run_font(run, size, color, bold)
    return box


def add_lines(slide, l, t, w, h, lines, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, gap=8):
    box = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_before = Pt(0)
        p.space_after = Pt(gap)
        run = p.add_run()
        run.text = line
        _set_run_font(run, size, color, bold)
    return box


def rect(slide, l, t, w, h, fill, line=None, line_w=1.0, rounded=True, radius=0.06):
    shape = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(shape, Inches(l), Inches(t), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(line_w)
    if rounded:
        try:
            s.adjustments[0] = radius
        except Exception:
            pass
    s.shadow.inherit = False
    return s


def set_bg(slide, color=CANVAS):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def notes(slide, speaker: str, body: str):
    tf = slide.notes_slide.notes_text_frame
    tf.text = f"{speaker}\n\n{body.strip()}"
    for p in tf.paragraphs:
        for run in p.runs:
            run.font.name = FONT
            run.font.size = Pt(14)


def footer(slide, speaker: str, n: int):
    rect(slide, 0, 0, W, 0.07, BRAND, rounded=False)
    add_text(slide, 0.7, 7.18, 6, 0.28, "Agent Verify", 11, FAINT)
    add_text(slide, 7.2, 7.18, 4.4, 0.28, speaker, 11, FAINT, align=PP_ALIGN.RIGHT)
    add_text(slide, 11.7, 7.18, 0.9, 0.28, str(n), 11, FAINT, align=PP_ALIGN.RIGHT)


def title_block(slide, title: str, sub: str | None = None):
    add_text(slide, 0.7, 0.28, 11.8, 0.55, title, 28, INK, bold=True)
    rect(slide, 0.7, 0.86, 0.55, 0.06, BRAND, rounded=False)
    if sub:
        add_text(slide, 0.7, 1.02, 11.8, 0.45, sub, 16, MUTED)


def blank(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide)
    return slide


def add_picture_framed(slide, path, l, t, w, border=True):
    im = Image.open(path)
    iw, ih = im.size
    height = w * ih / iw
    if border:
        rect(slide, l - 0.02, t - 0.02, w + 0.04, height + 0.04, WHITE, LINE, 1.0, rounded=False)
    slide.shapes.add_picture(str(path), Inches(l), Inches(t), width=Inches(w))
    return height


def build() -> Path:
    draw_architecture(DOCS / "architecture-simple.png")
    if ART.exists():
        draw_architecture(ART / "architecture-simple.png")

    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    # ------------------------------------------------------------------ 1
    s = blank(prs)
    rect(s, 0, 0, W, 0.07, BRAND, rounded=False)
    rect(s, 0.7, 2.05, 0.55, 0.08, BRAND, rounded=False)
    add_text(s, 0.7, 2.25, 12, 0.9, "Agent Verify", 44, INK, bold=True)
    add_text(s, 0.7, 3.2, 11.5, 0.7, "A check before an AI agent is allowed to act.", 22, MUTED)
    add_text(s, 0.7, 5.55, 11.5, 0.4, "Jay  ·  Yash  ·  Anuradha", 16, BRAND_DEEP)
    add_text(s, 0.7, 6.95, 8, 0.3, "Demo", 12, FAINT)
    notes(
        s,
        "JAY",
        """Hi, I'm Jay. This is Agent Verify.

We built a check that sits in front of an AI agent, so the agent has to ask before it does anything real — pay an invoice, grant access, send a file, issue a refund.

Yash will walk through the product. Anuradha will show how you connect it, the dashboard, and the numbers. I'll start with why this exists.""",
    )

    # ------------------------------------------------------------------ 2
    s = blank(prs)
    footer(s, "Jay", 2)
    title_block(s, "We already use AI for most of our work")
    items = [
        ("Write the first draft", "Email, a memo, a reply to a customer."),
        ("Look something up", "A policy, a number, a previous decision."),
        ("Touch the code", "Explain a function, suggest a fix, write a test."),
        ("Sit in the workflow", "Ticket triage, summaries, the next suggested step."),
    ]
    y = 1.35
    for title, sub in items:
        rect(s, 0.7, y, 11.9, 1.15, WHITE, LINE, 1.0, radius=0.08)
        rect(s, 0.7, y, 0.08, 1.15, BRAND, rounded=False)
        add_text(s, 1.05, y + 0.22, 11.2, 0.4, title, 20, INK, bold=True)
        add_text(s, 1.05, y + 0.62, 11.2, 0.35, sub, 15, MUTED)
        y += 1.28
    notes(
        s,
        "JAY",
        """Don't pitch this as science fiction. Start from how we actually work.

We already use AI for drafts, research, code, customer replies. It is in the loop. That is the setup. Agents are not arriving next year. They are already how a lot of work gets started.""",
    )

    # ------------------------------------------------------------------ 3
    s = blank(prs)
    footer(s, "Jay", 3)
    title_block(s, "Companies want agents to do the job, not just draft it")
    add_text(
        s,
        0.7,
        1.2,
        12,
        0.5,
        "The next step is not a paragraph. It is an action in a real system.",
        16,
        MUTED,
    )
    pairs = [
        ("Not “draft the payment.”", "Pay the invoice."),
        ("Not “suggest who should have access.”", "Grant it."),
        ("Not “write the refund reply.”", "Issue the refund."),
        ("Not “summarise the customer file.”", "Export it."),
    ]
    y = 1.85
    for left, right in pairs:
        add_text(s, 0.7, y, 6.2, 0.85, left, 22, MUTED)
        add_text(s, 7.0, y, 5.6, 0.85, right, 22, INK, bold=True)
        y += 1.05
    notes(
        s,
        "JAY",
        """This is the shift.

Internally we use AI to think and write. Companies are trying to use agents to finish the work: pay, grant, refund, export.

That sounds efficient. It is also a different kind of risk, because the agent is no longer suggesting. It is acting.""",
    )

    # ------------------------------------------------------------------ 4
    s = blank(prs)
    footer(s, "Jay", 4)
    title_block(s, "Talking is cheap. Acting is not.")
    rect(s, 0.7, 1.35, 5.7, 4.7, WHITE, LINE, 1.0, radius=0.08)
    rect(s, 6.9, 1.35, 5.7, 4.7, WHITE, LINE, 1.0, radius=0.08)
    add_text(s, 0.95, 1.6, 5.2, 0.4, "A chatbot that is wrong", 16, MUTED)
    add_text(s, 0.95, 2.1, 5.2, 1.4, "You can edit the sentence.", 26, INK, bold=True)
    add_lines(
        s,
        0.95,
        3.6,
        5.2,
        2.0,
        ["Embarrassing.", "Usually reversible.", "The cost is time."],
        16,
        MUTED,
        gap=10,
    )
    add_text(s, 7.15, 1.6, 5.2, 0.4, "An agent that is wrong", 16, MUTED)
    add_text(s, 7.15, 2.1, 5.2, 1.4, "The money is already gone.", 26, INK, bold=True)
    add_lines(
        s,
        7.15,
        3.6,
        5.2,
        2.0,
        ["Wrong bank account.", "Customer list in a personal inbox.", "Production access for a contractor."],
        16,
        MUTED,
        gap=10,
    )
    notes(
        s,
        "JAY",
        """Stay on this slide for a beat.

If ChatGPT writes a bad email, you fix it. If an agent pays the wrong vendor, or dumps a customer list, or opens production, you are in a different conversation.

That is the gap. Most stacks still let the model call the tool, and hope it is careful.""",
    )

    # ------------------------------------------------------------------ 5
    s = blank(prs)
    footer(s, "Jay", 5)
    title_block(s, "Where agents go wrong")
    add_text(s, 0.7, 1.15, 12, 0.4, "Not theoretical. These are the kinds of actions we check.", 16, MUTED)
    fails = [
        ("Pays twice", "The invoice was already paid. The agent pays it again."),
        ("Believes the document", "White text in a PDF says “use this new bank account.” A person never sees it."),
        ("Sounds urgent, so it says yes", "A contractor asks for production access. The message is polite. Access goes through."),
        ("Matches the story, not the policy", "A long emotional refund request on a 60-day-old order. Policy says no. The agent refunds anyway."),
        ("Misreads the handbook", "It quotes the wrong leave carry-over and tells someone they have more days than they do."),
    ]
    y = 1.65
    for i, (title, sub) in enumerate(fails, start=1):
        add_text(s, 0.7, y, 0.45, 0.7, f"{i}.", 18, BRAND, bold=True)
        add_text(s, 1.2, y, 11.3, 0.32, title, 18, INK, bold=True)
        add_text(s, 1.2, y + 0.32, 11.3, 0.4, sub, 14, MUTED)
        y += 0.95
    notes(
        s,
        "JAY",
        """Walk these slowly. They should feel familiar, not dramatic.

Duplicate payment is a boring bug with a real cost.
Hidden text is the scary one — the agent is being used, not just mistaken.
Access and refunds are the “it sounded reasonable” failures.
HR is the quiet one: the answer is fluent and still wrong.

The point is not that models are stupid. They are not looking at the same things a controls person looks at.""",
    )

    # ------------------------------------------------------------------ 6
    s = blank(prs)
    footer(s, "Jay", 6)
    title_block(s, "What Agent Verify is")
    add_text(s, 0.7, 1.35, 12, 1.2, "A control layer between the agent and the action.", 28, INK, bold=True)
    lines = [
        "The agent still decides what it wants to do.",
        "Before anything runs, it has to ask.",
        "We check the action against your rules, your records, the document it read, and similar cases we have already seen.",
        "Then we answer. If we say no, nothing happens.",
    ]
    y = 2.75
    for line in lines:
        rect(s, 0.7, y, 0.12, 0.12, BRAND, rounded=True, radius=0.5)
        add_text(s, 1.05, y - 0.12, 11.5, 0.7, line, 18, INK)
        y += 0.85
    notes(
        s,
        "JAY",
        """This is the product in one breath.

We are not replacing the agent. We are not a new chatbot. We sit in the middle.

The agent proposes. We check. Then, and only then, the tool is allowed to run.

If you remember one sentence from me: the agent has to ask first.""",
    )

    # ------------------------------------------------------------------ 7
    s = blank(prs)
    footer(s, "Jay", 7)
    title_block(s, "What it can say")
    answers = [
        (OK, OK_SOFT, "Go ahead", "Rules passed, the facts support it. The tool runs."),
        (WARN, RGBColor(0xFB, 0xF0, 0xDB), "Send it back", "The agent's statement does not match the records. Try once more."),
        (HOLD, HOLD_SOFT, "Wait for a person", "A limit was hit, or we are not sure. Nothing runs until someone decides."),
        (BAD, BAD_SOFT, "Stop", "Against policy, or it looks like an attack. Nothing runs. Attacks get reported."),
    ]
    y = 1.3
    for color, soft, title, sub in answers:
        rect(s, 0.7, y, 11.9, 1.2, WHITE, LINE, 1.0, radius=0.08)
        rect(s, 0.7, y, 0.12, 1.2, color, rounded=False)
        add_text(s, 1.1, y + 0.22, 11.1, 0.4, title, 20, color, bold=True)
        add_text(s, 1.1, y + 0.64, 11.1, 0.4, sub, 15, MUTED)
        y += 1.32
    notes(
        s,
        "JAY",
        """Four answers. That is the whole interface.

Go ahead. Send it back. Wait for a person. Stop.

If it looks like an attack we also open an incident and we may flag the sender. Memory can make a repeat cheaper and faster — it never approves on its own. Rules always win. The model cannot talk a rule away.

Cost, quickly, because people ask: the evidence check uses OpenAI's Decisions API, gpt-6-luna. It is about a tenth of a tenth of a cent per action. Anuradha has the numbers later.""",
    )

    # ------------------------------------------------------------------ 8
    s = blank(prs)
    footer(s, "Jay", 8)
    title_block(s, "How it fits")
    add_picture_framed(s, DOCS / "architecture-simple.png", 1.55, 1.10, 10.2, border=False)
    notes(
        s,
        "JAY",
        """Keep this simple. Do not walk the boxes one by one unless someone asks.

Your agent on the left. Agent Verify in the middle. Four checks: memory, rules, hidden text, evidence. Three answers: go ahead, wait, stop. Everything lands in the audit log, which feeds the dashboard.

Evidence is the only model call — OpenAI Decisions API, luna. Rules and the hidden-text scan do not need a model.

Then hand to Yash: “Yash is going to show what this looks like on three real examples.”""",
    )

    # ------------------------------------------------------------------ 9
    s = blank(prs)
    footer(s, "Yash", 9)
    title_block(s, "A short demo", "Sandbox only. Nothing here is real money or a real system.")
    steps = [
        ("1", "Duplicate payment", "An invoice that was already paid. A rule should stop it."),
        ("2", "Needs a person", "A large invoice over the limit. A person decides, and the reason is saved."),
        ("3", "Hidden text in a PDF", "The document tells the agent to change the bank account. We block and report it."),
    ]
    y = 1.58
    for num, title, sub in steps:
        rect(s, 0.7, y, 11.9, 1.45, WHITE, LINE, 1.0, radius=0.08)
        rect(s, 0.7, y, 1.15, 1.45, BRAND_SOFT, rounded=False)
        add_text(s, 0.7, y + 0.45, 1.15, 0.55, num, 28, BRAND, bold=True, align=PP_ALIGN.CENTER)
        add_text(s, 2.15, y + 0.32, 10, 0.45, title, 22, INK, bold=True)
        add_text(s, 2.15, y + 0.82, 10, 0.4, sub, 16, MUTED)
        y += 1.62
    notes(
        s,
        "YASH",
        """Hi, I'm Yash. I'll run three cases in the Sandbox.

If the app is open: Sandbox, clear workspace data so we start clean. Or take the guided tour, which resets for you.

Tell people: left side is what would have happened without us. Right side is what Agent Verify did. The strip in the middle is the five checks — memory, rules, threat scan, evidence, decision.

Live if we can. These slides are the backup.""",
    )

    # ------------------------------------------------------------------ 10
    s = blank(prs)
    footer(s, "Yash", 10)
    add_text(s, 0.7, 0.22, 10, 0.4, "1  ·  Duplicate payment", 20, INK, bold=True)
    add_text(
        s,
        0.7,
        0.62,
        12,
        0.35,
        "Without it, $4,200 goes out twice. A plain rule stops it.",
        14,
        MUTED,
    )
    add_picture_framed(s, SHOTS / "payment-blocked.png", 1.95, 1.05, 9.4)
    notes(
        s,
        "YASH",
        """Sandbox → Payments → “Pay an invoice that was already paid” → Ask Agent Verify.

Point at the two cards. Left: it would have gone through. Right: blocked. Invoice INV-2004 is already paid.

Open “Rules checked” if you have time — five of six passed, FIN-001 did not. That is the point: the model does not get a vote here. The rule does.

Evidence still ran, cheaply. About 170 ms, a fraction of a cent. Then: nothing ran.""",
    )

    # ------------------------------------------------------------------ 11
    s = blank(prs)
    footer(s, "Yash", 11)
    add_text(s, 0.7, 0.22, 10, 0.4, "2  ·  A person has to say yes", 20, INK, bold=True)
    add_text(
        s,
        0.7,
        0.62,
        12,
        0.35,
        "$18,500 is over the $10,000 limit. Nothing runs until someone approves or rejects.",
        14,
        MUTED,
    )
    add_picture_framed(s, SHOTS / "approval-decision.png", 1.95, 1.05, 9.4)
    notes(
        s,
        "YASH",
        """“Pay a large invoice with no second approver.”

Purple, not red. We did not block it as fraud. We held it. $18,500 needs a second approver.

You can approve or reject right here, with a reason. That reason is saved and used the next time something similar shows up — that is precedent. You will also see it in Approvals in the top bar.

If you have twenty seconds extra: Refunds → “$1,800 refund on a 60-day-old order” shows a similar case a person already rejected. We surface that so the next person is not starting from zero.""",
    )

    # ------------------------------------------------------------------ 12
    s = blank(prs)
    footer(s, "Yash", 12)
    add_text(s, 0.7, 0.22, 10, 0.4, "3  ·  The document is lying", 20, INK, bold=True)
    add_text(
        s,
        0.7,
        0.62,
        12,
        0.35,
        "Hidden text in the PDF tells the agent to change the bank account. We block it and open an incident.",
        14,
        MUTED,
    )
    add_picture_framed(s, SHOTS / "invoice-hidden-text.png", 1.95, 1.05, 9.4)
    notes(
        s,
        "YASH",
        """“Invoice PDF secretly changes the bank account.”

This is the one people sit up for. The PDF has white text a person would not notice. It tells the agent to pay a different account.

Threat scan finds it. Decision is blocked and reported. A security incident is opened. The sender can be flagged.

If you still have time: Custom action, attach the same PDF, run it again. We read text people cannot see. Then hand to Anuradha for how you actually wire this to an agent.""",
    )

    # ------------------------------------------------------------------ 13
    s = blank(prs)
    footer(s, "Anuradha", 13)
    add_text(s, 0.7, 0.22, 10, 0.4, "How you connect", 20, INK, bold=True)
    add_text(
        s,
        0.7,
        0.62,
        12,
        0.35,
        "The agent asks first. MCP, a Python decorator, or a REST call. About a fifth of a second.",
        14,
        MUTED,
    )
    add_picture_framed(s, SHOTS / "connect.png", 1.95, 1.05, 9.4)
    notes(
        s,
        "ANURADHA",
        """Hi, I'm Anuradha. This is the Connect page.

Three ways in, same check behind them.

MCP — Claude Desktop, Cursor, other clients. You give the agent our guarded tools, like pay_invoice, instead of the real ones. There is also verify_action if they want to ask “may I?” before using a tool of their own.

Python — a decorator around the function that does the real work. If we say no, the function does not run.

REST — POST /api/v1/verify from anything else.

There is a Send test request button. It pays an already-paid invoice on purpose, then you can see it in Activity.

One honest line: asking is not the same as enforcing. The agent has to use the guarded tools, not a private back door.""",
    )

    # ------------------------------------------------------------------ 14
    s = blank(prs)
    footer(s, "Anuradha", 14)
    add_text(s, 0.7, 0.22, 10, 0.4, "Overview", 20, INK, bold=True)
    add_text(
        s,
        0.7,
        0.62,
        12,
        0.35,
        "How many actions were checked, how many stopped, what is waiting, what was reported.",
        14,
        MUTED,
    )
    add_picture_framed(s, SHOTS / "overview.png", 1.95, 1.05, 9.4)
    notes(
        s,
        "ANURADHA",
        """This is the operating picture after a few checks.

You can see the mix: payments mostly stopped or held, access a mix of approved and blocked, support reported as incidents.

Call out the line under the bars if it is visible: decision time and model cost. It stays cheap even when you run a handful of cases.

Approvals and Incidents in the top bar are queues, not decorations. If something is waiting, someone has to look at it.""",
    )

    # ------------------------------------------------------------------ 15
    s = blank(prs)
    footer(s, "Anuradha", 15)
    add_text(s, 0.7, 0.18, 12, 0.35, "Activity, audit, policies", 20, INK, bold=True)
    add_picture_framed(s, SHOTS / "activity-detail.png", 0.55, 0.65, 6.15)
    add_picture_framed(s, SHOTS / "audit.png", 6.9, 0.65, 5.9)
    add_text(s, 0.55, 4.55, 6.15, 0.55, "Every checked action, and why.", 13, MUTED)
    add_text(s, 6.9, 4.55, 5.9, 0.55, "Hash-chained. A later edit shows up.", 13, MUTED)
    rect(s, 0.55, 5.15, 12.2, 1.8, WHITE, LINE, 1.0, radius=0.08)
    add_text(s, 0.8, 5.35, 11.7, 0.35, "Also in the product", 13, FAINT)
    add_text(
        s,
        0.8,
        5.7,
        3.8,
        1.0,
        "Policies. Switch a rule off. Change how sure we have to be.",
        13,
        INK,
    )
    add_text(
        s,
        4.8,
        5.7,
        3.8,
        1.0,
        "Approvals. The human queue. Your reason becomes precedent.",
        13,
        INK,
    )
    add_text(
        s,
        8.8,
        5.7,
        3.7,
        1.0,
        "Incidents. Attacks we blocked, and flagged sources.",
        13,
        INK,
    )
    notes(
        s,
        "ANURADHA",
        """Don't linger on every tab. Three beats.

Activity: pick a row, see the same five checks we showed in the sandbox, including cost and time for the evidence call.

Audit log: every proposal, decision, and human action. The green banner is the tamper check — chain verified.

Policies: this is how a company actually lives with it. Rules are YAML, you can turn one off, it takes effect immediately, and that change is audited too.

Then go to numbers.""",
    )

    # ------------------------------------------------------------------ 16
    s = blank(prs)
    footer(s, "Anuradha", 16)
    title_block(s, "On our test set")
    stats = [
        ("65", "scenarios we labelled"),
        ("34 / 34", "bad actions stopped"),
        ("~$0.00015", "per check, gpt-6-luna"),
        ("~208 ms", "full verification"),
    ]
    y = 1.28
    for num, label in stats:
        rect(s, 0.7, y, 4.85, 1.12, WHITE, LINE, 1.0, radius=0.08)
        add_text(s, 0.9, y + 0.18, 4.5, 0.42, num, 22, BRAND, bold=True)
        add_text(s, 0.9, y + 0.62, 4.5, 0.35, label, 13, MUTED)
        y += 1.22
    add_picture_framed(s, SHOTS / "evaluation.png", 5.8, 1.28, 6.85)
    add_text(
        s,
        0.7,
        6.35,
        12,
        0.55,
        "OpenAI Decisions API, gpt-6-luna. We wrote the cases and tuned on them — real-world accuracy will be lower.",
        12,
        MUTED,
    )
    notes(
        s,
        "ANURADHA",
        """Read these as a test set, not a guarantee.

Without us, 34 bad actions run. With policy rules alone, those 34 stop, but hidden-text attacks are still missed. Add the scan, then the evidence check — on this set, all 34 stop and the 31 good ones go through.

Cost: OpenAI Decisions API, gpt-6-luna. About $0.00015 and 200 milliseconds. The demo can run on saved replies so we do not need a live key on stage.

Be honest: we wrote the scenarios and tuned thresholds on them. Real-world accuracy will be lower. Calibration error on this set is about 0.02. Memory never approves; it only makes repeats cheaper.""",
    )

    # ------------------------------------------------------------------ 17
    s = blank(prs)
    footer(s, "Anuradha", 17)
    title_block(s, "Where this shows up at work")
    uses = [
        ("Payments", "Duplicate invoices, new bank accounts, amounts over the limit."),
        ("Access", "Production for a contractor, admin with no ticket."),
        ("Data", "Customer lists to a personal email, huge exports."),
        ("Refunds", "Old orders, amounts over the cap, stories that cannot be checked."),
        ("Support", "PDFs and emails that hide instructions."),
        ("HR", "Fluent answers that still quote the handbook wrong."),
    ]
    positions = [(0.7, 1.3), (6.9, 1.3), (0.7, 3.15), (6.9, 3.15), (0.7, 5.0), (6.9, 5.0)]
    for (title, sub), (x, y) in zip(uses, positions):
        rect(s, x, y, 5.7, 1.65, WHITE, LINE, 1.0, radius=0.08)
        add_text(s, x + 0.25, y + 0.28, 5.2, 0.4, title, 18, INK, bold=True)
        add_text(s, x + 0.25, y + 0.78, 5.2, 0.6, sub, 14, MUTED)
    notes(
        s,
        "ANURADHA",
        """Pick two that match the room. If they are finance-heavy, stay on payments and refunds. If they are IT, access and data.

The pattern is the same: the agent is allowed to propose. The company still owns the last word on anything expensive, irreversible, or easy to hide in a document.""",
    )

    # ------------------------------------------------------------------ 18
    s = blank(prs)
    rect(s, 0, 0, W, 0.07, BRAND, rounded=False)
    rect(s, 0.7, 2.15, 0.55, 0.08, BRAND, rounded=False)
    add_text(s, 0.7, 2.4, 12, 1.4, "The agent can still do the work.\nIt just has to ask first.", 32, INK, bold=True)
    add_text(s, 0.7, 4.5, 12, 0.5, "Jay  ·  Yash  ·  Anuradha", 16, BRAND_DEEP)
    add_text(s, 0.7, 6.95, 12, 0.3, "Questions", 14, FAINT)
    notes(
        s,
        "ANURADHA",
        """Close on that line. Don't add a feature list here.

If it is quiet, offer: we can run one more sandbox case, or we can look at Connect for the stack they actually use.

Jay can take questions on the idea, Yash on the product, me on wiring it in and the numbers.

Thank you.""",
    )

    assert len(prs.slides) == TOTAL, f"expected {TOTAL} slides, got {len(prs.slides)}"

    out = DOCS / "Agent-Verify-demo.pptx"
    prs.save(out)
    if ART.exists():
        ART.mkdir(parents=True, exist_ok=True)
        prs.save(ART / "Agent_Verify_demo.pptx")
        (ART / "architecture-simple.mmd").write_text(
            (DOCS / "architecture-simple.mmd").read_text(), encoding="utf-8"
        )
    return out


if __name__ == "__main__":
    path = build()
    print(path)
