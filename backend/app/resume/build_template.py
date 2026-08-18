"""
One-time authoring script that builds resume/template.docx from scratch
with python-docx, writing Jinja2 placeholders (docxtpl's templating
syntax) as plain text. Not run at request time -- run manually whenever
the template layout needs to change, and commit the resulting .docx.

Usage:
    backend/.venv/Scripts/python -m app.resume.build_template

Placeholders map 1:1 to the dict services.get_portfolio() already returns
(profile / experiences / skill_groups / education), so
app/resume/generate.py can pass that dict straight to docxtpl.
"""

from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor

OUTPUT_PATH = Path(__file__).with_name("template.docx")

INK = RGBColor(0x16, 0x13, 0x0F)
MUTED = RGBColor(0x6B, 0x63, 0x58)
EMBER = RGBColor(0xC8, 0x4A, 0x24)


def add_run(paragraph, text, *, bold=False, italic=False, size=10, color=INK, font="Calibri"):
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.name = font
    return run


def section_heading(document, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(16)
    paragraph.paragraph_format.space_after = Pt(4)
    add_run(paragraph, text.upper(), bold=True, size=11, color=EMBER)
    border = document.add_paragraph()
    border.paragraph_format.space_after = Pt(6)
    border.paragraph_format.space_before = Pt(0)
    pPr = border._p.get_or_add_pPr()
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:color"), "C84A24")
    pBdr.append(bottom)
    pPr.append(pBdr)


def build() -> None:
    document = Document()
    for section in document.sections:
        section.top_margin = Pt(36)
        section.bottom_margin = Pt(36)
        section.left_margin = Pt(50)
        section.right_margin = Pt(50)

    name = document.add_paragraph()
    add_run(name, "{{ profile.name }}", bold=True, size=24, color=INK, font="Georgia")

    role = document.add_paragraph()
    role.paragraph_format.space_after = Pt(8)
    add_run(role, "{{ profile.role }}", size=12, color=EMBER, italic=True)

    contact = document.add_paragraph()
    contact.paragraph_format.space_after = Pt(4)
    add_run(contact, "{{ profile.location }}  ·  {{ profile.email }}  ·  {{ profile.availability }}", size=9, color=MUTED)

    summary = document.add_paragraph()
    add_run(summary, "{{ profile.headline }}", bold=True, size=11)
    body = document.add_paragraph()
    add_run(body, "{{ profile.summary }}", size=10, color=MUTED)

    section_heading(document, "Experience")
    loop_start = document.add_paragraph()
    add_run(loop_start, "{% for e in experiences %}", size=1, color=RGBColor(0xFF, 0xFF, 0xFF))

    role_line = document.add_paragraph()
    add_run(role_line, "{{ e.role }} — {{ e.company }}", bold=True, size=11)
    add_run(role_line, "   {{ e.period }} · {{ e.location }}", size=9, color=MUTED)

    exp_summary = document.add_paragraph()
    exp_summary.paragraph_format.space_after = Pt(2)
    add_run(exp_summary, "{{ e.summary }}", size=10)

    achievement_loop_start = document.add_paragraph()
    add_run(achievement_loop_start, "{% for a in e.achievements %}", size=1, color=RGBColor(0xFF, 0xFF, 0xFF))
    bullet = document.add_paragraph(style="List Bullet")
    add_run(bullet, "{{ a }}", size=10)
    achievement_loop_end = document.add_paragraph()
    add_run(achievement_loop_end, "{% endfor %}", size=1, color=RGBColor(0xFF, 0xFF, 0xFF))

    tech_line = document.add_paragraph()
    tech_line.paragraph_format.space_after = Pt(10)
    add_run(tech_line, "{{ e.technologies|join(', ') }}", size=9, color=MUTED, italic=True)

    loop_end = document.add_paragraph()
    add_run(loop_end, "{% endfor %}", size=1, color=RGBColor(0xFF, 0xFF, 0xFF))

    section_heading(document, "Skills")
    skill_loop_start = document.add_paragraph()
    add_run(skill_loop_start, "{% for g in skill_groups %}", size=1, color=RGBColor(0xFF, 0xFF, 0xFF))
    skill_line = document.add_paragraph()
    skill_line.paragraph_format.space_after = Pt(4)
    add_run(skill_line, "{{ g.title }}: ", bold=True, size=10)
    add_run(skill_line, "{{ g.skills|join(', ') }}", size=10, color=MUTED)
    skill_loop_end = document.add_paragraph()
    add_run(skill_loop_end, "{% endfor %}", size=1, color=RGBColor(0xFF, 0xFF, 0xFF))

    section_heading(document, "Education")
    edu_loop_start = document.add_paragraph()
    add_run(edu_loop_start, "{% for ed in education %}", size=1, color=RGBColor(0xFF, 0xFF, 0xFF))
    edu_line = document.add_paragraph()
    add_run(edu_line, "{{ ed.qualification }} — {{ ed.institution }}", bold=True, size=10)
    add_run(edu_line, "   {{ ed.period }}", size=9, color=MUTED)
    edu_detail = document.add_paragraph()
    edu_detail.paragraph_format.space_after = Pt(8)
    add_run(edu_detail, "{{ ed.detail }}", size=9, color=MUTED)
    edu_loop_end = document.add_paragraph()
    add_run(edu_loop_end, "{% endfor %}", size=1, color=RGBColor(0xFF, 0xFF, 0xFF))

    document.save(OUTPUT_PATH)
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    build()
