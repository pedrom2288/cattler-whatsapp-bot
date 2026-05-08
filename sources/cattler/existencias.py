"""
Reporte: Existencias de Hacienda.
"""

from pathlib import Path
from sources.cattler.login import now, save_download, open_reports_menu


def download(page, download_dir: Path, **config) -> Path:
    # Asegurar menu de reports abierto
    open_reports_menu(page)

    print(f"[{now()}] Entrando a 'Existencias de Hacienda'")
    page.get_by_text("Existencias de Hacienda").click()
    page.wait_for_load_state("networkidle")

    print(f"[{now()}] Obteniendo datos")
    page.get_by_role("button", name="Obtener Datos").click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(2000)

    print(f"[{now()}] Descargando CSV")
    with page.expect_download(timeout=60_000) as download_info:
        page.get_by_role("button", name="CSV").click()
    csv_download = download_info.value

    return save_download(csv_download, download_dir, prefix="existencias")
