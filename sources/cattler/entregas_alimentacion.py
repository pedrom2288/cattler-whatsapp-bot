"""
Reporte: Entregas de Alimentacion.

CAMBIO 17/11/2026 — Cattler cambió la pantalla de INFORMES: la tarjeta ahora
dice "ENTREGAS DE ALIMENTACIÓN" (con tilde) y el buscador viejo
get_by_text("Entregas de alimentacion") no la encontraba. Pasa por el mismo
flujo que Existencias / Recorrido / Inventario (sources/cattler/informes.py):
entra por la descripción de la tarjeta, elige el período y clickea OBTENER
DATOS sin tocar el calendario.
"""

from pathlib import Path

from sources.cattler.login import now, open_reports_menu, save_download
from sources.cattler import obtener_datos as od


def download(page, download_dir: Path, **config) -> Path:
    timeframe = config.get("timeframe", "Por dieta, Mensual")

    open_reports_menu(page)

    print(f"[{now()}] Entrando a 'Entregas de Alimentacion'")
    od.abrir_informe(page, "Entregas de Alimentación",
                     "Histórico de todos los eventos de alimentación")

    print(f"[{now()}] Seleccionando período: '{timeframe}'")
    try:
        page.get_by_test_id("FORMINPUT_detail_n_timeframe").click(timeout=8_000)
        page.get_by_text(timeframe, exact=False).first.click(timeout=8_000)
        page.wait_for_load_state("networkidle")
    except Exception:
        od.diagnostico(page, "cattler_entregas_periodo")
        print(f"[{now()}] ! no pude elegir el período, sigo con el que viene puesto")

    print(f"[{now()}] Click en OBTENER DATOS")
    od.click_obtener_datos(page)

    print(f"[{now()}] Esperando que se genere el informe")
    _, boton_csv = od.esperar_resultado(page)

    print(f"[{now()}] Descargando CSV")
    with page.expect_download(timeout=60_000) as info:
        boton_csv.click()
    return save_download(info.value, download_dir, prefix="entregas_alimentacion")
