import io
import os
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


def _set_cell_border(cell, **kwargs):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "AAAAAA")
        tcBorders.append(el)
    tcPr.append(tcBorders)


def build_docx(ccn, state_code, report_rows, logo_path):
    doc = Document()

    # Narrow margins
    for section in doc.sections:
        section.left_margin   = Inches(0.75)
        section.right_margin  = Inches(0.75)
        section.top_margin    = Inches(0.6)
        section.bottom_margin = Inches(0.6)

    # ── Header — logo contains full INFINITE + Managed by MEDELITE branding ──

    if os.path.exists(logo_path):
        logo_para = doc.add_paragraph()
        logo_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = logo_para.add_run()
        run.add_picture(logo_path, width=Inches(3.5))

    p_snap = doc.add_paragraph()
    p_snap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_snap = p_snap.add_run("FACILITY ASSESSMENT SNAPSHOT")
    run_snap.bold = True
    run_snap.font.size = Pt(14)

    if state_code:
        p_state = doc.add_paragraph()
        p_state.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_state = p_state.add_run(state_code)
        run_state.bold = True
        run_state.font.size = Pt(12)
        p = p_state._p
        pPr = p.get_or_add_pPr()
        pBdr = pPr.find(qn("w:pBdr"))
        if pBdr is not None:
            pPr.remove(pBdr)

    doc.add_paragraph()  # spacer

    # ── Report table ──────────────────────────────────────────────────────────

    table = doc.add_table(rows=len(report_rows), cols=2)
    table.style = "Table Grid"

    for i, (label, value) in enumerate(report_rows):
        row = table.rows[i]
        # Label cell
        cell_label = row.cells[0]
        cell_label.width = Inches(3.0)
        p = cell_label.paragraphs[0]
        run_label = p.add_run(label)
        run_label.bold = True
        run_label.font.size = Pt(9)
        _set_cell_border(cell_label)

        # Value cell
        cell_value = row.cells[1]
        cell_value.width = Inches(3.75)
        p2 = cell_value.paragraphs[0]
        run_value = p2.add_run(str(value))
        run_value.italic = True
        run_value.font.size = Pt(9)
        _set_cell_border(cell_value)

    doc.add_paragraph()  # spacer

    # ── Footer note (no hyperlink in docx — add as plain text) ───────────────
    p_footer = doc.add_paragraph()
    p_footer.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run_footer = p_footer.add_run(
        f"Source: Medicare Care Compare — nursing home/{ccn}"
    )
    run_footer.font.size = Pt(8)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()
