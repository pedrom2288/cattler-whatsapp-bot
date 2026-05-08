"""
Convierte archivos CSV a PDF usando ReportLab.

El PDF generado tiene:
- Titulo con el nombre del reporte
- Fecha de generacion
- Tabla con headers estilizados (color de fondo, negrita)
- Filas alternadas para legibilidad
- Auto-ajuste de tamanio de fuente segun cantidad de columnas
- Orientacion landscape cuando hay muchas columnas
"""

import csv
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
)


# Paleta consistente con los estilos de antes en XLSX
HEADER_BG = colors.HexColor("#305496")
HEADER_FG = colors.white
ROW_ALT_BG = colors.HexColor("#F2F6FC")
GRID_COLOR = colors.HexColor("#B4C6E7")


def csv_to_pdf(csv_path: Path, report_title: str = "Reporte", establishment: str = "") -> Path:
    """
    Convierte un CSV a PDF estilizado.
    Decide orientacion (portrait/landscape) segun cantidad de columnas.

    Args:
        csv_path: ruta del archivo CSV a convertir
        report_title: titulo del reporte (aparece en el encabezado)
        establishment: nombre del establecimiento (aparece arriba del titulo, opcional)

    Retorna el Path del nuevo archivo pdf.
    """
    csv_path = Path(csv_path)
    pdf_path = csv_path.with_suffix(".pdf")

    # Leer y parsear el CSV
    rows = _read_csv(csv_path)
    if not rows:
        # CSV vacio: generamos un PDF minimo indicandolo
        rows = [["Sin datos"]]

    num_cols = len(rows[0])

    # Orientacion landscape cuando hay muchas columnas para que no se aplaste
    use_landscape = num_cols > 6
    page_size = landscape(A4) if use_landscape else A4

    # Construir documento
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=page_size,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=report_title,
        author="Cattler Bot",
    )

    story = []
    story.extend(_build_header(report_title, establishment))
    story.append(_build_table(rows, num_cols))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)

    return pdf_path


def _read_csv(csv_path: Path) -> list[list[str]]:
    """Lee el CSV detectando el delimitador."""
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;|\t")
            delimiter = dialect.delimiter
        except csv.Error:
            delimiter = ","

    rows = []
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=delimiter)
        for row in reader:
            # Limpiar whitespace extremo por celda
            rows.append([c.strip() for c in row])
    return rows


def _build_header(title: str, establishment: str = "") -> list:
    """Devuelve los elementos de cabecera del PDF (establecimiento + titulo + fecha)."""
    styles = getSampleStyleSheet()

    establishment_style = ParagraphStyle(
        name="Establishment",
        parent=styles["Normal"],
        fontSize=10,
        fontName="Helvetica-Bold",
        textColor=colors.grey,
        spaceAfter=2,
    )
    title_style = ParagraphStyle(
        name="ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=HEADER_BG,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        name="ReportSubtitle",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.grey,
        spaceAfter=12,
    )

    date_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    elements = []
    if establishment:
        elements.append(Paragraph(establishment.upper(), establishment_style))
    elements.append(Paragraph(title, title_style))
    elements.append(Paragraph(f"Generado el {date_str}", subtitle_style))
    elements.append(Spacer(1, 4))
    return elements


def _build_table(rows: list[list[str]], num_cols: int) -> Table:
    """Construye la tabla con estilo."""
    # Ajustar tamanio de fuente segun cantidad de columnas
    if num_cols <= 5:
        font_size = 9
    elif num_cols <= 8:
        font_size = 8
    elif num_cols <= 12:
        font_size = 7
    else:
        font_size = 6

    # Envolver contenido largo con Paragraph para que haga wrap automatico
    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle(
        name="Cell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=font_size,
        leading=font_size + 2,
    )
    header_cell_style = ParagraphStyle(
        name="HeaderCell",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=font_size,
        textColor=colors.white,
        leading=font_size + 2,
        alignment=1,  # centrado
    )

    # Convertir todas las celdas a Paragraph para auto-wrap
    data = []
    for i, row in enumerate(rows):
        if i == 0:
            data.append([Paragraph(_escape(c), header_cell_style) for c in row])
        else:
            data.append([Paragraph(_escape(c), cell_style) for c in row])

    table = Table(data, repeatRows=1, splitByRow=True)

    # Estilos
    style_cmds = [
        # Header
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), HEADER_FG),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        # Grid
        ("GRID", (0, 0), (-1, -1), 0.3, GRID_COLOR),
        # Padding
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]

    # Filas alternadas (solo en cuerpo, no en header)
    for i in range(1, len(data)):
        if i % 2 == 0:
            style_cmds.append(("BACKGROUND", (0, i), (-1, i), ROW_ALT_BG))

    table.setStyle(TableStyle(style_cmds))
    return table


def _escape(text: str) -> str:
    """Escapa caracteres especiales de ReportLab en paragraphs."""
    if text is None:
        return ""
    text = str(text)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _footer(canvas, doc):
    """Footer con numero de pagina."""
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawRightString(
        doc.pagesize[0] - 15 * mm,
        10 * mm,
        f"Pagina {doc.page}",
    )
    canvas.drawString(
        15 * mm,
        10 * mm,
        "Reporte Cattler - generado automaticamente",
    )
    canvas.restoreState()


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Uso: python converter.py <archivo.csv> [titulo] [establecimiento]")
        sys.exit(1)

    src = Path(sys.argv[1])
    title = sys.argv[2] if len(sys.argv) > 2 else "Reporte"
    establishment = sys.argv[3] if len(sys.argv) > 3 else ""
    out = csv_to_pdf(src, title, establishment)
    print(f"Generado: {out}")
