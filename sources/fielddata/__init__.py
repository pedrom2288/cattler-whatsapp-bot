"""
Fuente: FieldData (https://app.fielddata.ag/)
"""

from sources.fielddata.login import login
from sources.fielddata import resumen_semanal, datos_excel

REPORTS = {
    "resumen_semanal": {
        "name": "Resumen Semanal de Campo",
        "download_fn": resumen_semanal.download,
        "config_keys": [],
    },
    # --- Para las planillas, no para WhatsApp --------------------------------
    # Datos > Descargar a Excel. Es OTRO boton y OTRO archivo: 19 hojas contra
    # las ~27 del Resumen Semanal. De aca salen los 8 CSV de Rodeos y el
    # FD_CAMPO de Feedlot.
    #
    # No pisa al Resumen Semanal: briefing/kpis.py busca por sufijo
    # "fielddata_resumen.xlsx" y este archivo se llama "_datos_fielddata.xlsx".
    # Verificado el 28/08/2026 con los dos archivos en la misma carpeta.
    "datos_excel": {
        "name": "Datos FieldData",
        "download_fn": datos_excel.download,
        "config_keys": [],
        "whatsapp": False,
    },
}

BASE_URL = "https://app.fielddata.ag/"

CREDS_ENV = {
    "user": "FIELDDATA_USER",
    "password": "FIELDDATA_PASSWORD",
    "url": "FIELDDATA_URL",
}
