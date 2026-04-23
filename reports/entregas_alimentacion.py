"""
Reporte: Entregas de Alimentacion.

Tiene un filtro adicional de 'timeframe' (ej. 'Por dieta, Mensual').
El valor se pasa por config['timeframe'].

Pre-requisito: el menu de Reports debe estar abierto.
"""

from pathlib import Path
from reports.base import now, save_download


def download(page, download_dir: Path, **config) -> Path:
    timeframe = config.get("timeframe", "Por dieta, Mensual")

    print(f"[{now()}] Entrando a 'Entregas de Alimentacion'")
    page.get_by_text("Entregas de alimentacion").click()
    page.wait_for_load_state("networkidle")

    print(f"[{now()}] Seleccionando timeframe: '{timeframe}'")
    page.get_by_test_id("FORMINPUT_detail_n_timeframe").click()
    page.get_by_text(timeframe).click()

    print(f"[{now()}] Obteniendo datos")
    page.get_by_role("button", name="Obtener Datos").click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(2000)

    print(f"[{now()}] Descargando CSV")
    with page.expect_download(timeout=60_000) as download_info:
        page.get_by_role("button", name="CSV").click()
    csv_download = download_info.value

    return save_download(csv_download, download_dir, prefix="entregas_alimentacion")
