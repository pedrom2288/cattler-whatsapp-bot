"""
Reporte: Entregas de Alimentacion.

Flujo: entrar, seleccionar timeframe, seleccionar fecha de hoy (aparece
"Obtener Datos"), click en Obtener Datos, descargar CSV.
"""

from pathlib import Path
from sources.cattler.login import now, save_download, open_reports_menu, select_today_and_obtener_datos


def download(page, download_dir: Path, **config) -> Path:
    timeframe = config.get("timeframe", "Por dieta, Mensual")

    open_reports_menu(page)

    print(f"[{now()}] Entrando a 'Entregas de Alimentacion'")
    page.get_by_text("Entregas de alimentacion").click()
    page.wait_for_load_state("networkidle")

    print(f"[{now()}] Seleccionando timeframe: '{timeframe}'")
    page.get_by_test_id("FORMINPUT_detail_n_timeframe").click()
    page.get_by_text(timeframe).click()
    page.wait_for_load_state("networkidle")

    # Seleccionar fecha de hoy -> aparece "Obtener Datos" -> click
    select_today_and_obtener_datos(page)

    print(f"[{now()}] Descargando CSV")
    with page.expect_download(timeout=60_000) as download_info:
        page.get_by_role("button", name="CSV").click()
    csv_download = download_info.value

    return save_download(csv_download, download_dir, prefix="entregas_alimentacion")
