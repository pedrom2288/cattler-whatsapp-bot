"""
Fuente: Cattler (https://web.cattler.farm/)
"""

from sources.cattler.login import login
from sources.cattler import existencias, entregas_alimentacion

# Reportes disponibles en Cattler.
# Las claves son las que se usan en ACTIVE_REPORTS del .env.
REPORTS = {
    "existencias": {
        "name": "Existencias de Hacienda",
        "download_fn": existencias.download,
        "config_keys": [],
    },
    "entregas_alimentacion": {
        "name": "Entregas de Alimentacion",
        "download_fn": entregas_alimentacion.download,
        "config_keys": ["ENTREGAS_TIMEFRAME"],
    },
}

# URL base
BASE_URL = "https://web.cattler.farm/"

# Variables de entorno que esta fuente lee para credenciales
CREDS_ENV = {
    "user": "CATTLER_USER",
    "password": "CATTLER_PASSWORD",
    "url": "CATTLER_URL",
}
