"""
Login y utilidades de navegacion especificas de Cattler.
"""

import re
from datetime import datetime
from pathlib import Path


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _escribir(page, testid: str, valor: str) -> None:
    """
    Escribe en un campo de Cattler.

    CAMBIO 18/09/2026 — Cattler dejó de renderizar los campos de login como
    <input>. Ahora USERNAME_INPUT (y por las dudas PASSWORD_INPUT) son <div>
    con data-testid. Playwright los encuentra pero .fill() NO funciona sobre
    un div: "Element is not an <input>, <textarea> or [contenteditable]".

    Estrategia: intentar .fill() primero (por si vuelve a ser input algún día);
    si falla, hacer click en el elemento y escribir con el teclado, que anda
    sobre cualquier cosa enfocable. Antes se limpia con Ctrl/Cmd+A + Backspace.
    """
    loc = page.get_by_test_id(testid)
    loc.wait_for(state="visible", timeout=15_000)
    try:
        loc.fill(valor, timeout=3_000)
        return
    except Exception:
        pass

    # Fallback: el campo es un div. Foco + teclado.
    loc.click()
    try:
        # por si hay un input real anidado adentro del div
        inner = loc.locator("input, textarea, [contenteditable='true']").first
        inner.wait_for(state="visible", timeout=1_500)
        inner.click()
    except Exception:
        pass
    page.keyboard.press("ControlOrMeta+A")
    page.keyboard.press("Backspace")
    page.keyboard.type(valor, delay=25)


def login(page, user: str, password: str) -> None:
    """Loguea en Cattler. Asume que la pagina ya esta cargada en la URL base."""
    print(f"[{now()}] [Cattler] Llenando credenciales")
    _escribir(page, "USERNAME_INPUT", user)
    _escribir(page, "PASSWORD_INPUT", password)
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
    Selecciona la fecha en el datepicker y clickea "Obtener Datos".

    CAMBIO 28/08/2026 — el cuerpo se movió a sources/cattler/obtener_datos.py.
    La firma queda igual para no tocar existencias.py ni
    entregas_alimentacion.py. El selector del día ya no se ancla en el prefijo
    "undefined." (que era un bug de Cattler y lo arreglaron): busca por sufijo
    [data-testid$="day_AAAA-MM-DD"]. Si igual falla, deja un diagnóstico en
    downloads/ con la lista real de botones y data-testid de la página.

    OJO: Planilla de Recorrido NO tiene datepicker. Ese informe se baja por
    sources/cattler/informes.py, que no pasa por acá.
    """
    from sources.cattler.obtener_datos import seleccionar_fecha_y_obtener

    seleccionar_fecha_y_obtener(page)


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
