"""
Reporte: Inventario de Insumos.  → Feedlot · control de precios de la dieta

Confirmar el nombre exacto de la tarjeta en sources/cattler/informes.py.
"""

from pathlib import Path

from sources.cattler.informes import descargar


def download(page, download_dir: Path, **config) -> Path:
    return descargar(page, download_dir, "inventario", **config)
