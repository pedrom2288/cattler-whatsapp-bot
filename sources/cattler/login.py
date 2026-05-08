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
    # Si hay un boton ATRAS visible, estamos dentro de un reporte: salir primero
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
