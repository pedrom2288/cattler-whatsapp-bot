"""
Convierte un XLSX multi-hoja (formato FieldData) a un PDF unico con secciones
bien separadas: cada hoja del XLSX queda en su propia pagina, agrupadas por
categoria con paginas separadoras.

Estructura del PDF:
  - Pagina 1: Portada general (titulo + establecimiento + fecha)
  - Para cada categoria con datos:
      - Pagina separadora de categoria (titulo grande centrado)
      - Para cada hoja con datos en esa categoria:
          - 1+ pagina(s) con la hoja completa
"""

from pathlib import Path
from datetime import datetime
from openpyxl import load_workbook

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
    PageBreak,
)
from reportlab.platypus.flowables import Flowable


# Mapeo de hojas a categorias.
SHEET_CATEGORY = {
    # GANADEROS
    "Tipo de Animales": "Ganaderos",
    "Animales por Potrero": "Ganaderos",
    "Animales por Potrero Detallado": "Ganaderos",
    "Movimientos Ganaderos": "Ganaderos",
    "Cambios de Potreros": "Ganaderos",
    "Pesajes": "Ganaderos",
    "Tactos": "Ganaderos",
    "Tratamientos": "Ganaderos",
    # OTROS
    "Raciones Cosechadas": "Otros",
    "Heladas": "Otros",
    "Novedades": "Otros",
    "Lluvia": "Otros",
    "Insumos": "Otros",
    "Finanzas": "Otros",
    # TAREAS
    "Tareas Generales": "Tareas",
    "Tratamientos Sanitarios": "Tareas",
    "Órdenes de Siembra": "Tareas",
    "Órdenes de Pulverización": "Tareas",
    "Órdenes de Fertilización": "Tareas",
    # AGRICULTURA
    "Actividades Agrícolas": "Agricultura",
    "Siembras": "Agricultura",
    "Fertilizaciones": "Agricultura",
    "Pulverizaciones": "Agricultura",
    "Cosechas": "Agricultura",
    "Riegos": "Agricultura",
    "Monitoreos": "Agricultura",
    "Otras Labores": "Agricultura",
}

CATEGORY_ORDER = ["Ganaderos", "Otros", "Tareas", "Agricultura"]

# Hojas a excluir del PDF aunque tengan datos. Para agregar o sacar de la lista,
# usar el nombre exacto como aparece en el XLSX (case-sensitive, con tildes).
EXCLUDED_SHEETS = {
    "Raciones Cosechadas",
}

# Paleta
HEADER_BG = colors.HexColor("#305496")
HEADER_FG = colors.white
ROW_ALT_BG = colors.HexColor("#F2F6FC")
GRID_COLOR = colors.HexColor("#B4C6E7")
CATEGORY_COLOR = colors.HexColor("#1F3864")
CATEGORY_BG = colors.HexColor("#E8EEF7")

# Margenes
MARGIN_LEFT = 15 * mm
MARGIN_RIGHT = 15 * mm
MARGIN_TOP = 18 * mm
MARGIN_BOTTOM = 20 * mm


class _PageContextTracker(Flowable):
    """
    Flowable invisible que registra en que pagina arranca cada hoja/categoria.
    Como el split de tablas en multiples paginas se decide en runtime,
    necesitamos ejecutarse durante el render para saber el page number real.
    """

    def __init__(self, registry: dict, key: str, value: tuple):
        super().__init__()
        self.registry = registry
        self.key = key
        self.value = value
        self.width = 0
        self.height = 0

    def draw(self):
        # El page number actual lo da self.canv.getPageNumber()
        page_num = self.canv.getPageNumber()
        self.registry[page_num] = self.value


def xlsx_to_pdf(xlsx_path: Path, report_title: str = "Resumen Semanal", establishment: str = "") -> Path:
    """
    Convierte un XLSX multi-hoja a PDF con cada hoja en su propia pagina.

    Estrategia de 2 pasadas:
      1. Primera pasada: construir el PDF y registrar en page_context que
         pagina arranca cada hoja/categoria.
      2. Segunda pasada: construir el PDF de nuevo, ahora con el footer
         conociendo todo el mapeo de paginas.
    """
    xlsx_path = Path(xlsx_path)
    pdf_path = xlsx_path.with_suffix(".pdf")

    wb = load_workbook(str(xlsx_path), data_only=True)
    sheets_with_data = _extract_non_empty_sheets(wb)

    by_category: dict[str, list[tuple[str, list[list]]]] = {cat: [] for cat in CATEGORY_ORDER}
    for sheet_name, rows in sheets_with_data:
        category = SHEET_CATEGORY.get(sheet_name, "Otros")
        by_category.setdefault(category, []).append((sheet_name, rows))

    max_cols = max((len(rows[0]) for _, rows in sheets_with_data), default=1)
    use_landscape = max_cols > 6
    page_size = landscape(A4) if use_landscape else A4

    # PASADA 1: descubrir el mapeo pagina -> (categoria, hoja)
    page_context_pass1: dict[int, tuple[str, str]] = {}
    _build_pdf(
        pdf_path=pdf_path,
        page_size=page_size,
        report_title=report_title,
        establishment=establishment,
        sheets_with_data=sheets_with_data,
        by_category=by_category,
        page_context=page_context_pass1,
        footer_lookup={},
    )

    # PASADA 2: construir el PDF definitivo con el footer correcto.
    # Convertimos el registro en un lookup que para cada pagina sepa
    # cual es el "ultimo contexto seteado" (range-based lookup).
    footer_lookup = _expand_page_context(page_context_pass1)

    _build_pdf(
        pdf_path=pdf_path,
        page_size=page_size,
        report_title=report_title,
        establishment=establishment,
        sheets_with_data=sheets_with_data,
        by_category=by_category,
        page_context={},  # ya no necesitamos registrar en pasada 2
        footer_lookup=footer_lookup,
    )

    return pdf_path


def _expand_page_context(registry: dict[int, tuple[str, str]]) -> dict[int, tuple[str, str]]:
    """
    Toma un dict {page_num: (category, sheet)} con marcas en algunas paginas
    y lo expande para que cada pagina tenga su contexto (forward-fill).

    Ej: {2: ("Ganaderos", ""), 3: ("Ganaderos", "Tipo")} -> 
        {2: ("Ganaderos", ""), 3: ("Ganaderos", "Tipo"), 4: ("Ganaderos", "Tipo"), ...}
    """
    if not registry:
        return {}

    max_page = max(registry.keys())
    expanded = {}
    last = ("", "")
    for page in range(1, max_page + 1):
        if page in registry:
            last = registry[page]
        expanded[page] = last
    return expanded


def _build_pdf(
    pdf_path: Path,
    page_size,
    report_title: str,
    establishment: str,
    sheets_with_data: list,
    by_category: dict,
    page_context: dict,
    footer_lookup: dict,
):
    """Construye el PDF. Si page_context se pasa, los flowables registran su pagina ahi."""
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=page_size,
        leftMargin=MARGIN_LEFT,
        rightMargin=MARGIN_RIGHT,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=report_title,
        author="Cattler Bot",
    )

    story = []
    story.extend(_build_cover(report_title, establishment, sheets_with_data))

    if not sheets_with_data:
        story.append(Spacer(1, 30 * mm))
        story.append(_build_no_activity_message())
    else:
        for category in CATEGORY_ORDER:
            sheets = by_category.get(category, [])
            if not sheets:
                continue

            story.append(PageBreak())
            if page_context is not None:
                story.append(_PageContextTracker(page_context, "category_start", (category, "")))
            story.extend(_build_category_separator(category, sheets))

            for sheet_name, rows in sheets:
                story.append(PageBreak())
                if page_context is not None:
                    story.append(_PageContextTracker(page_context, "sheet_start", (category, sheet_name)))
                story.append(_build_sheet_title(sheet_name, category, len(rows) - 1))
                story.append(Spacer(1, 4 * mm))
                story.append(_build_table(rows))

    # Closure para que el footer pueda leer el lookup correcto
    def footer_with_context(canvas, doc):
        _footer(canvas, doc, footer_lookup)

    doc.build(story, onFirstPage=footer_with_context, onLaterPages=footer_with_context)


def _extract_non_empty_sheets(wb) -> list[tuple[str, list[list]]]:
    """Devuelve solo las hojas que tienen filas de datos (no solo header) y no estan excluidas."""
    result = []
    for sheet_name in wb.sheetnames:
        if sheet_name in EXCLUDED_SHEETS:
            continue

        ws = wb[sheet_name]
        if ws.max_row <= 1:
            continue

        all_rows = [list(row) for row in ws.iter_rows(values_only=True)]
        if not all_rows:
            continue

        header = all_rows[0]
        data_rows = all_rows[1:]
        non_empty_data = [r for r in data_rows if any(cell not in (None, "") for cell in r)]

        if non_empty_data:
            cleaned = [[_format_cell(c) for c in row] for row in [header] + non_empty_data]
            result.append((sheet_name, cleaned))

    return result


def _format_cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.2f}"
    return str(value)


# ---------------------------------------------------------------------------
# Construccion de paginas
# ---------------------------------------------------------------------------


def _build_cover(report_title: str, establishment: str, sheets_with_data) -> list:
    """Portada con titulo, establecimiento, fecha y resumen del contenido."""
    elements = []
    styles = getSampleStyleSheet()

    establishment_style = ParagraphStyle(
        name="CoverEst",
        parent=styles["Normal"],
        fontSize=12,
        fontName="Helvetica-Bold",
        textColor=colors.grey,
        alignment=1,
        spaceAfter=4,
    )
    title_style = ParagraphStyle(
        name="CoverTitle",
        parent=styles["Heading1"],
        fontSize=28,
        textColor=HEADER_BG,
        alignment=1,
        spaceAfter=8,
        leading=34,
    )
    date_style = ParagraphStyle(
        name="CoverDate",
        parent=styles["Normal"],
        fontSize=11,
        textColor=colors.grey,
        alignment=1,
        spaceAfter=20,
    )
    summary_style = ParagraphStyle(
        name="CoverSummary",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#444444"),
        alignment=1,
        spaceAfter=4,
        leading=14,
    )

    elements.append(Spacer(1, 40 * mm))
    if establishment:
        elements.append(Paragraph(establishment.upper(), establishment_style))
    elements.append(Paragraph(report_title, title_style))

    date_str = datetime.now().strftime("%d/%m/%Y")
    elements.append(Paragraph(f"Generado el {date_str}", date_style))

    # Resumen del contenido
    if sheets_with_data:
        # Contar por categoria
        counts = {cat: 0 for cat in CATEGORY_ORDER}
        for sheet_name, rows in sheets_with_data:
            cat = SHEET_CATEGORY.get(sheet_name, "Otros")
            counts.setdefault(cat, 0)
            counts[cat] += 1

        elements.append(Spacer(1, 10 * mm))
        elements.append(Paragraph("<b>Contenido</b>", summary_style))
        elements.append(Spacer(1, 4 * mm))

        for cat in CATEGORY_ORDER:
            n = counts.get(cat, 0)
            if n > 0:
                texto = f"{cat}: {n} {'seccion' if n == 1 else 'secciones'}"
                elements.append(Paragraph(texto, summary_style))

    return elements


def _build_category_separator(category: str, sheets: list[tuple[str, list]]) -> list:
    """Pagina separadora con el nombre de la categoria centrado."""
    elements = []

    title_style = ParagraphStyle(
        name="CategorySep",
        fontName="Helvetica-Bold",
        fontSize=36,
        textColor=CATEGORY_COLOR,
        alignment=1,
        spaceAfter=10,
    )
    list_style = ParagraphStyle(
        name="CategorySheetList",
        fontName="Helvetica",
        fontSize=11,
        textColor=colors.HexColor("#444444"),
        alignment=1,
        spaceAfter=4,
    )

    elements.append(Spacer(1, 50 * mm))
    elements.append(Paragraph(category.upper(), title_style))

    # Listar las hojas que vienen
    elements.append(Spacer(1, 8 * mm))
    elements.append(Paragraph("Secciones incluidas:", list_style))
    elements.append(Spacer(1, 2 * mm))
    for sheet_name, rows in sheets:
        n_rows = len(rows) - 1  # menos el header
        texto = f"{sheet_name}  ·  {n_rows} {'registro' if n_rows == 1 else 'registros'}"
        elements.append(Paragraph(texto, list_style))

    return elements


def _build_sheet_title(sheet_name: str, category: str, n_records: int) -> Paragraph:
    """Header grande al inicio de la pagina de cada hoja."""
    # Construye un parrafo con dos lineas: categoria pequena y nombre de hoja grande.
    style = ParagraphStyle(
        name="SheetTitle",
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=HEADER_BG,
        spaceAfter=2,
        leading=22,
    )
    sub_style = ParagraphStyle(
        name="SheetSubtitle",
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.grey,
        spaceAfter=0,
    )

    # Devolver una "tabla invisible" para apilar los dos textos
    title_para = Paragraph(_escape(sheet_name), style)
    sub_text = f"{category.upper()}  ·  {n_records} {'registro' if n_records == 1 else 'registros'}"
    sub_para = Paragraph(sub_text, sub_style)

    container = Table(
        [[title_para], [sub_para]],
        colWidths=[None],
    )
    container.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (0, 0), 2),
        ("BOTTOMPADDING", (0, 1), (0, 1), 4),
        ("LINEBELOW", (0, 1), (0, 1), 1, HEADER_BG),
    ]))
    return container


def _build_table(rows: list[list[str]]) -> Table:
    """Tabla principal de datos."""
    num_cols = len(rows[0]) if rows else 1

    if num_cols <= 5:
        font_size = 9
    elif num_cols <= 8:
        font_size = 8
    elif num_cols <= 12:
        font_size = 7
    else:
        font_size = 6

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
        alignment=1,
    )

    data = []
    for i, row in enumerate(rows):
        if i == 0:
            data.append([Paragraph(_escape(c), header_cell_style) for c in row])
        else:
            data.append([Paragraph(_escape(c), cell_style) for c in row])

    table = Table(data, repeatRows=1, splitByRow=True)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), HEADER_FG),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.3, GRID_COLOR),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            style_cmds.append(("BACKGROUND", (0, i), (-1, i), ROW_ALT_BG))

    table.setStyle(TableStyle(style_cmds))
    return table


def _build_no_activity_message() -> Paragraph:
    style = ParagraphStyle(
        name="NoActivity",
        fontName="Helvetica",
        fontSize=14,
        textColor=colors.grey,
        alignment=1,
    )
    return Paragraph(
        "Sin actividad registrada en el periodo seleccionado.",
        style,
    )


def _escape(text: str) -> str:
    if text is None:
        return ""
    text = str(text)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _footer(canvas, doc, footer_lookup: dict = None):
    """Footer con nombre de seccion actual, marca, y numero de pagina."""
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)

    canvas.setStrokeColor(colors.HexColor("#CCCCCC"))
    canvas.setLineWidth(0.3)
    canvas.line(
        MARGIN_LEFT,
        14 * mm,
        doc.pagesize[0] - MARGIN_RIGHT,
        14 * mm,
    )

    canvas.drawString(
        MARGIN_LEFT,
        9 * mm,
        "FieldData - generado automaticamente",
    )

    # Centro: contexto (categoria · hoja) segun el lookup precalculado.
    if footer_lookup:
        page_num = canvas.getPageNumber()
        category, sheet = footer_lookup.get(page_num, ("", ""))
        if sheet:
            contexto = f"{category} · {sheet}"
        elif category:
            contexto = category
        else:
            contexto = ""

        if contexto:
            canvas.drawCentredString(
                doc.pagesize[0] / 2,
                9 * mm,
                contexto,
            )

    canvas.drawRightString(
        doc.pagesize[0] - MARGIN_RIGHT,
        9 * mm,
        f"Pagina {canvas.getPageNumber()}",
    )

    canvas.restoreState()


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Uso: python xlsx_converter.py <archivo.xlsx> [titulo] [establecimiento]")
        sys.exit(1)
    src = Path(sys.argv[1])
    title = sys.argv[2] if len(sys.argv) > 2 else "Resumen Semanal"
    establishment = sys.argv[3] if len(sys.argv) > 3 else ""
    out = xlsx_to_pdf(src, title, establishment)
    print(f"Generado: {out}")
