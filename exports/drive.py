"""
exports/drive.py — deja los CSV normalizados en la carpeta de Drive.

El bot deja archivos. No escribe ninguna planilla. Nunca al revés.

Dos modos de autenticación, se elige solo según qué Secret esté cargado:

  A · Service account  (si latranquerasa.com es Google Workspace)
      Secret: GDRIVE_SA_JSON  = el JSON de la cuenta de servicio, completo.
      La carpeta tiene que estar en una UNIDAD COMPARTIDA con la service
      account como Colaborador. En "Mi unidad" no sirve: una service account
      no tiene cuota propia y la subida falla con storageQuotaExceeded.

  B · Refresh token de una cuenta real  (si es una cuenta Gmail común)
      Secrets: GDRIVE_CLIENT_ID · GDRIVE_CLIENT_SECRET · GDRIVE_REFRESH_TOKEN
      Se genera una vez a mano y no vence mientras se use (Google revoca los
      refresh token de apps en modo Testing a los 7 días: publicar la app en
      la pantalla de consentimiento, aunque sea sin verificar).

En los dos casos:
  GDRIVE_FOLDER_ID = el id de la carpeta (lo que va después de /folders/ en la URL)

Si un archivo con el mismo nombre ya está en la carpeta, se ACTUALIZA en lugar
de crear un duplicado: correr el workflow dos veces el mismo día no deja dos
archivos, y el id del archivo no cambia (que es lo que la planilla registra
para no importar dos veces).

requirements.txt:
    google-api-python-client>=2.130
    google-auth>=2.29
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ALCANCE = ["https://www.googleapis.com/auth/drive.file"]


class DriveNoConfigurado(Exception):
    pass


def _credenciales():
    sa = os.environ.get("GDRIVE_SA_JSON", "").strip()
    if sa:
        from google.oauth2 import service_account
        info = json.loads(sa)
        return service_account.Credentials.from_service_account_info(info, scopes=ALCANCE)

    cid = os.environ.get("GDRIVE_CLIENT_ID", "").strip()
    sec = os.environ.get("GDRIVE_CLIENT_SECRET", "").strip()
    ref = os.environ.get("GDRIVE_REFRESH_TOKEN", "").strip()
    if cid and sec and ref:
        from google.oauth2.credentials import Credentials
        return Credentials(
            None,
            refresh_token=ref,
            client_id=cid,
            client_secret=sec,
            token_uri="https://oauth2.googleapis.com/token",
            scopes=ALCANCE,
        )

    raise DriveNoConfigurado(
        "Falta GDRIVE_SA_JSON o el trío GDRIVE_CLIENT_ID/SECRET/REFRESH_TOKEN")


def _servicio():
    from googleapiclient.discovery import build
    return build("drive", "v3", credentials=_credenciales(), cache_discovery=False)


def _buscar(svc, nombre: str, carpeta: str):
    consulta = ("name = '%s' and '%s' in parents and trashed = false"
                % (nombre.replace("'", "\\'"), carpeta))
    r = svc.files().list(
        q=consulta, fields="files(id,name)", pageSize=2,
        supportsAllDrives=True, includeItemsFromAllDrives=True,
    ).execute()
    archivos = r.get("files", [])
    return archivos[0]["id"] if archivos else None


def subir(rutas, carpeta: str | None = None, log=print) -> dict[str, str]:
    """
    rutas   : lista de Path/str de los CSV ya normalizados
    carpeta : id de la carpeta de Drive (default: GDRIVE_FOLDER_ID)
    Devuelve {nombre_archivo: id_en_drive}
    """
    from googleapiclient.http import MediaFileUpload

    carpeta = carpeta or os.environ.get("GDRIVE_FOLDER_ID", "").strip()
    if not carpeta:
        raise DriveNoConfigurado("Falta GDRIVE_FOLDER_ID")

    svc = _servicio()
    subidos: dict[str, str] = {}

    for ruta in rutas:
        ruta = Path(ruta)
        if not ruta.exists():
            log("  ! no existe, se saltea: %s" % ruta)
            continue

        medio = MediaFileUpload(str(ruta), mimetype="text/csv", resumable=False)
        existente = _buscar(svc, ruta.name, carpeta)

        if existente:
            r = svc.files().update(
                fileId=existente, media_body=medio,
                fields="id,name", supportsAllDrives=True,
            ).execute()
            log("  ~ actualizado %s (%d bytes)" % (r["name"], ruta.stat().st_size))
        else:
            r = svc.files().create(
                body={"name": ruta.name, "parents": [carpeta]},
                media_body=medio, fields="id,name", supportsAllDrives=True,
            ).execute()
            log("  + subido %s (%d bytes)" % (r["name"], ruta.stat().st_size))

        subidos[r["name"]] = r["id"]

    return subidos
