"""
Reporte: Datos → Descargar a Excel.  → Rodeos (8 hojas) + Feedlot (FD_CAMPO)

Es OTRO botón, distinto del Resumen Semanal que ya baja el bot. Está en la
barra de arriba del dashboard, entre el ícono de WhatsApp y "Nueva Tarea".
No tiene texto: es solo un ícono de descarga, por eso se lo busca por
aria-label, por data-testid y, si no, por posición respecto de "Nueva Tarea".

Abre un modal "Descargar a Excel" con:
  RANGO DE FECHAS   por defecto el último año. Se deja como viene.
  SELECCIONAR DATOS Ganaderos ✓ · Ganadería por Caravana ☐ · Agricultura ✓ ·
                    Tareas ✓ · Otros ✓
Con esa selección por defecto salen 19 hojas: las 8 que consume Rodeos más
Lluvia, Novedades, Insumos, Finanzas y las órdenes. Verificado el 28/08/2026:
el .xlsx de 19 hojas produce CSV idénticos byte a byte al de 9 hojas.
Lo único imprescindible es que 'Ganaderos' quede tildado.
"""

from __future__ import annotations

import datetime as _dt
from pathlib import Path

from sources.cattler.obtener_datos import _primero_visible, diagnostico

URL_DASHBOARD = "https://app.fielddata.ag/dashboard/overview"


def now() -> str:
    return _dt.datetime.now().strftime("%H:%M:%S")


def _abrir_modal(page):
    """El ícono de descarga de la barra superior. No tiene texto."""
    cands = [
        ("testid excel", page.locator('[data-testid="excel-download-button"]')),
        ("aria-label", page.locator(
            '[aria-label*="descargar" i], [aria-label*="download" i], [aria-label*="excel" i]')),
        ("title", page.locator('[title*="descargar" i], [title*="excel" i]')),
        ("testid", page.locator(
            '[data-testid*="download" i], [data-testid*="export" i], [data-testid*="excel" i]')),
        # Posicional: es el botón inmediatamente anterior a "Nueva Tarea".
        ("antes de Nueva Tarea", page.get_by_role("button", name="Nueva Tarea")
            .locator("xpath=preceding::button[1]")),
    ]
    desc, loc = _primero_visible(page, cands, timeout=4_000)
    if loc is None:
        ruta = diagnostico(page, "fd_boton_descarga")
        raise RuntimeError(
            "No encontré el ícono de Descargar a Excel en la barra de FieldData. "
            "En %s.json mirá 'botones': el que buscamos no tiene texto, fijate "
            "su aria-label o su data-testid." % ruta)
    loc.click()

    # confirmar que el modal abrió
    try:
        page.locator('input[placeholder="DD/MM/AAAA"]:visible, input[placeholder="DD/MM/YYYY"]:visible, '
                     'label[for="date-range"]:visible').first.wait_for(state="visible", timeout=15_000)
    except Exception:
        ruta = diagnostico(page, "fd_modal")
        raise RuntimeError("Clickeé el ícono (%s) pero no abrió el modal. Ver %s.png"
                           % (desc, ruta))
    return desc


def _asegurar_ganaderos(page, categorias=("Ganaderos",)):
    """
    Desde nov-2026 el modal trae todas las categorías destildadas. Se tildan las
    pedidas. exact=True: "Ganaderos" no debe confundirse con "Movimientos Ganaderos".
    """
    for cat in categorias:
        try:
            cb = page.get_by_role("checkbox", name=cat, exact=True).first
            cb.wait_for(state="attached", timeout=3_000)
            if not cb.is_checked():
                cb.check(force=True)
                print("[%s] [FieldData] tildé '%s'" % (now(), cat))
        except Exception:
            print("[%s] [FieldData] no pude tildar '%s', sigo" % (now(), cat))
    return True


def _descargar(page, download_dir: Path) -> Path:
    cands = [
        ("botón del modal", page.locator(
            '[role="presentation"] button:has-text("Descargar"), [role="dialog"] button:has-text("Descargar")').last),
        ("por rol", page.get_by_role("button", name="Descargar", exact=True)),
        ("último Descargar", page.locator('button:has-text("Descargar")').last),
    ]
    desc, loc = _primero_visible(page, cands, timeout=4_000)
    if loc is None:
        ruta = diagnostico(page, "fd_boton_descargar")
        raise RuntimeError("No encontré el botón Descargar del modal. Ver %s.json" % ruta)

    print("[%s] [FieldData] Descargando (%s)" % (now(), desc))
    with page.expect_download(timeout=120_000) as info:
        loc.click()
    bajado = info.value

    download_dir = Path(download_dir)
    download_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(bajado.suggested_filename or "").suffix.lower() or ".xlsx"
    destino = download_dir / ("%s_datos_fielddata%s"
                              % (_dt.datetime.now().strftime("%Y%m%d"), ext))
    bajado.save_as(destino)
    print("[%s] [FieldData] Archivo guardado: %s" % (now(), destino))
    return destino


def download(page, download_dir: Path, **config) -> Path:
    page.goto(URL_DASHBOARD)          # recarga: cierra cualquier modal que haya quedado abierto
    page.get_by_text("Nueva Tarea").first.wait_for(state="visible", timeout=60_000)
    page.wait_for_timeout(1500)

    print("[%s] [FieldData] Abriendo 'Descargar a Excel'" % now())
    _abrir_modal(page)
    _asegurar_ganaderos(page)
    return _descargar(page, download_dir)
