"""تولید خروجی CSV / Excel / PDF (با پشتیبانی کامل فارسی و راست‌چین)."""
import csv
import io

import arabic_reshaper
from bidi.algorithm import get_display
from django.http import HttpResponse


def _cell(value) -> str:
    if value is None:
        return ""
    if hasattr(value, "name") and hasattr(value, "model"):  # enum
        return str(getattr(value, "name", value))
    return str(value)


def export_csv(rows: list[list], headers: list[str], filename: str) -> HttpResponse:
    """خروجی CSV با BOM برای نمایش صحیح در اکسل."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
    response.write("\ufeff")  # BOM
    writer = csv.writer(response)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_cell(v) for v in row])
    return response


def export_xlsx(rows: list[list], headers: list[str], filename: str,
                sheet_name: str = "گزارش") -> HttpResponse:
    """خروجی اکسل راست‌چین."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_name[:30]
    sheet.sheet_view.rightToLeft = True

    header_fill = PatternFill("solid", fgColor="0D6B57")
    header_font = Font(color="FFFFFF", bold=True, name="Vazirmatn")
    center = Alignment(horizontal="center", vertical="center")

    for col, header in enumerate(headers, start=1):
        cell = sheet.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center

    for row_idx, row in enumerate(rows, start=2):
        for col_idx, value in enumerate(row, start=1):
            cell = sheet.cell(row=row_idx, column=col, value=_cell(value))
            cell.alignment = center

    # عرض ستون‌ها
    for col in range(1, len(headers) + 1):
        sheet.column_dimensions[sheet.cell(row=1, column=col).column_letter].width = 22

    buffer = io.BytesIO()
    workbook.save(buffer)
    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
    return response


def export_pdf(rows: list[list], headers: list[str], filename: str,
               title: str = "گزارش") -> HttpResponse:
    """خروجی PDF فارسی با reportlab + reshaper + bidi + فونت وزیرمتن."""
    from django.conf import settings
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font_path = settings.BASE_DIR / "assets" / "fonts" / "Vazirmatn-Regular.ttf"
    pdfmetrics.registerFont(TTFont("Vazir", str(font_path)))

    def rtl(text) -> str:
        return get_display(arabic_reshaper.reshape(str(text)))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), title=title)
    styles = {
        "title": ParagraphStyle(
            "title", fontName="Vazir", fontSize=15, alignment=1,
            textColor=colors.HexColor("#0D6B57"), spaceAfter=14,
        ),
        "cell": ParagraphStyle("cell", fontName="Vazir", fontSize=8, alignment=1,
                               leading=12),
    }

    story = [Paragraph(rtl(f"{title} — فروشگاه ایمان"), styles["title"])]

    data = [[Paragraph(rtl(h), styles["cell"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(rtl(_cell(v)), styles["cell"]) for v in row])

    table = Table(data, colWidths=[(doc.width / max(1, len(headers)))] * len(headers))
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0D6B57")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F7F5")]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)

    doc.build(story)
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}.pdf"'
    return response


def build_export_response(export_format: str, rows, headers, filename, title="گزارش"):
    """مسیریابی فرمت خروجی."""
    if export_format == "xlsx":
        return export_xlsx(rows, headers, filename, sheet_name=title)
    if export_format == "pdf":
        return export_pdf(rows, headers, filename, title)
    return export_csv(rows, headers, filename)
