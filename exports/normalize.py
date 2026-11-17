"""
exports/normalize.py — deja los exports crudos de Cattler y FieldData en el
formato canónico que esperan las planillas de Feedlot y de Rodeos.

REGLA DE ORO: no se toca el formato de los números.

  Cattler exporta  "9.981,80"  (miles con punto, decimal con coma).
      Feedlot num_()  hace  replace(/\\./g,'').replace(/,/g,'.')  -> correcto.
      Si le mandamos "9981.80" lo lee como 998180.

  FieldData exporta números reales dentro del .xlsx.
      Rodeos num_()  es  parseFloat()  -> hay que escribirlos con punto decimal.
      Si le mandamos "9.981,80" lo lee como 9.981.

Los dos formatos son opuestos y cada uno es el correcto para su planilla.

FECHAS: todo sale como "D:AAAA-MM-DD".  Ese prefijo ya lo entienden
flChunk (Feedlot_v12.gs, l.2336) e importarChunk (Rodeos_v8.gs, l.522):
lo reconstruyen como Date real. Evita depender de la interpretación de
Sheets según el idioma de la planilla.

SALIDA: CSV UTF-8 SIN BOM, coma, todos los campos entre comillas, LF.
Utilities.parseCsv() lo lee sin configuración.
"""

from __future__ import annotations

import csv
import datetime as _dt
import re
from pathlib import Path

# --------------------------------------------------------------- catálogo ---

# Cattler: nombre canónico -> prefijo del archivo de salida
CATTLER = {
    "recorrido": "cattler_recorrido",
    "entregas": "cattler_entregas",
    "inventario": "cattler_inventario",
}

# FieldData: hoja del .xlsx -> (prefijo de salida, columnas mínimas esperadas)
# El orden es el del export; las 8 que consume Rodeos. "Animales por Potrero"
# (la no detallada) no se usa.
FIELDDATA = {
    "Animales por Potrero Detallado": ("fd_potrero_detallado", 4),
    "Tactos":                         ("fd_tactos", 8),
    "Movimientos Ganaderos":          ("fd_movimientos", 9),
    "Cambios de Potreros":            ("fd_cambios", 11),
    "Pesajes":                        ("fd_pesajes", 10),
    "Tratamientos":                   ("fd_tratamientos", 10),
    "Raciones Cosechadas":            ("fd_raciones", 1),
    "Tipo de Animales":               ("fd_tipos", 2),
}

# Primera celda esperada por hoja. Si no coincide, FieldData cambió el export
# y el mapeo por encabezado de la planilla se rompe en silencio.
ANCLA_A1 = {
    "Animales por Potrero Detallado": "Potrero",
    "Tactos": "Fecha",
    "Movimientos Ganaderos": "Fecha",
    "Cambios de Potreros": "Fecha",
    "Pesajes": "Fecha",
    "Tratamientos": "Fecha",
    "Raciones Cosechadas": "Field",
    "Tipo de Animales": "Tipo de Animal",
}


class ExportInvalido(Exception):
    """El archivo bajado no tiene la forma esperada. No se sube a Drive."""


# ------------------------------------------------------------------ celdas ---

_RE_FECHA_ISO = re.compile(r"^(\d{4})[-/](\d{2})[-/](\d{2})$")
_RE_FECHA_AR = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")


def _token_fecha(a: int, m: int, d: int) -> str:
    return "D:%04d-%02d-%02d" % (a, m, d)


def _celda_xlsx(v) -> str:
    """Celda de openpyxl -> texto para el CSV. Números con punto decimal."""
    if v is None:
        return ""
    if isinstance(v, _dt.datetime):
        return _token_fecha(v.year, v.month, v.day)
    if isinstance(v, _dt.date):
        return _token_fecha(v.year, v.month, v.day)
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        # 58603.399999999994 -> "58603.4" ; 220.0 -> "220"
        r = round(v, 6)
        return str(int(r)) if r == int(r) else repr(r)
    return str(v).strip()


def _celda_cattler(v: str) -> str:
    """
    Celda de un CSV de Cattler. Se conserva tal cual salvo las fechas.
    NO se normalizan los decimales: "9.981,80" tiene que llegar así.
    """
    s = "" if v is None else str(v).replace("\ufeff", "").strip()
    if not s:
        return ""
    m = _RE_FECHA_ISO.match(s)
    if m:
        return _token_fecha(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = _RE_FECHA_AR.match(s)
    if m:
        return _token_fecha(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return s


def _encabezado(v: str) -> str:
    """Saca BOM y aplana los saltos de línea internos ('Días en\\ncorral')."""
    s = "" if v is None else str(v).replace("\ufeff", "")
    return re.sub(r"\s+", " ", s).strip()


# ----------------------------------------------------------------- escribir ---

def _escribir(filas: list[list[str]], destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=",", quotechar='"',
                       quoting=csv.QUOTE_ALL, lineterminator="\n")
        w.writerows(filas)
    return destino


def _sin_vacias(filas: list[list[str]]) -> list[list[str]]:
    return [f for f in filas if any(c != "" for c in f)]


# ------------------------------------------------------------------ Cattler ---

def normalizar_cattler(origen, tipo: str, fecha, salida) -> Path:
    """
    origen : .csv bajado de Cattler
    tipo   : 'recorrido' | 'entregas' | 'inventario'
    fecha  : date del run
    """
    if tipo not in CATTLER:
        raise ValueError("tipo de reporte de Cattler desconocido: %r" % tipo)
    origen, salida = Path(origen), Path(salida)

    crudo = origen.read_bytes()
    try:
        txt = crudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        txt = crudo.decode("windows-1252")

    primera = txt.split("\n", 1)[0]
    delim = ";" if primera.count(";") > primera.count(",") else ","

    filas = list(csv.reader(txt.splitlines(True), delimiter=delim, quotechar='"'))
    filas = _sin_vacias(filas)
    if len(filas) < 2:
        raise ExportInvalido("%s: el archivo tiene %d fila(s), esperaba encabezado + datos"
                             % (origen.name, len(filas)))

    ancho = max(len(f) for f in filas)
    out = [[_encabezado(c) for c in filas[0]] + [""] * (ancho - len(filas[0]))]
    for f in filas[1:]:
        out.append([_celda_cattler(c) for c in f] + [""] * (ancho - len(f)))

    destino = salida / ("%s_%s.csv" % (CATTLER[tipo], fecha.isoformat()))
    return _escribir(out, destino)


# ---------------------------------------------------------------- FieldData ---

def normalizar_fielddata(origen, fecha, salida) -> dict[str, Path]:
    """
    origen : el .xlsx único de FieldData > Datos > Descargar a Excel (9 hojas)
    Devuelve {prefijo: ruta} de los 8 CSV generados.
    """
    from openpyxl import load_workbook

    origen, salida = Path(origen), Path(salida)
    wb = load_workbook(origen, read_only=True, data_only=True)

    faltan = [h for h in FIELDDATA if h not in wb.sheetnames]
    if faltan:
        raise ExportInvalido("%s: faltan hojas %s. Hojas presentes: %s"
                             % (origen.name, faltan, wb.sheetnames))

    generados: dict[str, Path] = {}
    for hoja, (prefijo, min_cols) in FIELDDATA.items():
        ws = wb[hoja]
        filas = [list(r) for r in ws.iter_rows(values_only=True)]
        filas = [f for f in filas if any(c is not None and str(c).strip() != "" for c in f)]
        if not filas:
            raise ExportInvalido("%s / hoja '%s': vacía" % (origen.name, hoja))

        a1 = _encabezado(filas[0][0] if filas[0] else "")
        if a1 != ANCLA_A1[hoja]:
            raise ExportInvalido(
                "%s / hoja '%s': A1 dice %r y esperaba %r. FieldData cambió el "
                "export; la planilla mapea por encabezado y se rompería en silencio."
                % (origen.name, hoja, a1, ANCLA_A1[hoja]))
        if len(filas[0]) < min_cols:
            raise ExportInvalido("%s / hoja '%s': %d columnas, mínimo %d"
                                 % (origen.name, hoja, len(filas[0]), min_cols))

        ancho = max(len(f) for f in filas)
        out = [[_encabezado(c) for c in filas[0]] + [""] * (ancho - len(filas[0]))]
        for f in filas[1:]:
            out.append([_celda_xlsx(c) for c in f] + [""] * (ancho - len(f)))

        destino = salida / ("%s_%s.csv" % (prefijo, fecha.isoformat()))
        generados[prefijo] = _escribir(out, destino)

    wb.close()
    return generados
