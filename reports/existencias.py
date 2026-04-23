"""
Reporte: Existencias de Hacienda.

Pre-requisito: el menu de Reports debe estar abierto.
Post-condicion: queda en la vista del reporte; el caller debe volver atras
si quiere correr otro reporte despues.
"""

from pathlib import Path
from reports.base import now, save_download


def download(page, download_dir: Path, **config) -> Path:
    print(f"[{now()}] Entrando a 'Existencias de Hacienda'")
    page.get_by_text("Existencias de Hacienda").click()
    page.wait_for_load_state("networkidle")

    print(f"[{now()}] Obteniendo datos")
    page.get_by_role("button", name="Obtener Datos").click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(2000)  # buffer por render async

    print(f"[{now()}] Descargando CSV")
    with page.expect_download(timeout=60_000) as download_info:
        page.get_by_role("button", name="CSV").click()
    csv_download = download_info.value

    return save_download(csv_download, download_dir, prefix="existencias")
