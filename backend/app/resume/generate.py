"""
Fills resume/template.docx with the site's published profile/experience/
skills/education data (the same shape services.get_portfolio() returns)
and converts the result to PDF via headless LibreOffice
(`soffice --headless --convert-to pdf`). No caching in this pass -- a few
seconds of latency per request is an accepted tradeoff for a rarely-hit,
public endpoint.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from docxtpl import DocxTemplate

TEMPLATE_PATH = Path(__file__).with_name("template.docx")
SOFFICE_TIMEOUT_SECONDS = 60


def render_resume_pdf(portfolio: dict) -> bytes:
    context = {
        "profile": portfolio["profile"],
        "experiences": portfolio["experiences"],
        "skill_groups": portfolio["skill_groups"],
        "education": portfolio["education"],
    }

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        docx_path = tmp_dir / "resume.docx"

        template = DocxTemplate(TEMPLATE_PATH)
        # docxtpl defaults to autoescape=False, which silently corrupts any
        # substituted value containing XML-special characters (&, <, >) --
        # e.g. a skill group titled "Cloud & data" loses the "&" entirely.
        template.render(context, autoescape=True)
        template.save(docx_path)

        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if soffice is None:
            raise RuntimeError("soffice (LibreOffice) is not installed -- cannot convert the resume to PDF")

        subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(tmp_dir), str(docx_path)],
            check=True, capture_output=True, timeout=SOFFICE_TIMEOUT_SECONDS,
        )

        pdf_path = tmp_dir / "resume.pdf"
        if not pdf_path.exists():
            raise RuntimeError("LibreOffice did not produce a PDF")
        return pdf_path.read_bytes()
