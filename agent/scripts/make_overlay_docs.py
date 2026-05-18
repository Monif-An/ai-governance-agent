"""
Create standalone PPT and Word documents for the three overlay visualisations.
Output files are written to docs/presentation/ and docs/thesis/ respectively.
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches as DInches
from docx.shared import Pt as DPt
from docx.shared import RGBColor as DRGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

# ── Paths ────────────────────────────────────────────────────────────────────
OVERLAY_DIR = Path("corpus/overlay")
DOCS_BASE = Path(r"E:\MTech_FinalProject\ai-governance-agent\docs")
PPTX_OUT = DOCS_BASE / "presentation" / "M2b_Overlay_Visualisations.pptx"
DOCX_OUT = DOCS_BASE / "thesis" / "M2b_Overlay_Visualisations.docx"

IMG_HEATMAP = OVERLAY_DIR / "heatmap_coverage.png"
IMG_PRIN = OVERLAY_DIR / "principles_by_framework.png"
IMG_OBL = OVERLAY_DIR / "obligation_by_framework.png"

# ── Colour palette (from existing presentation) ───────────────────────────────
C_NAVY = RGBColor(0x1A, 0x3C, 0x8F)  # primary blue header
C_DARK = RGBColor(0x1E, 0x29, 0x3B)  # dark navy body text
C_CYAN = RGBColor(0x08, 0x91, 0xB2)  # accent cyan
C_BG = RGBColor(0xF8, 0xFA, 0xFC)  # near-white slide bg
C_GRAY = RGBColor(0x64, 0x74, 0x8B)  # caption / muted text
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 1 — PowerPoint
# ═══════════════════════════════════════════════════════════════════════════════


def _add_rect(slide, left, top, width, height, fill_rgb=None, line_rgb=None):
    shape = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    fill = shape.fill
    if fill_rgb:
        fill.solid()
        fill.fore_color.rgb = fill_rgb
    else:
        fill.background()
    line = shape.line
    if line_rgb:
        line.color.rgb = line_rgb
        line.width = Pt(0.5)
    else:
        line.fill.background()
    return shape


def _add_text(
    slide,
    text,
    left,
    top,
    width,
    height,
    font_name="Calibri",
    font_size=18,
    bold=False,
    color=C_DARK,
    align=PP_ALIGN.LEFT,
    wrap=True,
):
    txb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    txb.word_wrap = wrap
    tf = txb.text_frame
    tf.word_wrap = wrap
    para = tf.paragraphs[0]
    para.alignment = align
    run = para.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    return txb


SLIDE_W = 10.0  # inches
SLIDE_H = 5.625  # inches


CHARTS = [
    {
        "section": "18  COMPARATIVE OVERLAY",
        "title": "Rule Coverage Heatmap — Framework × Category",
        "img": IMG_HEATMAP,
        "caption": (
            "Figure 1. Log-scaled heatmap of rule counts across 6 frameworks and 5 categories. "
            "EU AI Act dominates in safety (625 rules) and oversight (117). "
            "log₁p scaling prevents high EU counts from obscuring detail in other frameworks. "
            "Cell values show raw rule counts."
        ),
        "findings": [
            "EU AI Act: 625 safety rules — 26× more than NIST AI RMF (24)",
            "NIST AI RMF: 0 mandatory oversight rules",
            "CAC Algo: 11 autonomy rules — highest among Chinese frameworks",
            "NITI Part 2: 20 ethics rules — strongest ethics coverage outside EU",
        ],
    },
    {
        "section": "18  COMPARATIVE OVERLAY",
        "title": "Ethical Principle Frequency — Per Framework",
        "img": IMG_PRIN,
        "caption": (
            "Figure 2. Stacked bar chart showing how often each of the 10 ethical principles "
            "appears across rules per framework. EU AI Act accounts for the majority of all "
            "principle mentions. Tab10 colour palette; 10 segments per bar."
        ),
        "findings": [
            "Top global principle: safety (441 mentions) > prohibited_practice (335) > privacy (295)",
            "EU AI Act leads in all 10 principles",
            "NIST AI RMF: near-zero principle mentions — consistent with voluntary guidance model",
            "human_oversight: 92 mentions, almost entirely from EU AI Act",
        ],
    },
    {
        "section": "18  COMPARATIVE OVERLAY",
        "title": "Obligation Type Distribution — By Framework",
        "img": IMG_OBL,
        "caption": (
            "Figure 3. Stacked bar chart of obligation types (mandatory / prohibited / "
            "recommended / permitted) per framework. Reveals three distinct regulatory "
            "philosophies: EU command-and-control, NIST voluntary guidance, CAC prohibition-focus."
        ),
        "findings": [
            "EU AI Act: 753 mandatory + 48 prohibited — command-and-control dominance",
            "NIST AI RMF: 1 mandatory / 13 recommended — purely voluntary",
            "CAC Algo: 9 prohibited — highest prohibition ratio among 6 frameworks",
            "NITI: balanced mix of mandatory (8/39) + recommended (12/16) + permitted",
        ],
    },
]


def build_pptx():
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)

    blank_layout = prs.slide_layouts[6]  # completely blank

    # ── Title / Cover slide ───────────────────────────────────────────────────
    slide = prs.slides.add_slide(blank_layout)

    # Background
    _add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, fill_rgb=C_BG)

    # Navy header bar (left strip)
    _add_rect(slide, 0, 0, 0.55, SLIDE_H, fill_rgb=C_NAVY)

    # Cyan accent line
    _add_rect(slide, 0.55, 2.1, 9.2, 0.04, fill_rgb=C_CYAN)

    _add_text(
        slide,
        "M2b — COMPARATIVE OVERLAY",
        0.75,
        1.2,
        8.5,
        0.7,
        font_size=28,
        bold=True,
        color=C_NAVY,
    )

    _add_text(slide, "VISUALISATIONS", 0.75, 1.85, 8.5, 0.55, font_size=22, bold=True, color=C_DARK)

    _add_text(
        slide,
        "Three publication-quality charts derived from overlay.db and rules_enriched.jsonl\n"
        "covering 6 AI governance frameworks × 5 policy categories × 10 ethical principles.",
        0.75,
        2.3,
        8.5,
        0.9,
        font_size=13,
        color=C_GRAY,
    )

    bullets = [
        "Figure 1 — Rule Coverage Heatmap (framework × category, log₁p scale)",
        "Figure 2 — Ethical Principle Frequency stacked bar (10 principles)",
        "Figure 3 — Obligation Type Distribution stacked bar (4 obligation types)",
    ]
    bullet_text = "\n".join(f"  {b}" for b in bullets)
    _add_text(slide, bullet_text, 0.75, 3.3, 8.5, 1.2, font_size=12, color=C_DARK)

    _add_text(
        slide,
        "Scholar: Monif ANWAR  |  IIT Patna  |  M.Tech AI — Milestone M2b  |  2026-05-18",
        0.75,
        4.9,
        8.5,
        0.4,
        font_size=9,
        color=C_GRAY,
    )

    # ── Chart slides (3) ─────────────────────────────────────────────────────
    for chart in CHARTS:
        slide = prs.slides.add_slide(blank_layout)

        # Background
        _add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, fill_rgb=C_BG)

        # Navy top bar
        _add_rect(slide, 0, 0, SLIDE_W, 0.72, fill_rgb=C_NAVY)

        # Section label (white, left)
        _add_text(
            slide,
            chart["section"],
            0.2,
            0.1,
            5.0,
            0.52,
            font_size=10,
            bold=True,
            color=C_WHITE,
            align=PP_ALIGN.LEFT,
        )

        # Slide title (white, right of section label)
        _add_text(
            slide,
            chart["title"],
            0.2,
            0.12,
            9.5,
            0.5,
            font_size=15,
            bold=True,
            color=C_WHITE,
            align=PP_ALIGN.LEFT,
        )

        # Cyan accent line below header
        _add_rect(slide, 0, 0.72, SLIDE_W, 0.03, fill_rgb=C_CYAN)

        # Chart image — centre, below header
        img_left = 0.25
        img_top = 0.82
        img_width = 7.2
        img_height = 3.9
        slide.shapes.add_picture(
            str(chart["img"]),
            Inches(img_left),
            Inches(img_top),
            width=Inches(img_width),
            height=Inches(img_height),
        )

        # Right panel — findings
        panel_left = 7.6
        _add_rect(slide, panel_left - 0.05, 0.82, 2.35, 3.9, fill_rgb=RGBColor(0xEF, 0xF6, 0xFF))

        _add_text(
            slide, "Key findings", panel_left, 0.88, 2.3, 0.3, font_size=9, bold=True, color=C_NAVY
        )

        findings_text = "\n\n".join(f"• {f}" for f in chart["findings"])
        _add_text(
            slide, findings_text, panel_left, 1.22, 2.3, 3.3, font_size=8, color=C_DARK, wrap=True
        )

        # Caption strip at bottom
        _add_rect(slide, 0, 4.75, SLIDE_W, 0.85, fill_rgb=RGBColor(0xE2, 0xE8, 0xF0))
        _add_text(
            slide, chart["caption"], 0.15, 4.8, 9.6, 0.75, font_size=7.5, color=C_GRAY, wrap=True
        )

    prs.save(PPTX_OUT)
    print(f"PPT saved: {PPTX_OUT}")


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2 — Word Document
# ═══════════════════════════════════════════════════════════════════════════════

WORD_CHARTS = [
    {
        "fig_num": "5.1",
        "title": "Rule Coverage Heatmap — Framework × Category",
        "img": IMG_HEATMAP,
        "img_w": DInches(5.8),
        "caption": (
            "Figure 5.1. Log-scaled heatmap showing the number of rules extracted per "
            "framework (columns) and policy category (rows). Cell values are raw rule "
            "counts; colour intensity encodes log₁p(count) using the YlOrRd scale to "
            "prevent the EU AI Act's large safety corpus from obscuring coverage in "
            "other frameworks. EU AI Act dominates in all five categories, particularly "
            "safety (625 rules) and oversight (117 rules)."
        ),
        "body": (
            "The heatmap in Figure 5.1 provides an at-a-glance view of the coverage "
            "asymmetry across the six studied frameworks. The EU AI Act generates "
            "substantially more rules per category than any other framework, a consequence "
            "of its comprehensive, article-level legislative structure. NIST AI RMF "
            "shows modest safety coverage (24 rules) but zero oversight rules, consistent "
            "with its voluntary risk-framework design. NITI Aayog Part 2 stands out for "
            "ethics coverage (20 rules), second only to the EU. CAC Algorithmic "
            "Recommendations leads among Chinese frameworks in autonomy coverage (11 rules), "
            "reflecting its specific mandate to regulate recommendation algorithms."
        ),
    },
    {
        "fig_num": "5.2",
        "title": "Ethical Principle Frequency — Per Framework",
        "img": IMG_PRIN,
        "img_w": DInches(6.0),
        "caption": (
            "Figure 5.2. Stacked bar chart showing the frequency with which each of the "
            "ten canonical ethical principles appears in rules per framework. Ten colour "
            "segments (Tab10 palette) represent: safety, prohibited_practice, privacy, "
            "accountability, bias, transparency, human_oversight, robustness, fairness, "
            "and user_rights."
        ),
        "body": (
            "Figure 5.2 reveals how ethical principles are distributed both within and "
            "across frameworks. The EU AI Act accounts for the largest share of mentions "
            "for all ten principles, reflecting its breadth. Globally, safety (441 mentions), "
            "prohibited_practice (335), and privacy (295) are the most frequently invoked "
            "principles. Human oversight — central to this research — appears 92 times, "
            "almost exclusively in EU AI Act rules, reinforcing the gap analysis finding "
            "that binding oversight obligations are an EU-specific requirement absent in "
            "NIST AI RMF and both CAC frameworks. NIST AI RMF's near-zero principle "
            "mentions confirm its position as a guidance document rather than a "
            "rule-generating instrument."
        ),
    },
    {
        "fig_num": "5.3",
        "title": "Obligation Type Distribution — By Framework",
        "img": IMG_OBL,
        "img_w": DInches(5.8),
        "caption": (
            "Figure 5.3. Stacked bar chart showing the count of rules per obligation type "
            "(mandatory, prohibited, recommended, permitted) for each framework. Colour "
            "encoding: mandatory = red, prohibited = orange, recommended = blue, "
            "permitted = green."
        ),
        "body": (
            "Figure 5.3 makes the regulatory philosophy differences across frameworks "
            "visually explicit. The EU AI Act employs a command-and-control model: "
            "753 mandatory rules plus 48 prohibitions, accounting for 86% of its total "
            "rule corpus. NIST AI RMF presents the opposite extreme — 1 mandatory rule "
            "and 13 recommended practices — a purely voluntary guidance structure. "
            "The CAC frameworks occupy a middle position, combining meaningful mandatory "
            "obligations with notable prohibition counts (CAC Algo: 9 prohibited rules, "
            "the highest prohibition ratio among all six frameworks). NITI Aayog frameworks "
            "blend all four obligation types, reflecting India's mixed principles-plus-"
            "guidance approach. These differences have direct implications for multi-"
            "jurisdictional AI compliance: organisations must satisfy binding EU "
            "obligations and Chinese prohibitions while aligning with US voluntary "
            "guidance simultaneously."
        ),
    },
]


def _heading(doc, text, level):
    para = doc.add_paragraph(text)
    para.style = f"Heading {level}"
    fmt = para.paragraph_format
    fmt.space_before = DPt(12 if level == 1 else 6)
    fmt.space_after = DPt(6)
    for run in para.runs:
        run.font.name = "Arial"
        if level == 1:
            run.font.size = DPt(16)
            run.font.color.rgb = DRGBColor(0x1A, 0x3C, 0x8F)
        elif level == 2:
            run.font.size = DPt(13)
            run.font.color.rgb = DRGBColor(0x1E, 0x29, 0x3B)
    return para


def _body(doc, text):
    para = doc.add_paragraph(text)
    para.style = "Normal"
    fmt = para.paragraph_format
    fmt.space_before = DPt(3)
    fmt.space_after = DPt(6)
    fmt.first_line_indent = DInches(0)
    for run in para.runs:
        run.font.name = "Arial"
        run.font.size = DPt(11)
        run.font.color.rgb = DRGBColor(0x1E, 0x29, 0x3B)
    return para


def _caption(doc, text):
    para = doc.add_paragraph(text)
    para.style = "Normal"
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fmt = para.paragraph_format
    fmt.space_before = DPt(2)
    fmt.space_after = DPt(10)
    for run in para.runs:
        run.font.name = "Arial"
        run.font.size = DPt(9)
        run.font.italic = True
        run.font.color.rgb = DRGBColor(0x64, 0x74, 0x8B)
    return para


def _hr(doc):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    para = doc.add_paragraph()
    pPr = para._p.get_or_add_pPr()  # noqa: N806
    pBdr = OxmlElement("w:pBdr")  # noqa: N806
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "4")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "CBD5E1")
    pBdr.append(bottom)
    pPr.append(pBdr)
    return para


def build_docx():
    doc = Document()

    # Page margins
    section = doc.sections[0]
    section.left_margin = DInches(1.25)
    section.right_margin = DInches(1.25)
    section.top_margin = DInches(1.0)
    section.bottom_margin = DInches(1.0)

    # ── Cover / section header ────────────────────────────────────────────────
    _heading(doc, "Chapter 5 — Policy Parsing and Comparative Overlay", 1)
    _heading(doc, "5.4  Comparative Overlay Visualisations", 2)

    intro = (
        "This section presents three publication-quality visualisations derived from "
        "the comparative overlay database (overlay.db) constructed in Section 5.3 and "
        "the enriched rule corpus (rules_enriched.jsonl) produced in Section 5.2. "
        "The visualisations support the cross-framework gap analysis in Section 5.5 "
        "by making coverage asymmetries, ethical principle distributions, and "
        "obligation-type differences immediately legible at a glance. All charts "
        "were generated using Python (matplotlib 3.9.2, numpy 2.4.5) from live "
        "database queries against the 1,185-rule corpus spanning six frameworks: "
        "EU AI Act, NIST AI RMF, NITI Aayog Parts 1 and 2, CAC Algorithmic "
        "Recommendations, and CAC Deep Synthesis Regulation."
    )
    _body(doc, intro)

    # ── Three chart sections ──────────────────────────────────────────────────
    for i, chart in enumerate(WORD_CHARTS):
        _hr(doc)
        _heading(doc, f"5.4.{i+1}  {chart['title']}", 2)
        _body(doc, chart["body"])

        # Image centred
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = para.add_run()
        run.add_picture(str(chart["img"]), width=chart["img_w"])

        _caption(doc, chart["caption"])

    # ── Summary table ─────────────────────────────────────────────────────────
    _hr(doc)
    _heading(doc, "5.4.4  Summary: Key Comparative Findings", 2)

    summary_intro = (
        "Table 5.1 summarises the most significant quantitative observations from the "
        "three visualisations. These findings directly feed the gap analysis presented "
        "in Section 5.5."
    )
    _body(doc, summary_intro)

    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    hdr_cells = table.rows[0].cells
    for cell, text in zip(
        hdr_cells, ["Framework", "Dominant obligation", "Notable gap"], strict=False
    ):
        cell.text = text
        for para in cell.paragraphs:
            for run in para.runs:
                run.font.bold = True
                run.font.name = "Arial"
                run.font.size = DPt(10)
                run.font.color.rgb = DRGBColor(0xFF, 0xFF, 0xFF)
            cell._tc.get_or_add_tcPr()
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "1A3C8F")
        shd.set(qn("w:val"), "clear")
        cell._tc.get_or_add_tcPr().append(shd)

    rows = [
        ("EU AI Act", "Mandatory (753 rules)", "0 recommended rules — purely prescriptive"),
        ("NIST AI RMF", "Recommended (13 rules)", "1 mandatory rule — entirely voluntary"),
        ("NITI Aayog Pt. 1", "Permitted (9 rules)", "0 oversight rules"),
        ("NITI Aayog Pt. 2", "Permitted (74 rules)", "20 ethics rules — strongest outside EU"),
        ("CAC Algo", "Mandatory (24 rules)", "9 prohibited — highest prohibition ratio"),
        ("CAC Deep Synthesis", "Mandatory (25 rules)", "0 oversight rules — intra-CAC gap"),
    ]
    for fw, obl, gap in rows:
        cells = table.add_row().cells
        cells[0].text = fw
        cells[1].text = obl
        cells[2].text = gap
        for cell in cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.name = "Arial"
                    run.font.size = DPt(9.5)

    doc.add_paragraph()  # spacing after table

    _body(
        doc,
        "The three visualisations collectively demonstrate that AI governance frameworks "
        "differ not only in the volume of rules they generate but in the regulatory "
        "instruments they employ. The EU AI Act's command-and-control architecture, "
        "NIST's voluntary guidance model, India's principles-plus-guidance blend, and "
        "China's prohibition-and-mandatory combination represent four distinct governance "
        "philosophies that produce materially different compliance obligations for AI "
        "systems deployed across jurisdictions.",
    )

    doc.save(DOCX_OUT)
    print(f"DOCX saved: {DOCX_OUT}")


# ── Run both ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    build_pptx()
    build_docx()
    print("\nDone.")
