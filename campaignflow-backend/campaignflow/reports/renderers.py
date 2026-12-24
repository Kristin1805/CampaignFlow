import base64
import csv
import io
import os
import re
from decimal import Decimal, InvalidOperation
from xml.sax.saxutils import escape
from django.conf import settings
from .constants import MAX_FILE_BYTES
from .exceptions import ReportLimitExceeded
from campaignflow.exports.utils import normalize_export_value


def numeric(value):
    if isinstance(value, str):
        try:
            number = Decimal(value)
            if number.is_finite():
                return number
        except InvalidOperation:
            pass
    return value


def tables(payload):
    for section in payload["sections"]:
        for table in section["tables"]:
            yield section["title"], table


def rows(table):
    for row in table["rows"]:
        yield [numeric(value) if index in table["numeric"] else value for index, value in enumerate(row)]


def write_csv(stream, payload):
    buffer = io.TextIOWrapper(stream, encoding="utf-8-sig", newline="", write_through=True)
    try:
        writer = csv.writer(buffer)
        writer.writerow(["Section", "Table", "Row", "Field", "Value"])
        for key, value in payload["meta"].items():
            writer.writerow(["Metadata", "Report", 1, key, normalize_export_value(value)])
        for section, table in tables(payload):
            for i, row in enumerate(rows(table), 1):
                for key, value in zip(table["columns"], row):
                    writer.writerow([normalize_export_value(section), normalize_export_value(table["title"]), i, normalize_export_value(key), normalize_export_value(value)])
    finally:
        buffer.flush()
        buffer.detach()


def write_xlsx(stream, payload):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference
    from openpyxl.drawing.image import Image
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    book = Workbook()
    meta = book.active
    meta.title = "Report"
    accent = payload["meta"]["primary_color"].lstrip("#")
    dark = int(accent[:2], 16)*.299 + int(accent[2:4], 16)*.587 + int(accent[4:], 16)*.114 < 145

    def add(sheet, values, header=False):
        row_number = sheet.max_row + 1 if sheet.cell(sheet.max_row, 1).value is not None else sheet.max_row
        for index, value in enumerate(values, 1):
            cell = sheet.cell(row_number, index)
            cell.value = normalize_export_value(value, xlsx=True)
            if isinstance(cell.value, str):
                cell.data_type = "s"
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if header:
                cell.fill = PatternFill("solid", fgColor=accent)
                cell.font = Font(bold=True, color="FFFFFF" if dark else "17202A")

    add(meta, ["Field", "Value"], True)
    for key, value in payload["meta"].items():
        add(meta, [key, value])
    meta.column_dimensions["A"].width = 30
    meta.column_dimensions["B"].width = 90
    if payload["logo_png"]:
        image = Image(io.BytesIO(base64.b64decode(payload["logo_png"])))
        meta.add_image(image, "D2")
    for section, table in tables(payload):
        name = re.sub(r'[\\/*?:\[\]]', "-", section + " - " + table["title"])[:28]
        sheet = book.create_sheet(name)
        add(sheet, table["columns"], True)
        for row in rows(table):
            add(sheet, row)
        sheet.freeze_panes = "B2"
        sheet.auto_filter.ref = sheet.dimensions
        for i in range(len(table["columns"])):
            sheet.column_dimensions[get_column_letter(i+1)].width = 35 if i == 0 else 24
        if table["chart"] and sheet.max_row > 1:
            chart = BarChart()
            chart.title = table["title"]
            chart.display_blanks = "gap"
            chart.add_data(Reference(sheet, min_col=2, min_row=1, max_row=sheet.max_row), titles_from_data=True)
            chart.set_categories(Reference(sheet, min_col=1, min_row=2, max_row=sheet.max_row))
            sheet.add_chart(chart, "E2")
    book.save(stream)


def write_pdf(stream, payload):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, Image, KeepTogether
    from reportlab.graphics.shapes import Drawing, Rect, String
    path = getattr(settings, "REPORT_PDF_FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    bold = getattr(settings, "REPORT_PDF_BOLD_FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    pdfmetrics.registerFont(TTFont("ReportRegular", path))
    pdfmetrics.registerFont(TTFont("ReportBold", bold))
    accent = colors.HexColor(payload["meta"]["primary_color"])
    contrast = colors.white if (accent.red*.299 + accent.green*.587 + accent.blue*.114) < .57 else colors.HexColor("#17202A")
    body = ParagraphStyle("ReportBody", fontName="ReportRegular", fontSize=8, leading=11, splitLongWords=True)
    header = ParagraphStyle("ReportHeader", parent=body, fontName="ReportBold", textColor=contrast)
    title = ParagraphStyle("ReportTitle", parent=body, fontName="ReportBold", fontSize=23, leading=28, textColor=accent)
    heading = ParagraphStyle("ReportHeading", parent=body, fontName="ReportBold", fontSize=13, leading=17, spaceBefore=12, spaceAfter=7, keepWithNext=True)
    sub = ParagraphStyle("ReportSubheading", parent=body, fontName="ReportBold", spaceBefore=7, spaceAfter=4, keepWithNext=True)
    def p(value, style=body):
        return Paragraph(escape("" if value is None else str(value)).replace("\n", "<br/>"), style)
    doc = SimpleDocTemplate(stream, pagesize=landscape(A4), leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=42, title=payload["meta"]["name"])
    story = []
    if payload["logo_png"]:
        logo = Image(io.BytesIO(base64.b64decode(payload["logo_png"])))
        logo._restrictSize(180, 60)
        logo.hAlign = "LEFT"
        story.extend([logo, Spacer(1, 8)])
    meta = payload["meta"]
    story.extend([p(meta["brand_name"]), p(meta["name"], title), p(f'{meta["date_from"]} – {meta["date_to"]} | {meta["timezone"]}'), p("Captured: " + meta["captured_at"]), Spacer(1, 6), p(meta["notes"])])
    for section in payload["sections"]:
        story.append(p(section["title"], heading))
        for table in section["tables"]:
            story.append(p(table["title"], sub))
            values = [[p(col, header) for col in table["columns"]]] + [[p(v) for v in row] for row in table["rows"]]
            if len(values) == 1:
                story.append(p("No data in the selected scope."))
                continue
            t = Table(values, colWidths=[doc.width / len(table["columns"])]*len(table["columns"]), repeatRows=1, splitByRow=True, splitInRow=True)
            t.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), accent), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F2F4F7")]), ("VALIGN", (0,0), (-1,-1), "TOP"), ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5)]))
            story.append(t)
            if table["chart"] and table["rows"]:
                vals = [(r[0], numeric(r[1])) for r in table["rows"]]
                if all(isinstance(v, (int,float,Decimal)) and v >= 0 for _,v in vals):
                    top = max(float(v) for _,v in vals) or 1
                    if len(vals) > 12:
                        vals = [vals[round(i * (len(vals)-1)/11)] for i in range(12)]
                        story.append(p("Chart: 12 evenly spaced periods; full values are in the table."))
                    drawing = Drawing(doc.width, 120)
                    step = doc.width / len(vals)
                    for i,(label,v) in enumerate(vals):
                        h = 75 * float(v)/top
                        drawing.add(Rect(i*step+4, 25, max(1,step-10), h, fillColor=accent, strokeColor=None))
                        drawing.add(String(i*step+4, 12, str(label), fontName="ReportRegular", fontSize=6))
                    story.append(drawing)
    def footer(canvas, document):
        canvas.setFont("ReportRegular", 8)
        canvas.drawRightString(document.pagesize[0]-36, 22, f"CampaignFlow | {document.page}")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def render(stream, payload, format):
    {"pdf": write_pdf, "xlsx": write_xlsx, "csv": write_csv}[format](stream, payload)
    stream.seek(0, os.SEEK_END)
    if not 0 < stream.tell() <= MAX_FILE_BYTES:
        raise ReportLimitExceeded("Report file size limit exceeded.")
    stream.seek(0)
