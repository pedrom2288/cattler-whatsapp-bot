"""
sources/cattler/informes.py — un solo flujo para todos los informes de Cattler.

Sumar un informe nuevo = agregar una fila en INFORMES. No se toca el flujo.

HALLAZGO (capturas del 28/08): PLANILLA DE RECORRIDO **no tiene datepicker**.
Se entra a la tarjeta y el botón OBTENER DATOS ya está ahí, arriba a la
derecha. Por eso el informe que necesita la planilla de Feedlot no depende
del datepicker roto.

Los botones de descarga son DESCARGAR PDF y DESCARGAR CSV, no "CSV" a secas.
"""

from __future__ import annotations

from pathlib import Path

from sources.cattler.login import now, open_reports_menu, save_download
from sources.cattler import obtener_datos as od

# clave -> cómo se baja.
#   tarjeta : título de la tarjeta en la pantalla INFORMES
#   ancla   : texto único de esa tarjeta. Obligatorio cuando el título aparece
#             dentro de la descripción de otra tarjeta (caso INVENTARIO)
#   fecha   : True = tiene datepicker · False = no tiene · "opcional" = no sabemos
#   prefijo : con qué nombre lo guarda save_download()
INFORMES = {
    "recorrido": {
        "tarjeta": "Planilla de Recorrido",
        "ancla": None,
        "fecha": False,
        "prefijo": "recorrido",
    },
    "existencias": {
        # Confirmado 28/08: OBTENER DATOS directo, la fecha viene en hoy.
        # No hace falta abrir el datepicker.
        "tarjeta": "Existencias de Hacienda",
        "ancla": "Reportes de inventario de hacienda",
        "fecha": False,
        "prefijo": "existencias",
    },
    "inventario": {
        # Sección ALIMENTACIÓN & SANIDAD. La tarjeta se llama solo "INVENTARIO",
        # y esa palabra aparece también en la descripción de ANIMALES
        # INDIVIDUALES y de EXISTENCIAS DE HACIENDA: por eso va por el ancla.
        # Tiene datepicker (rango), pero NO hace falta tocarlo: se genera con el
        # rango que viene puesto. Abrirlo dejaba un overlay tapando OBTENER DATOS.
        "tarjeta": "Inventario",
        "ancla": "Inventario y movimientos históricos",
        "fecha": False,
        "prefijo": "inventario",
    },
}


def descargar(page, download_dir: Path, clave: str, fecha=None, **config) -> Path:
    if clave not in INFORMES:
        raise ValueError("Informe de Cattler desconocido: %r" % clave)
    inf = INFORMES[clave]

    open_reports_menu(page)

    print("[%s] Entrando a '%s'" % (now(), inf["tarjeta"]))
    od.abrir_informe(page, inf["tarjeta"], inf.get("ancla"))

    modo = inf.get("fecha", False)
    if modo:
        od.elegir_fecha(page, fecha, obligatorio=(modo != "opcional"))

    print("[%s] Click en OBTENER DATOS" % now())
    od.click_obtener_datos(page)

    print("[%s] Esperando que se genere el informe" % now())
    _, boton_csv = od.esperar_resultado(page)

    print("[%s] Descargando CSV" % now())
    with page.expect_download(timeout=60_000) as info:
        boton_csv.click()

    return save_download(info.value, download_dir, prefix=inf["prefijo"])
