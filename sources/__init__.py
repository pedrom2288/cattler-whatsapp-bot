"""
Registro de fuentes de datos disponibles.

Cada fuente (Cattler, FieldData, etc) es un modulo en sources/<nombre>/
que expone:
  - REPORTS: dict de reportes disponibles en esa fuente
  - login(page, user, password): funcion de login

Para agregar una fuente nueva:
1. Crear sources/<nombre>/ con __init__.py, login.py y los reportes
2. Importarla aca y agregarla a SOURCES
3. Configurar credenciales en variables de entorno
"""

from sources import cattler, fielddata

SOURCES = {
    "cattler": cattler,
    "fielddata": fielddata,
}
