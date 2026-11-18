"""
Calculador de KPIs y datos destacados para el Briefing.

Lee el XLSX de FieldData (la fuente mas completa y confiable) descargado
en la corrida actual. Cattler se usa solo si esta disponible, pero el
briefing ya no depende de el.

Produce:
  - inventory: cabezas totales (de "Tipo de Animales" de FieldData)
  - mortality: muertes de la semana (de "Movimientos Ganaderos")
  - feedlot: ocupacion (de "Animales por Potrero Detallado")
  - rainfall_month: lluvia del mes (de "Lluvia")
  - movements: movimientos de la semana agrupados por razon
  - tactos: datos de tactos/preñez si hay
  - novedades: observaciones del campo
"""

from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Optional
from openpyxl import load_workbook


FEEDLOT_CAPACITY = 2000


def calculate_kpis(downloads_dir: Path) -> dict:
    downloads_dir = Path(downloads_dir)
    today = date.today()
    seven_days_ago = today - timedelta(days=7)

    xlsx = _find_file(downloads_dir, "fielddata_resumen.xlsx")
    wb = None
    if xlsx:
        try:
            wb = load_workbook(str(xlsx), data_only=True)
        except Exception as e:
            print(f"[WARN] No se pudo abrir XLSX de FieldData: {e}")

    return {
        "inventory": _inventory(wb),
        "mortality": _mortality(wb, seven_days_ago),
        "feedlot": _feedlot(wb),
        "rainfall_month": _rainfall_month(wb, today),
        "movements": _movements(wb, seven_days_ago),
        "tactos": _tactos(wb, seven_days_ago),
        "novedades": _novedades(wb, seven_days_ago),
    }


def _inventory(wb) -> Optional[dict]:
    """Total de cabezas desde 'Tipo de Animales' (fila Total o suma)."""
    if not wb or "Tipo de Animales" not in wb.sheetnames:
        return None
    ws = wb["Tipo de Animales"]
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return None

    header = list(rows[0])
    idx_tipo = _col(header, ["tipo de animal", "tipo"])
    idx_cant = _col(header, ["hoy", "cantidad", "total"])
    if idx_cant is None:
        return None

    total = 0
    by_category = {}
    for row in rows[1:]:
        row = list(row)
        tipo = str(row[idx_tipo]).strip() if idx_tipo is not None and idx_tipo < len(row) and row[idx_tipo] else ""
        try:
            qty = int(float(row[idx_cant] or 0))
        except (ValueError, TypeError):
            continue
        # La fila "Total" suele venir explicita; si la vemos, la usamos directo
        if tipo.lower() == "total":
            total = qty
            continue
        if tipo and qty:
            by_category[tipo] = qty

    if total == 0:
        total = sum(by_category.values())
    if total == 0:
        return None
    return {"total": total, "by_category": by_category}


def _mortality(wb, since: date) -> Optional[dict]:
    if not wb or "Movimientos Ganaderos" not in wb.sheetnames:
        return None
    ws = wb["Movimientos Ganaderos"]
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {"total": 0, "by_category": {}}

    header = list(rows[0])
    idx_fecha = _col(header, ["fecha"])
    idx_razon = _col(header, ["razon", "razón", "motivo"])
    idx_cant = _col(header, ["cantidad"])
    idx_tipo = _col(header, ["tipo de animal", "categoria", "categoría"])
    if idx_razon is None or idx_cant is None:
        return None

    total = 0
    by_category = {}
    for row in rows[1:]:
        row = list(row)
        razon = str(row[idx_razon] or "").lower() if idx_razon < len(row) else ""
        if "muerte" not in razon:
            continue
        if idx_fecha is not None and idx_fecha < len(row):
            cell = row[idx_fecha]
            if isinstance(cell, datetime) and cell.date() < since:
                continue
        try:
            cantidad = abs(int(float(row[idx_cant])))
        except (ValueError, TypeError, IndexError):
            continue
        tipo = "Sin especificar"
        if idx_tipo is not None and idx_tipo < len(row) and row[idx_tipo]:
            tipo = str(row[idx_tipo]).strip()
        total += cantidad
        by_category[tipo] = by_category.get(tipo, 0) + cantidad

    return {"total": total, "by_category": by_category}


def _feedlot(wb) -> Optional[dict]:
    if not wb:
        return None

    total = 0
    breakdown = {}
    if "Animales por Potrero Detallado" in wb.sheetnames:
        ws = wb["Animales por Potrero Detallado"]
        rows = list(ws.iter_rows(values_only=True))
        if len(rows) >= 2:
            header = list(rows[0])
            idx_pot = _col(header, ["potrero"])
            idx_tipo = _col(header, ["tipo de animal", "tipo"])
            idx_cant = _col(header, ["hoy", "cantidad"])
            if idx_pot is not None and idx_cant is not None:
                for row in rows[1:]:
                    row = list(row)
                    pot = str(row[idx_pot] or "").strip().lower()
                    if "feedlot" not in pot:
                        continue
                    try:
                        qty = int(float(row[idx_cant] or 0))
                    except (ValueError, TypeError):
                        continue
                    tipo = str(row[idx_tipo]).strip() if idx_tipo is not None and row[idx_tipo] else "Sin especificar"
                    total += qty
                    if qty > 0:
                        breakdown[tipo] = breakdown.get(tipo, 0) + qty

    if total == 0:
        return None
    return {
        "current": total,
        "capacity": FEEDLOT_CAPACITY,
        "occupation_pct": total / FEEDLOT_CAPACITY * 100 if FEEDLOT_CAPACITY else 0,
        "breakdown": breakdown,
    }


def _rainfall_month(wb, today: date) -> Optional[dict]:
    if not wb or "Lluvia" not in wb.sheetnames:
        return None
    ws = wb["Lluvia"]
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {"total_mm": 0.0, "events": []}

    header = list(rows[0])
    idx_fecha = _col(header, ["fecha"])
    idx_mm = _col(header, ["lluvia", "mm"])
    if idx_fecha is None or idx_mm is None:
        return None

    total = 0.0
    events = []
    first = today.replace(day=1)
    for row in rows[1:]:
        row = list(row)
        cell = row[idx_fecha] if idx_fecha < len(row) else None
        if not isinstance(cell, datetime):
            continue
        if cell.date() < first:
            continue
        try:
            mm = float(row[idx_mm] or 0)
        except (ValueError, TypeError):
            continue
        total += mm
        events.append({"date": cell.date(), "mm": mm})

    return {"total_mm": total, "events": events, "month_start": first}


def _movements(wb, since: date) -> Optional[dict]:
    """Todos los movimientos de la semana agrupados por razon."""
    if not wb or "Movimientos Ganaderos" not in wb.sheetnames:
        return None
    ws = wb["Movimientos Ganaderos"]
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {"by_reason": {}, "items": []}

    header = list(rows[0])
    idx_fecha = _col(header, ["fecha"])
    idx_razon = _col(header, ["razon", "razón", "motivo"])
    idx_cant = _col(header, ["cantidad"])
    idx_tipo = _col(header, ["tipo de animal", "categoria"])
    idx_pot = _col(header, ["potrero"])
    if idx_razon is None:
        return None

    by_reason = {}
    items = []
    for row in rows[1:]:
        row = list(row)
        if idx_fecha is not None and idx_fecha < len(row):
            cell = row[idx_fecha]
            if isinstance(cell, datetime) and cell.date() < since:
                continue
        razon = str(row[idx_razon] or "").strip() if idx_razon < len(row) else ""
        if not razon:
            continue
        try:
            cant = int(float(row[idx_cant])) if idx_cant is not None and row[idx_cant] is not None else 0
        except (ValueError, TypeError):
            cant = 0
        tipo = str(row[idx_tipo]).strip() if idx_tipo is not None and idx_tipo < len(row) and row[idx_tipo] else ""
        pot = str(row[idx_pot]).strip() if idx_pot is not None and idx_pot < len(row) and row[idx_pot] else ""
        by_reason[razon] = by_reason.get(razon, 0) + abs(cant)
        items.append({"razon": razon, "cantidad": cant, "tipo": tipo, "potrero": pot})

    if not items:
        return {"by_reason": {}, "items": []}
    return {"by_reason": by_reason, "items": items}


def _tactos(wb, since: date) -> Optional[dict]:
    """Datos de tactos/preñez de la semana si la hoja tiene datos."""
    if not wb or "Tactos" not in wb.sheetnames:
        return None
    ws = wb["Tactos"]
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return None

    header = list(rows[0])
    idx_fecha = _col(header, ["fecha"])
    data_rows = []
    for row in rows[1:]:
        row = list(row)
        if not any(c not in (None, "") for c in row):
            continue
        # solo los de la semana (antes no filtraba y mostraba tactos viejos)
        if idx_fecha is not None and idx_fecha < len(row):
            f = row[idx_fecha]
            if isinstance(f, datetime) and f.date() < since:
                continue
        data_rows.append(row)

    if not data_rows:
        return None

    return {
        "header": [str(h) if h else "" for h in header],
        "rows": data_rows[:15],  # limitar para el PDF
        "count": len(data_rows),
    }


def _novedades(wb, since: date) -> Optional[dict]:
    """Observaciones / novedades del campo de la semana."""
    if not wb or "Novedades" not in wb.sheetnames:
        return None
    ws = wb["Novedades"]
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return None

    header = list(rows[0])
    idx_fecha = _col(header, ["fecha"])
    idx_nota = _col(header, ["novedad", "nota", "observacion", "observación", "descripcion", "descripción", "detalle"])
    idx_user = _col(header, ["usuario", "responsable", "autor"])

    items = []
    for row in rows[1:]:
        row = list(row)
        if not any(c not in (None, "") for c in row):
            continue
        fecha = None
        if idx_fecha is not None and idx_fecha < len(row) and isinstance(row[idx_fecha], datetime):
            fecha = row[idx_fecha].date()
            if fecha < since:
                continue
        nota = ""
        if idx_nota is not None and idx_nota < len(row) and row[idx_nota]:
            nota = str(row[idx_nota]).strip()
        else:
            # Si no identificamos la columna, tomar la celda de texto mas larga
            textos = [str(c).strip() for c in row if isinstance(c, str) and len(str(c).strip()) > 10]
            nota = max(textos, key=len) if textos else ""
        user = ""
        if idx_user is not None and idx_user < len(row) and row[idx_user]:
            user = str(row[idx_user]).strip()
        if nota:
            items.append({"fecha": fecha, "nota": nota, "usuario": user})

    if not items:
        return None
    return {"items": items[:8]}  # limitar para el PDF


def _find_file(downloads_dir: Path, suffix: str) -> Optional[Path]:
    if not downloads_dir.exists():
        return None
    for f in downloads_dir.iterdir():
        if f.name.endswith(suffix):
            return f
    return None


def _col(header: list, keywords: list) -> Optional[int]:
    for i, col in enumerate(header):
        col_lower = str(col or "").lower()
        for kw in keywords:
            if kw.lower() in col_lower:
                return i
    return None


if __name__ == "__main__":
    import sys
    downloads = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("./downloads")
    kpis = calculate_kpis(downloads)
    for key, val in kpis.items():
        print(f"\n{key}:")
        print(f"  {val}")
