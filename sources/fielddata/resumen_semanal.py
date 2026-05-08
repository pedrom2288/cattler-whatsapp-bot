"""
Reporte: Resumen Semanal de Campo (FieldData).

Descarga el XLSX con los datos de los ultimos 7 dias, marcando los 4
checkboxes de categorias (Ganaderos, Agricultura, Tareas, Otros).

El XLSX devuelto trae 27 hojas. El converter posterior se encarga de
filtrar las que estan vacias y armar el PDF final.
"""

from datetime import date, timedelta
from pathlib import Path
from sources.fielddata.login import now, save_download


def download(page, download_dir: Path, **config) -> Path:
    """
    Descarga el resumen semanal. Asume que ya estamos logueados.
    Las fechas son automaticas: ultimos 7 dias hasta hoy.
    """
    today = date.today()
    seven_days_ago = today - timedelta(days=7)

    # Formato que espera el input de FieldData: DD/MM/YYYY
    date_from = seven_days_ago.strftime("%d/%m/%Y")
    date_to = today.strftime("%d/%m/%Y")

    print(f"[{now()}] Rango de fechas: {date_from} -> {date_to}")

    # Esperar a que cargue el header del dashboard (el texto "Nueva Tarea" es
    # un indicador estable; aparece cuando el header termina de renderizar).
    print(f"[{now()}] Esperando que cargue el dashboard")
    page.get_by_text("Nueva Tarea").first.wait_for(state="visible", timeout=60_000)
    page.wait_for_timeout(1500)

    # Click en el icono de descarga.
    # El boton tiene un SVG de Tabler Icons (clase 'tabler-icon-download') que es
    # estable. El aria-label "Descarga tus datos en Excel" solo aparece on-hover,
    # asi que NO lo usamos. En su lugar clickeamos el SVG mismo.
    print(f"[{now()}] Click en icono de descarga")
    page.locator("svg.tabler-icon-download").first.click()
    page.wait_for_timeout(1000)

    # Esperar a que el popup este abierto (input de fecha visible)
    print(f"[{now()}] Esperando popup")
    page.get_by_placeholder("DD/MM/YYYY").first.wait_for(state="visible", timeout=10_000)

    # El segundo input ya viene con la fecha de hoy por default,
    # asi que solo tenemos que escribir el primero (fecha desde).
    print(f"[{now()}] Seleccionando fecha desde: {date_from}")
    date_input = page.get_by_placeholder("DD/MM/YYYY").first
    date_input.click()
    date_input.press("ControlOrMeta+A")
    date_input.fill(date_from)
    date_input.press("Tab")
    page.wait_for_timeout(500)

    # Marcar los 4 checkboxes (vienen desmarcados por default)
    print(f"[{now()}] Marcando categorias")
    for label in ["Ganaderos", "Agricultura", "Tareas", "Otros"]:
        page.get_by_label(label, exact=True).check()

    # Click en Descargar
    print(f"[{now()}] Click en Descargar")
    with page.expect_download(timeout=60_000) as download_info:
        page.get_by_role("button", name="Descargar").click()
    xlsx_download = download_info.value

    return save_download(xlsx_download, download_dir, prefix="fielddata_resumen")
