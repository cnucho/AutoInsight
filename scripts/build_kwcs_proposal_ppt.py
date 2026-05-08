from __future__ import annotations

import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt


INPUT_MD = Path(r"D:\applications\kwcs-qc\docs\KWCS_QC_Proposal_Presentation_RFP_Refined_v5_narrative_outline.md")
OUTPUT_PPTX = Path(r"D:\applications\kwcs-qc\docs\KWCS_QC_Proposal_Presentation_RFP_Refined_v6_generated.pptx")


TITLE_COLOR = RGBColor(27, 54, 93)
ACCENT = RGBColor(35, 78, 165)
TEXT = RGBColor(40, 52, 71)
MUTED = RGBColor(94, 107, 130)
BG = RGBColor(245, 247, 250)
WHITE = RGBColor(255, 255, 255)
LIGHT = RGBColor(227, 235, 245)


def parse_md(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()
    sections: list[dict] = []
    current: dict | None = None

    slide_re = re.compile(r"^##\s+(Slide\s+\d+\..+)$")

    for line in lines:
        m = slide_re.match(line)
        if m:
            if current:
                sections.append(current)
            current = {"title": m.group(1).strip(), "lines": []}
            continue
        if current is not None:
            current["lines"].append(line.rstrip())

    if current:
        sections.append(current)
    return sections


def clean_lines(lines: list[str]):
    bullets: list[tuple[int, str]] = []
    links: list[tuple[str, str]] = []

    link_pattern = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")

    for raw in lines:
        if not raw.strip():
            continue
        if raw.startswith("- "):
            text = raw[2:].strip()
            bullets.append((0, text))
        elif raw.startswith("  - "):
            text = raw[4:].strip()
            bullets.append((1, text))
        elif raw.startswith("    - "):
            text = raw[6:].strip()
            bullets.append((2, text))
        else:
            continue

    kept: list[tuple[int, str]] = []
    for level, text in bullets:
        matches = link_pattern.findall(text)
        if matches and ("HTML" in text or "제시" in text):
            for label, url in matches:
                links.append((label, url))
        else:
            kept.append((level, text))
    return kept, links


def add_background(slide, slide_width):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG

    top = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE, 0, 0, slide_width, Inches(0.55))
    top.fill.solid()
    top.fill.fore_color.rgb = ACCENT
    top.line.fill.background()


def add_title(slide, title: str):
    box = slide.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(11.2), Inches(0.55))
    tf = box.text_frame
    tf.clear()
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = title
    r.font.name = "Malgun Gothic"
    r.font.size = Pt(26)
    r.font.bold = True
    r.font.color.rgb = WHITE


def add_bullet_panel(slide, title: str, bullets: list[tuple[int, str]], links: list[tuple[str, str]]):
    panel = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(1.15), Inches(11.25), Inches(5.8))
    panel.fill.solid()
    panel.fill.fore_color.rgb = WHITE
    panel.line.color.rgb = LIGHT

    tx = slide.shapes.add_textbox(Inches(0.9), Inches(1.45), Inches(10.5), Inches(4.7))
    tf = tx.text_frame
    tf.word_wrap = True
    tf.clear()

    first = True
    for level, text in bullets:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.text = text
        p.level = min(level, 2)
        p.font.name = "Malgun Gothic"
        p.font.size = Pt(20 if level == 0 else 16)
        p.font.bold = level == 0
        p.font.color.rgb = TITLE_COLOR if level == 0 else TEXT
        p.space_after = Pt(7 if level == 0 else 3)
        p.bullet = True

    if links:
        link_box = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(6.15), Inches(10.5), Inches(0.5))
        link_box.fill.solid()
        link_box.fill.fore_color.rgb = RGBColor(240, 245, 252)
        link_box.line.color.rgb = RGBColor(210, 221, 237)

        t = slide.shapes.add_textbox(Inches(1.05), Inches(6.22), Inches(10.2), Inches(0.3))
        tf2 = t.text_frame
        tf2.clear()
        p = tf2.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        p.space_after = 0
        p.text = "보조자료: "
        p.font.name = "Malgun Gothic"
        p.font.size = Pt(12)
        p.font.bold = True
        p.font.color.rgb = MUTED

        for idx, (label, url) in enumerate(links):
            run = p.add_run()
            if idx > 0:
                run.text = " | "
                run.font.color.rgb = MUTED
                run.font.size = Pt(12)
                run.font.name = "Malgun Gothic"
                run = p.add_run()
            run.text = label
            run.font.name = "Malgun Gothic"
            run.font.size = Pt(12)
            run.font.bold = True
            run.font.color.rgb = ACCENT
            run.hyperlink.address = "file:///" + url.replace("\\", "/").lstrip("/")


def add_footer(slide, idx: int):
    box = slide.shapes.add_textbox(Inches(10.6), Inches(6.75), Inches(1.1), Inches(0.2))
    tf = box.text_frame
    tf.clear()
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    r = p.add_run()
    r.text = f"{idx}"
    r.font.name = "Malgun Gothic"
    r.font.size = Pt(10)
    r.font.color.rgb = MUTED


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank = prs.slide_layouts[6]
    sections = parse_md(INPUT_MD)

    for idx, section in enumerate(sections, start=1):
        slide = prs.slides.add_slide(blank)
        add_background(slide, prs.slide_width)
        bullets, links = clean_lines(section["lines"])
        add_title(slide, section["title"])
        add_bullet_panel(slide, section["title"], bullets, links)
        add_footer(slide, idx)

    prs.save(OUTPUT_PPTX)
    print(str(OUTPUT_PPTX))


if __name__ == "__main__":
    build()
