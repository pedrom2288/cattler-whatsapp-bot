"""
Reporte: Existencias de Hacienda.

Flujo nuevo de Cattler: hay que seleccionar la fecha de hoy en el datepicker,
lo que hace aparecer el boton "Obtener Datos". Despues se descarga el CSV.
"""

from pathlib import Path
from sources.cattler.login import now, save_download, open_reports_menu, select_today_and_obtener_datos


def download(page, download_dir: Path, **config) -> Path:
    open_reports_menu(page)

    print(f"[{now()}] Entrando a 'Existencias de Hacienda'")
    page.get_by_text("Existencias de Hacienda").click()
    page.wait_for_load_state("networkidle")

    # Seleccionar fecha de hoy -> aparece "Obtener Datos" -> click
    select_today_and_obtener_datos(page)

    print(f"[{now()}] Descargando CSV")
    with page.expect_download(timeout=60_000) as download_info:
        page.get_by_role("button", name="CSV").click()
    csv_download = download_info.value

    return save_download(csv_download, download_dir, prefix="existencias")
