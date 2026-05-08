"""
Fuente: FieldData (https://app.fielddata.ag/)
"""

from sources.fielddata.login import login
from sources.fielddata import resumen_semanal

REPORTS = {
    "resumen_semanal": {
        "name": "Resumen Semanal de Campo",
        "download_fn": resumen_semanal.download,
        "config_keys": [],
    },
}

BASE_URL = "https://app.fielddata.ag/"

CREDS_ENV = {
    "user": "FIELDDATA_USER",
    "password": "FIELDDATA_PASSWORD",
    "url": "FIELDDATA_URL",
}
