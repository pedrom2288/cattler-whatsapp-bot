"""
Utilidades compartidas para los reportes: login, navegacion, descargas.
"""

import re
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


def _slugify(text: str) -> str:
    """Convierte texto a un slug seguro para nombres de archivo: minusculas, sin espacios ni acentos."""
    text = text.lower().strip()
    # Reemplazar acentos comunes
    replacements = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ñ": "n"}
    for orig, rep in replacements.items():
        text = text.replace(orig, rep)
    # Cualquier caracter que no sea alfanumerico o guion bajo -> guion bajo
    text = re.sub(r"[^a-z0-9_]+", "_", text)
    # Colapsar guiones bajos multiples y limpiar extremos
    text = re.sub(r"_+", "_", text).strip("_")
    return text


def save_download(download, download_dir: Path, prefix: str) -> Path:
    """
    Guarda el archivo descargado con un nombre normalizado:
    <fecha>_<prefix>.<ext>
    Ej: 20260423_existencias.csv

    Ignora el 'suggested_filename' de Cattler porque suele traer espacios
    y acentos. Usamos solo el prefix (que ya es slug-friendly).
    """
    download_dir.mkdir(parents=True, exist_ok=True)
    date_stamp = datetime.now().strftime("%Y%m%d")

    # Tomar la extension del suggested_filename si existe, sino .csv
    suggested = download.suggested_filename or ""
    ext = Path(suggested).suffix.lower() or ".csv"

    final_name = f"{date_stamp}_{_slugify(prefix)}{ext}"
    final_path = download_dir / final_name
    download.save_as(final_path)
    print(f"[{now()}] Archivo guardado: {final_path}")
    return final_path
