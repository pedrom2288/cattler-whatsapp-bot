"""
exports/publicar.py — el puente entre el bot y las planillas.

De los archivos que ya bajó el bot, toma solo los que consumen las planillas,
los normaliza y los deja en la carpeta de Drive. Los demás (Existencias,
Resumen Semanal) siguen su camino al PDF y al WhatsApp sin tocarse.

En main.py son dos líneas, después de run_active_reports():

    from exports.publicar import publicar
    publicar(csv_paths)

Nunca aborta el run: si Drive falla, el WhatsApp sale igual.
"""

from __future__ import annotations

import datetime as _dt
import traceback
from pathlib import Path

from exports.normalize import normalizar_cattler, normalizar_fielddata, ExportInvalido

# fragmento del nombre del archivo bajado -> tipo de export
RUTEO_CATTLER = (
    ("recorrido", "recorrido"),
    ("entregas", "entregas"),
    ("inventario", "inventario"),
)


def _clasificar(ruta: Path):
    n = ruta.name.lower()
    if ruta.suffix.lower() == ".xlsx":
        # Solo el export completo (Datos > Descargar a Excel, 1 año) va a las
        # planillas. El resumen semanal ahora sale del MISMO popup con 7 días y
        # tiene las mismas hojas: si pasa, pisa los fd_* con una sola semana.
        return ("fielddata", None) if "datos_fielddata" in n else (None, None)
    for fragmento, tipo in RUTEO_CATTLER:
        if fragmento in n:
            return ("cattler", tipo)
    return (None, None)


def publicar(rutas, fecha=None, staging="downloads/normalizados", log=print) -> dict:
    """
    rutas : lo que devuelve run_active_reports(), que es un DICT
            {clave_reporte: Path}. También acepta una lista de rutas.
    Devuelve {'normalizados': [...], 'subidos': {...}, 'errores': [...]}
    """
    fecha = fecha or _dt.date.today()
    staging = Path(staging)
    normalizados: list[Path] = []
    errores: list[str] = []

    if isinstance(rutas, dict):
        rutas = list(rutas.values())
    vistos, unicas = set(), []          # dos claves pueden apuntar al mismo archivo
    for r in rutas or []:
        k = str(Path(r).resolve())
        if k not in vistos:
            vistos.add(k)
            unicas.append(r)
    rutas = unicas

    for ruta in rutas or []:
        ruta = Path(ruta)
        origen, tipo = _clasificar(ruta)
        if origen is None:
            continue
        try:
            if origen == "cattler":
                p = normalizar_cattler(ruta, tipo, fecha, staging)
                normalizados.append(p)
                log("  ✓ %s -> %s" % (ruta.name, p.name))
            else:
                gen = normalizar_fielddata(ruta, fecha, staging)
                normalizados.extend(gen.values())
                log("  ✓ %s -> %d hojas" % (ruta.name, len(gen)))
        except ExportInvalido as e:
            # El export cambió de forma. No se sube: subirlo rompería la
            # planilla en silencio, que es peor que no tener dato nuevo.
            errores.append(str(e))
            log("  ! EXPORT INVÁLIDO, no se sube: %s" % e)
        except Exception as e:
            errores.append("%s: %r" % (ruta.name, e))
            log("  ! error normalizando %s: %r" % (ruta.name, e))
            traceback.print_exc()

    subidos: dict[str, str] = {}
    if normalizados:
        try:
            from exports.drive import subir
            log("Subiendo %d archivos a Drive" % len(normalizados))
            subidos = subir(normalizados, log=log)
        except Exception as e:
            errores.append("Drive: %r" % e)
            log("  ! Drive falló: %r" % e)

    return {"normalizados": normalizados, "subidos": subidos, "errores": errores}
