"""
Utilidades compartidas para los reportes: login, navegacion, descargas.
"""

from datetime import datetime
from pathlib import Path


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def login(page, user: str, password: str) -> None:
    """Loguea en Cattler. Asume que la pagina ya esta cargada en la URL base."""
    print(f"[{now()}] Llenando credenciales")
    page.get_by_test_id("USERNAME_INPUT").fill(user)
    page.get_by_test_id("PASSWORD_INPUT").fill(password)
    page.get_by_test_id("LOGIN_BUTTON").click()
    page.wait_for_load_state("networkidle")
    print(f"[{now()}] Login OK")


def open_reports_menu(page) -> None:
    """Abre el menu lateral de Reports."""
    page.get_by_test_id("REPORTS").get_by_role("img").click()
    page.wait_for_load_state("networkidle")


def go_back(page) -> None:
    """
    Vuelve atras desde la pantalla de un reporte al menu de Reports.
    Cattler tiene un boton 'ATRAS' visible en cada vista de reporte.
    """
    page.get_by_text("ATRAS", exact=True).click()
    page.wait_for_load_state("networkidle")


def save_download(download, download_dir: Path, prefix: str) -> Path:
    """Guarda el archivo descargado con un nombre estandarizado."""
    download_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suggested = download.suggested_filename or f"{prefix}_{timestamp}.csv"
    final_name = f"{timestamp}_{prefix}_{suggested}"
    final_path = download_dir / final_name
    download.save_as(final_path)
    print(f"[{now()}] Archivo guardado: {final_path}")
    return final_path
