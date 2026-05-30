"""
Login y utilidades de navegacion especificas de Cattler.
"""

import re
from datetime import datetime
from pathlib import Path


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def login(page, user: str, password: str) -> None:
    """Loguea en Cattler. Asume que la pagina ya esta cargada en la URL base."""
    print(f"[{now()}] [Cattler] Llenando credenciales")
    page.get_by_test_id("USERNAME_INPUT").fill(user)
    page.get_by_test_id("PASSWORD_INPUT").fill(password)
    page.get_by_test_id("LOGIN_BUTTON").click()
    page.wait_for_load_state("networkidle")
    print(f"[{now()}] [Cattler] Login OK")


def open_reports_menu(page) -> None:
    """
    Abre el menu lateral de Reports.
    Si estamos dentro de otro reporte (hay boton ATRAS visible), vuelve atras primero.
    """
    atras = page.get_by_text("ATRAS", exact=True)
    if atras.count() > 0 and atras.first.is_visible():
        atras.first.click()
        page.wait_for_load_state("networkidle")

    page.get_by_test_id("REPORTS").get_by_role("img").click()
    page.wait_for_load_state("networkidle")


def go_back(page) -> None:
    """Vuelve atras desde la pantalla de un reporte al menu de Reports."""
    page.get_by_text("ATRAS", exact=True).click()
    page.wait_for_load_state("networkidle")


def select_today_and_obtener_datos(page) -> None:
    """
    Flujo nuevo de Cattler: seleccionar la fecha de hoy en el datepicker hace
    aparecer el boton "Obtener Datos". Esta funcion abre el datepicker,
    selecciona hoy, confirma con "Ok" y clickea "Obtener Datos".

    El dia se selecciona con data-testid="undefined.day_YYYY-MM-DD".
    """
    from datetime import date

    today = date.today()
    day_testid = f"undefined.day_{today.strftime('%Y-%m-%d')}"

    print(f"[{now()}] Abriendo selector de fecha")
    # Abrir el datepicker. El campo FECHA esta cerca del label "FECHA".
    # Probamos varias estrategias por robustez.
    opened = False
    for strategy in (
        lambda: page.get_by_text("FECHA", exact=False).first.click(timeout=3000),
        lambda: page.locator("input[type='text']").last.click(timeout=3000),
    ):
        try:
            strategy()
            opened = True
            break
        except Exception:
            continue

    # Esperar a que aparezca la grilla del calendario y clickear el dia de hoy
    print(f"[{now()}] Seleccionando dia {today.strftime('%Y-%m-%d')}")
    day_cell = page.get_by_test_id(day_testid)
    day_cell.wait_for(state="visible", timeout=15_000)
    day_cell.click()

    # Confirmar con "Ok" si aparece
    try:
        ok_btn = page.get_by_role("button", name="Ok")
        if ok_btn.count() > 0 and ok_btn.first.is_visible():
            ok_btn.first.click()
    except Exception:
        pass

    page.wait_for_load_state("networkidle")

    # Ahora aparece "Obtener Datos"
    print(f"[{now()}] Click en Obtener Datos")
    obtener = page.get_by_role("button", name="Obtener Datos")
    obtener.wait_for(state="visible", timeout=15_000)
    obtener.click()
    page.wait_for_load_state("networkidle")

    # Esperar a que el boton CSV este disponible (= datos cargados)
    print(f"[{now()}] Esperando que carguen los datos")
    page.get_by_role("button", name="CSV").wait_for(state="visible", timeout=30_000)
    page.wait_for_timeout(2000)


def _slugify(text: str) -> str:
    """Convierte texto a un slug seguro para nombres de archivo."""
    text = text.lower().strip()
    replacements = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ñ": "n"}
    for orig, rep in replacements.items():
        text = text.replace(orig, rep)
    text = re.sub(r"[^a-z0-9_]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    return text


def save_download(download, download_dir: Path, prefix: str) -> Path:
    """Guarda el archivo descargado con nombre normalizado: <fecha>_<prefix>.<ext>"""
    download_dir.mkdir(parents=True, exist_ok=True)
    date_stamp = datetime.now().strftime("%Y%m%d")

    suggested = download.suggested_filename or ""
    ext = Path(suggested).suffix.lower() or ".csv"

    final_name = f"{date_stamp}_{_slugify(prefix)}{ext}"
    final_path = download_dir / final_name
    download.save_as(final_path)
    print(f"[{now()}] [Cattler] Archivo guardado: {final_path}")
    return final_path
