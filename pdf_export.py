import io
import os
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, black, white
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus.flowables import HRFlowable

PINK   = HexColor("#e91e8c")
PURPLE = HexColor("#9c27b0")
GRAY   = HexColor("#cccccc")


def build_pdf(ccn, state_code, report_rows, logo_path, medicare_url):
    facility_name = report_rows[0][1] if report_rows else ""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"Facility Assessment - {facility_name}",
        author="Medelite",
        subject="Facility Assessment Snapshot",
    )

    styles = getSampleStyleSheet()
    story = []

    # ── Header — logo contains full INFINITE + Managed by MEDELITE branding ──

    if os.path.exists(logo_path):
        usable = letter[0] - 1.5 * inch
        logo_img = Image(logo_path, width=252, height=68)
        logo_img.hAlign = "CENTER"
        story.append(logo_img)
    story.append(Spacer(1, 0.15 * inch))

    snapshot_style = ParagraphStyle(
        "Snapshot",
        fontName="Helvetica-Bold",
        fontSize=14,
        alignment=TA_CENTER,
        textColor=black,
        spaceAfter=4,
    )
    state_style = ParagraphStyle(
        "State",
        fontName="Helvetica-Bold",
        fontSize=12,
        alignment=TA_CENTER,
        textColor=black,
        spaceBefore=6,
        spaceAfter=12,
    )
    story.append(Paragraph("FACILITY ASSESSMENT SNAPSHOT", snapshot_style))
    if state_code:
        story.append(Paragraph(state_code, state_style))

    # ── Report table ──────────────────────────────────────────────────────────

    label_style = ParagraphStyle(
        "Label",
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
    )
    value_style = ParagraphStyle(
        "Value",
        fontName="Helvetica-Oblique",
        fontSize=9,
        leading=12,
    )

    table_data = []
    for label, value in report_rows:
        table_data.append([
            Paragraph(label, label_style),
            Paragraph(str(value), value_style),
        ])

    usable_width = letter[0] - 1.5 * inch
    col_widths = [usable_width * 0.45, usable_width * 0.55]

    report_table = Table(table_data, colWidths=col_widths, repeatRows=0)
    report_table.setStyle(TableStyle([
        ("GRID",        (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN",      (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",(0, 0), (-1, -1), 6),
        ("TOPPADDING",  (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [white, HexColor("#f9f9f9")]),
    ]))
    story.append(report_table)
    story.append(Spacer(1, 0.25 * inch))

    # ── Medicare hyperlink ────────────────────────────────────────────────────

    link_style = ParagraphStyle(
        "Link",
        fontName="Helvetica",
        fontSize=8,
        textColor=HexColor("#0000EE"),
    )
    story.append(
        Paragraph(
            f'<a href="{medicare_url}">View on Medicare Care Compare</a>',
            link_style,
        )
    )

    doc.build(story)
    buf.seek(0)
    return buf.read()
