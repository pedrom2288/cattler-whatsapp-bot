"""
Registro de reportes disponibles.

Para agregar un reporte nuevo:
1. Crear reports/<nombre>.py con una funcion download(page, download_dir, **config) -> Path
2. Registrarlo aca en REPORTS
3. Agregar su clave a ACTIVE_REPORTS en .env
"""

from reports import existencias, entregas_alimentacion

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
