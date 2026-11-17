"""
Reporte: Planilla de Recorrido.  → Feedlot · CT_RECORRIDO

No tiene datepicker: se entra a la tarjeta y se clickea OBTENER DATOS directo.
"""

from pathlib import Path

from sources.cattler.informes import descargar


def download(page, download_dir: Path, **config) -> Path:
    return descargar(page, download_dir, "recorrido", **config)
