"""
Reporte: Existencias de Hacienda.  → PDF de WhatsApp

CAMBIO 28/08/2026 — Cattler cambió el flujo. Ya NO hay que abrir el datepicker:
se entra a la tarjeta, la fecha viene puesta en hoy, y OBTENER DATOS está
directo arriba a la derecha (confirmado con captura). El viejo
select_today_and_obtener_datos() abría un datepicker que dejaba un overlay
tapando el botón. Ahora pasa por el mismo flujo que Planilla de Recorrido.
"""

from pathlib import Path

from sources.cattler.informes import descargar


def download(page, download_dir: Path, **config) -> Path:
    return descargar(page, download_dir, "existencias", **config)
