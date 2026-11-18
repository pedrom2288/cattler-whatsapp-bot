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

    # CAMBIO 17/11/2026: el popup ya no tiene placeholder "DD/MM/YYYY". Ahora es
    # el modal "Descargar a Excel" con dos campos de fecha (RANGO DE FECHAS).
    # Se busca el primer campo de texto del modal; si no se puede escribir la
    # fecha, se sigue con el rango que trae (1 año) y kpis.py filtra a 7 días.
    print(f"[{now()}] Esperando popup")
    page.get_by_text("Descargar a Excel", exact=False).first.wait_for(state="visible", timeout=15_000)
    campo = None
    for loc in (page.get_by_placeholder("DD/MM/YYYY"),
                page.locator('[role="dialog"] input:not([type="checkbox"])'),
                page.locator('input:not([type="checkbox"]):not([type="hidden"])')):
        try:
            loc.first.wait_for(state="visible", timeout=3_000)
            campo = loc.first
            break
        except Exception:
            continue
    if campo is None:
        print(f"[{now()}] ! no encontre el campo de fecha, sigo con el rango por defecto")
    else:
        print(f"[{now()}] Seleccionando fecha desde: {date_from}")
        try:
            campo.click()
            page.keyboard.press("ControlOrMeta+A")
            page.keyboard.type(date_from.replace("/", ""), delay=40)
            page.keyboard.press("Tab")
            page.wait_for_timeout(500)
            valor = campo.input_value()
            if date_from not in valor:
                campo.fill(date_from)
                page.keyboard.press("Tab")
                page.wait_for_timeout(500)
            print(f"[{now()}] Fecha desde quedo en: {campo.input_value()}")
        except Exception as e:
            print(f"[{now()}] ! no pude escribir la fecha ({e}); sigo con el rango por defecto")

    # Marcar los 4 checkboxes (vienen desmarcados por default)
    print(f"[{now()}] Marcando categorias")
    for label in ["Ganaderos", "Agricultura", "Tareas", "Otros"]:
        try:
            page.get_by_label(label, exact=True).check(timeout=5_000)
        except Exception:
            print(f"[{now()}] ! no pude verificar el check '{label}', sigo")

    # Click en Descargar
    print(f"[{now()}] Click en Descargar")
    with page.expect_download(timeout=60_000) as download_info:
        page.get_by_role("button", name="Descargar", exact=True).click()
    xlsx_download = download_info.value

    return save_download(xlsx_download, download_dir, prefix="fielddata_resumen")
