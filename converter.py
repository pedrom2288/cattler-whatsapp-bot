"""
Convierte archivos CSV a XLSX.
Usa openpyxl directamente para mantener dependencias minimas (sin pandas).
"""

import csv
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment


def csv_to_xlsx(csv_path: Path, sheet_name: str = "Reporte") -> Path:
    """
    Convierte un CSV a XLSX. Intenta detectar automaticamente el delimitador
    (coma o punto y coma, que es comun en exports de sistemas con locale ES).

    Retorna el Path del nuevo archivo xlsx.
    """
    csv_path = Path(csv_path)
    xlsx_path = csv_path.with_suffix(".xlsx")

    # Detectar delimitador con una muestra
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;|\t")
            delimiter = dialect.delimiter
        except csv.Error:
            delimiter = ","  # fallback

    wb = Workbook()
    ws = wb.active
    # El nombre de la hoja en xlsx no puede tener mas de 31 chars ni ciertos signos
    safe_name = _sanitize_sheet_name(sheet_name)
    ws.title = safe_name

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="305496")
    header_align = Alignment(horizontal="center", vertical="center")

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=delimiter)
        for row_idx, row in enumerate(reader, start=1):
            for col_idx, value in enumerate(row, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=_coerce(value))
                if row_idx == 1:
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = header_align

    # Freeze header y ajustar anchos basico
    ws.freeze_panes = "A2"
    _auto_width(ws)

    wb.save(xlsx_path)
    return xlsx_path


def _sanitize_sheet_name(name: str) -> str:
    """Excel no permite \\ / * ? : [ ] ni nombres mayores a 31 chars."""
    for ch in "\\/*?:[]":
        name = name.replace(ch, "-")
    return name[:31]


def _coerce(value: str):
    """Intenta convertir strings numericos a numeros para que Excel los trate como tales."""
    if value is None or value == "":
        return value
    # Intentar int
    try:
        if "." not in value and "," not in value:
            return int(value)
    except (ValueError, TypeError):
        pass
    # Intentar float (aceptando coma como decimal)
    try:
        return float(value.replace(",", "."))
    except (ValueError, TypeError, AttributeError):
        pass
    return value


def _auto_width(ws, max_width: int = 50) -> None:
    """Ajusta ancho de columnas al contenido, con un tope."""
    for column_cells in ws.columns:
        length = max(
            (len(str(cell.value)) if cell.value is not None else 0)
            for cell in column_cells
        )
        adjusted = min(length + 2, max_width)
        ws.column_dimensions[column_cells[0].column_letter].width = adjusted


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Uso: python converter.py <archivo.csv> [nombre_hoja]")
        sys.exit(1)

    src = Path(sys.argv[1])
    name = sys.argv[2] if len(sys.argv) > 2 else "Reporte"
    out = csv_to_xlsx(src, name)
    print(f"Generado: {out}")
