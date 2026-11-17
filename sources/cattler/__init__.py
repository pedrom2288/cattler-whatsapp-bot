"""
Fuente: Cattler (https://web.cattler.farm/)
"""

from sources.cattler.login import login
from sources.cattler import existencias, entregas_alimentacion, recorrido, inventario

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
    # --- Para las planillas, no para WhatsApp ---------------------------------
    # whatsapp=False: se bajan, se normalizan y se dejan en Drive, pero NO se
    # convierten a PDF ni se mandan. Sin esto cada reporte nuevo suma un
    # mensaje mas al grupo.
    "recorrido": {
        "name": "Planilla de Recorrido",
        "download_fn": recorrido.download,
        "config_keys": [],
        "whatsapp": False,
    },
    "inventario": {
        "name": "Inventario",
        "download_fn": inventario.download,
        "config_keys": [],
        "whatsapp": False,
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
