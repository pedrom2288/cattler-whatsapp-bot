"""
Login y utilidades de FieldData.
"""

import re
from datetime import datetime
from pathlib import Path


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def login(page, user: str, password: str) -> None:
    """Loguea en FieldData. Asume que la pagina ya esta cargada en la URL base."""
    print(f"[{now()}] [FieldData] Navegando a /login")
    page.goto("https://app.fielddata.ag/login")

    # Esperar a que el form de login este disponible (mas confiable que networkidle
    # en SPAs con polling continuo)
    page.get_by_test_id("email").wait_for(state="visible", timeout=30_000)

    print(f"[{now()}] [FieldData] Llenando credenciales")
    page.get_by_test_id("email").fill(user)
    page.get_by_test_id("password").fill(password)
    page.get_by_test_id("login-submit").click()

    # Esperar que cambie la URL fuera de /login (= login exitoso)
    page.wait_for_url(lambda url: "/login" not in url, timeout=30_000)
    print(f"[{now()}] [FieldData] Login OK")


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
    """Guarda el archivo descargado con nombre normalizado."""
    download_dir.mkdir(parents=True, exist_ok=True)
    date_stamp = datetime.now().strftime("%Y%m%d")

    suggested = download.suggested_filename or ""
    ext = Path(suggested).suffix.lower() or ".xlsx"

    final_name = f"{date_stamp}_{_slugify(prefix)}{ext}"
    final_path = download_dir / final_name
    download.save_as(final_path)
    print(f"[{now()}] [FieldData] Archivo guardado: {final_path}")
    return final_path
