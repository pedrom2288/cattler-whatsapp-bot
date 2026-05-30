"""
Genera el PDF del Briefing Semanal (1-2 paginas), centrado en FieldData.

Secciones:
  - Header
  - Indicadores operativos (inventario, mortandad, feedlot, lluvia mes)
  - Movimientos de la semana (por razon)
  - Tactos / preñez (si hay datos)
  - Novedades / observaciones del campo
  - Pronostico 7 dias
  - Precios de granos (Rosario)
  - Precios de hacienda (Cañuelas) - con fallback
"""

from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
)


HEADER_BG = colors.HexColor("#305496")
SECTION_BG = colors.HexColor("#E8EEF7")
SECTION_FG = colors.HexColor("#1F3864")
ROW_ALT_BG = colors.HexColor("#F2F6FC")
GRID_COLOR = colors.HexColor("#B4C6E7")
WARN_COLOR = colors.HexColor("#C00000")
GOOD_COLOR = colors.HexColor("#2E7D32")
MARGIN = 15 * mm


def generate_briefing_pdf(output_path, kpis, weather, hacienda, grains, establishment="Estancia Las Aves"):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path), pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN, bottomMargin=20 * mm,
        title="Briefing Semanal", author="Cattler Bot",
    )

    story = []
    story.extend(_header(establishment))
    story.append(Spacer(1, 3 * mm))
    story.extend(_kpis_section(kpis))
    story.append(Spacer(1, 3 * mm))
    story.extend(_movements_section(kpis.get("movements")))
    story.append(Spacer(1, 3 * mm))
    story.extend(_tactos_section(kpis.get("tactos")))
    story.append(Spacer(1, 3 * mm))
    story.extend(_novedades_section(kpis.get("novedades")))
    story.append(Spacer(1, 3 * mm))
    story.extend(_weather_section(weather))
    story.append(Spacer(1, 3 * mm))
    story.extend(_grains_section(grains))
    story.append(Spacer(1, 3 * mm))
    story.extend(_hacienda_section(hacienda))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return output_path


def _header(establishment):
    s = getSampleStyleSheet()
    est = ParagraphStyle("Est", parent=s["Normal"], fontSize=10, fontName="Helvetica-Bold", textColor=colors.grey, spaceAfter=2)
    tit = ParagraphStyle("Tit", parent=s["Heading1"], fontSize=20, textColor=HEADER_BG, spaceAfter=2, leading=24)
    sub = ParagraphStyle("Sub", parent=s["Normal"], fontSize=9, textColor=colors.grey, spaceAfter=2)
    return [
        Paragraph(establishment.upper(), est),
        Paragraph("Briefing Semanal", tit),
        Paragraph(f"Generado el {datetime.now().strftime('%d/%m/%Y')}", sub),
    ]


def _kpis_section(kpis):
    els = [_section_title("INDICADORES OPERATIVOS")]
    rows = []

    inv = kpis.get("inventory")
    if inv:
        top = sorted(inv["by_category"].items(), key=lambda x: -x[1])[:3]
        detail = ", ".join(f"{k}: {v}" for k, v in top)
        rows.append(("Cabezas totales", f"{inv['total']:,}".replace(",", "."), detail[:65]))

    mort = kpis.get("mortality")
    if mort is not None:
        if mort["total"] > 0:
            cats = ", ".join(f"{v} {k}" for k, v in mort["by_category"].items())
            rows.append(("Mortandad (7 dias)", str(mort["total"]), cats[:65]))
        else:
            rows.append(("Mortandad (7 dias)", "0", "Sin muertes registradas"))

    fl = kpis.get("feedlot")
    if fl:
        rows.append(("Feedlot ocupacion", f"{fl['current']:,} / {fl['capacity']:,}".replace(",", "."), f"{fl['occupation_pct']:.0f}% ocupado"))

    rain = kpis.get("rainfall_month")
    if rain is not None:
        n = len(rain["events"])
        rows.append(("Lluvia del mes", f"{rain['total_mm']:.0f} mm", f"{n} {'evento' if n == 1 else 'eventos'}"))

    if not rows:
        els.append(_muted("Sin datos operativos disponibles."))
        return els
    els.append(_kpi_table(rows))
    return els


def _kpi_table(rows):
    s = getSampleStyleSheet()
    label = ParagraphStyle("L", parent=s["Normal"], fontSize=9, textColor=colors.HexColor("#333333"))
    value = ParagraphStyle("V", parent=s["Normal"], fontSize=12, fontName="Helvetica-Bold", textColor=HEADER_BG)
    detail = ParagraphStyle("D", parent=s["Normal"], fontSize=8, textColor=colors.grey)
    data = [[Paragraph(l, label), Paragraph(v, value), Paragraph(d, detail)] for l, v, d in rows]
    t = Table(data, colWidths=[50 * mm, 38 * mm, 92 * mm])
    cmds = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.HexColor("#CCCCCC")),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(len(data)):
        if i % 2 == 0:
            cmds.append(("BACKGROUND", (0, i), (-1, i), ROW_ALT_BG))
    t.setStyle(TableStyle(cmds))
    return t


def _movements_section(mov):
    els = [_section_title("MOVIMIENTOS DE LA SEMANA")]
    if not mov or not mov.get("by_reason"):
        els.append(_muted("Sin movimientos registrados en los ultimos 7 dias."))
        return els

    s = getSampleStyleSheet()
    hs = ParagraphStyle("MH", fontName="Helvetica-Bold", fontSize=9, textColor=colors.white, alignment=1)
    cs = ParagraphStyle("MC", fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#333333"))
    data = [[Paragraph("Razon", hs), Paragraph("Cabezas", hs)]]
    for razon, cant in sorted(mov["by_reason"].items(), key=lambda x: -x[1]):
        data.append([Paragraph(_esc(razon), cs), Paragraph(str(cant), cs)])
    t = Table(data, colWidths=[120 * mm, 60 * mm])
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
        ("ALIGN", (1, 0), (1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.3, GRID_COLOR),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            cmds.append(("BACKGROUND", (0, i), (-1, i), ROW_ALT_BG))
    t.setStyle(TableStyle(cmds))
    els.append(t)
    return els


def _tactos_section(tactos):
    els = [_section_title("TACTOS / PREÑEZ")]
    if not tactos or not tactos.get("rows"):
        els.append(_muted("Sin tactos registrados esta semana."))
        return els

    s = getSampleStyleSheet()
    cs = ParagraphStyle("TC", fontName="Helvetica", fontSize=8, textColor=colors.HexColor("#333333"))
    hs = ParagraphStyle("TH", fontName="Helvetica-Bold", fontSize=8, textColor=colors.white, alignment=1)

    header = tactos["header"]
    # Limitar a las primeras 5 columnas para que entre
    max_cols = min(len(header), 5)
    data = [[Paragraph(_esc(str(header[i])), hs) for i in range(max_cols)]]
    for row in tactos["rows"]:
        data.append([Paragraph(_esc(str(row[i])) if i < len(row) and row[i] is not None else "", cs) for i in range(max_cols)])
    t = Table(data, repeatRows=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
        ("GRID", (0, 0), (-1, -1), 0.3, GRID_COLOR),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            cmds.append(("BACKGROUND", (0, i), (-1, i), ROW_ALT_BG))
    t.setStyle(TableStyle(cmds))
    els.append(t)
    if tactos.get("count", 0) > len(tactos["rows"]):
        els.append(_muted(f"... y {tactos['count'] - len(tactos['rows'])} registros mas"))
    return els


def _novedades_section(nov):
    els = [_section_title("NOVEDADES DEL CAMPO")]
    if not nov or not nov.get("items"):
        els.append(_muted("Sin novedades registradas esta semana."))
        return els

    s = getSampleStyleSheet()
    fecha_style = ParagraphStyle("NF", fontName="Helvetica-Bold", fontSize=8, textColor=HEADER_BG)
    nota_style = ParagraphStyle("NN", fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#333333"), leading=12, spaceAfter=4)

    for item in nov["items"]:
        fecha = item["fecha"].strftime("%d/%m") if item.get("fecha") else ""
        user = f" · {item['usuario']}" if item.get("usuario") else ""
        nota = item["nota"].replace("\n", " ").strip()
        els.append(Paragraph(f"<b>{fecha}{user}</b>", fecha_style))
        els.append(Paragraph(_esc(nota), nota_style))
    return els


def _weather_section(weather):
    els = [_section_title("PRONOSTICO 7 DIAS")]
    if not weather:
        els.append(_muted("Pronostico no disponible (Open-Meteo)."))
        return els

    s = getSampleStyleSheet()
    summ = ParagraphStyle("WS", parent=s["Normal"], fontSize=10, textColor=colors.HexColor("#333333"), spaceAfter=4)
    parts = [f"<b>Total semana:</b> {weather['rain_total_mm']:.0f} mm",
             f"<b>Dias con lluvia:</b> {weather['rainy_days']}"]
    if weather["frost_days"] > 0:
        parts.append(f'<font color="{WARN_COLOR.hexval()}"><b>Heladas:</b> {weather["frost_days"]} dia(s)</font>')
    if weather.get("peak_day"):
        pd = weather["peak_day"]
        parts.append(f"<b>Mayor lluvia:</b> {pd['day_name']} {pd['date'].strftime('%d/%m')} ({pd['rain_mm']:.0f}mm)")
    els.append(Paragraph(" · ".join(parts), summ))

    hs = ParagraphStyle("WH", fontName="Helvetica-Bold", fontSize=9, textColor=colors.white, alignment=1)
    cs = ParagraphStyle("WC", fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#333333"))
    data = [[Paragraph(x, hs) for x in ["Dia", "Clima", "T min/max", "Lluvia", "Prob.", "Pico"]]]
    for d in weather["days"]:
        tmin = f"{d['t_min']:.0f}°" if d["t_min"] is not None else "-"
        tmax = f"{d['t_max']:.0f}°" if d["t_max"] is not None else "-"
        rain = f"{d['rain_mm']:.0f}mm" if d["rain_mm"] >= 1 else "-"
        prob = f"{d['rain_probability']:.0f}%" if d["rain_probability"] > 0 else "-"
        peak = d.get("peak_rain_hour") or "-"
        label = f"{d['day_name'][:3]} {d['date'].strftime('%d/%m')}"
        if d["frost_risk"]:
            label = f'<font color="{WARN_COLOR.hexval()}"><b>{label}*</b></font>'
        data.append([Paragraph(label, cs), Paragraph(d["description"], cs),
                     Paragraph(f"{tmin}/{tmax}", cs), Paragraph(rain, cs),
                     Paragraph(prob, cs), Paragraph(peak, cs)])
        if d.get("disagreement"):
            di = d["disagreement"]
            ms = ", ".join(f"{k}:{v:.0f}mm" for k, v in di["models"].items())
            ws_ = ParagraphStyle("WW", fontName="Helvetica-Oblique", fontSize=7, textColor=WARN_COLOR)
            data.append([Paragraph("", cs), Paragraph(f"Modelos difieren: {ms}", ws_), "", "", "", ""])

    t = Table(data, colWidths=[26 * mm, 48 * mm, 24 * mm, 20 * mm, 18 * mm, 20 * mm])
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.3, GRID_COLOR),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
    ]
    t.setStyle(TableStyle(cmds))
    els.append(t)
    if weather["frost_days"] > 0:
        els.append(_muted("* Dia con riesgo de helada"))
    return els


def _grains_section(grains):
    els = [_section_title("PRECIOS GRANOS - PIZARRA ROSARIO")]
    if not grains or not grains.get("grains"):
        els.append(_muted("Precios no disponibles. Fuente: https://www.cac.bcr.com.ar/es/precios-de-pizarra"))
        return els

    s = getSampleStyleSheet()
    note = ParagraphStyle("GN", fontName="Helvetica", fontSize=8, textColor=colors.grey, spaceAfter=4)
    fecha = grains.get("date") or "S/D"
    els.append(Paragraph(f"Fuente: {grains['source']} · Pizarra del {fecha}", note))

    hs = ParagraphStyle("GH", fontName="Helvetica-Bold", fontSize=9, textColor=colors.white, alignment=1)
    cs = ParagraphStyle("GC", fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#333333"))
    vs = ParagraphStyle("GV", fontName="Helvetica-Bold", fontSize=10, textColor=HEADER_BG)
    data = [[Paragraph(x, hs) for x in ["Grano", "Pesos / tn", "USD / tn"]]]
    for grain, info in grains["grains"].items():
        ars = _money(info.get("price_ars"))
        usd = f"US$ {info['price_usd']:.2f}" if info.get("price_usd") else "-"
        data.append([Paragraph(grain, cs), Paragraph(ars, vs), Paragraph(usd, cs)])
    t = Table(data, colWidths=[60 * mm, 60 * mm, 60 * mm])
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.3, GRID_COLOR),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            cmds.append(("BACKGROUND", (0, i), (-1, i), ROW_ALT_BG))
    t.setStyle(TableStyle(cmds))
    els.append(t)
    return els


def _hacienda_section(hacienda):
    els = [_section_title("PRECIOS HACIENDA - CAÑUELAS")]
    if not hacienda or not hacienda.get("categories"):
        els.append(_muted("Precios no disponibles (el mercado opera de lunes a viernes). "
                          "Fuente: https://www.mercadoagroganadero.com.ar"))
        return els

    s = getSampleStyleSheet()
    note = ParagraphStyle("HN", fontName="Helvetica", fontSize=8, textColor=colors.grey, spaceAfter=4)
    fecha = hacienda.get("date") or "S/D"
    els.append(Paragraph(f"Fuente: {hacienda['source']} · {fecha}", note))

    hs = ParagraphStyle("HH", fontName="Helvetica-Bold", fontSize=9, textColor=colors.white, alignment=1)
    cs = ParagraphStyle("HC", fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#333333"))
    vs = ParagraphStyle("HV", fontName="Helvetica-Bold", fontSize=10, textColor=HEADER_BG)
    data = [[Paragraph(x, hs) for x in ["Categoria", "Promedio", "Min", "Max"]]]
    for cat, info in hacienda["categories"].items():
        data.append([Paragraph(cat.title(), cs), Paragraph(_money(info["price"]), vs),
                     Paragraph(_money(info["min"]), cs), Paragraph(_money(info["max"]), cs)])
    t = Table(data, colWidths=[55 * mm, 45 * mm, 40 * mm, 40 * mm])
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.3, GRID_COLOR),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            cmds.append(("BACKGROUND", (0, i), (-1, i), ROW_ALT_BG))
    t.setStyle(TableStyle(cmds))
    els.append(t)
    return els


def _section_title(text):
    st = ParagraphStyle("ST", fontName="Helvetica-Bold", fontSize=12, textColor=SECTION_FG,
                        spaceAfter=4, spaceBefore=4, borderPadding=4, backColor=SECTION_BG)
    return Paragraph(f"&nbsp;&nbsp;{text}", st)


def _muted(text):
    st = ParagraphStyle("MU", fontName="Helvetica-Oblique", fontSize=9, textColor=colors.grey, leftIndent=8, spaceAfter=2)
    return Paragraph(_esc(text), st)


def _money(value):
    if value is None:
        return "-"
    try:
        v = float(value)
        if v >= 1000:
            return f"${v:,.0f}".replace(",", ".")
        return f"${v:.2f}"
    except (ValueError, TypeError):
        return "-"


def _esc(text):
    if text is None:
        return ""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.setStrokeColor(colors.HexColor("#CCCCCC"))
    canvas.setLineWidth(0.3)
    canvas.line(MARGIN, 14 * mm, doc.pagesize[0] - MARGIN, 14 * mm)
    canvas.drawString(MARGIN, 9 * mm, "Briefing Semanal - generado automaticamente")
    canvas.drawRightString(doc.pagesize[0] - MARGIN, 9 * mm, f"Pagina {canvas.getPageNumber()}")
    canvas.restoreState()
