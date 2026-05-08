# Cattler → WhatsApp Bot

Automatiza la descarga semanal de reportes desde [Cattler](https://web.cattler.farm/) y los envía como PDFs por WhatsApp todos los viernes a las 9 AM Argentina, sin intervención manual.

## Arquitectura

```
GitHub Actions (cron viernes 9 AM ARG)
        │
        ▼
    main.py
      ├── scraper.py              Playwright, 1 sesión de login
      │     └── reports/
      │           ├── existencias.py
      │           └── entregas_alimentacion.py
      ├── converter.py            CSV → PDF estilizado (ReportLab)
      └── whatsapp.py             Template + documento, 1 sola request
```

El runner de GitHub Actions se destruye al terminar cada corrida — **no queda ningún archivo guardado en ningún lado**.

## Prerequisitos

- Cuenta de WhatsApp Business + App de Meta con Cloud API configurada
- Token permanente de Meta (System User, expiración "Nunca")
- Template de WhatsApp aprobado con:
  - Header tipo **Document** (con PDF de ejemplo)
  - Body con 3 variables: `{{1}}` nombre, `{{2}}` reporte, `{{3}}` fecha
  - Category: **Utility**
- Cuenta de GitHub (gratis)

## Setup local

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

cp .env.example .env
# editá .env con tus credenciales reales
```

### Uso local

```bash
python main.py                         # Flujo completo
python scraper.py                      # Solo scraping, browser visible
python converter.py archivo.csv "Titulo" "Estancia Las Aves"   # Convertir CSV suelto
```

## Variables de entorno

| Variable | Descripción |
|---|---|
| `CATTLER_URL` | URL de Cattler (https://web.cattler.farm/) |
| `CATTLER_USER` / `CATTLER_PASSWORD` | Credenciales |
| `WHATSAPP_PHONE_NUMBER_ID` | ID del número en Meta |
| `WHATSAPP_ACCESS_TOKEN` | Token permanente |
| `WHATSAPP_RECIPIENTS` | Números destino separados por coma, sin `+`. **Argentina móvil: SIN el 9** |
| `WHATSAPP_TEMPLATE_NAME` | Nombre del template aprobado |
| `WHATSAPP_TEMPLATE_LANG` | Código de idioma del template (`es`, `es_AR`, etc.) |
| `RECIPIENT_NAME` | Nombre que aparece en {{1}} del template |
| `FEEDLOT_NAME` | Nombre del establecimiento, aparece en el header del PDF |
| `ACTIVE_REPORTS` | Reportes a correr: `existencias,entregas_alimentacion` |
| `ENTREGAS_TIMEFRAME` | Filtro para Entregas de Alimentación |

## Deploy en GitHub Actions

### Subir el código

```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/TU_USUARIO/cattler-whatsapp-bot.git
git push -u origin main
```

### Secrets y Variables

En el repo de GitHub: **Settings → Secrets and variables → Actions**.

**Secrets** (encriptados):
- `CATTLER_URL`, `CATTLER_USER`, `CATTLER_PASSWORD`
- `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_RECIPIENTS`

**Variables** (no sensibles):
- `WHATSAPP_API_VERSION` = `v21.0`
- `WHATSAPP_TEMPLATE_NAME`, `WHATSAPP_TEMPLATE_LANG`, `RECIPIENT_NAME`
- `FEEDLOT_NAME`
- `ACTIVE_REPORTS`, `ENTREGAS_TIMEFRAME`

### Workflows incluidos

- **`weekly-report.yml`**: corre todos los viernes 9 AM Argentina. El cron es `0 12 * * 5` (12:00 UTC).
- **`keepalive.yml`**: hace un commit vacío el 1° de cada mes para evitar que GitHub pause el cron por inactividad.

### Notificaciones de fallos

GitHub te manda email automáticamente cuando un workflow falla, **siempre que tengas las notificaciones activadas**. Para configurarlo:

1. Entrá a [github.com/settings/notifications](https://github.com/settings/notifications)
2. En la sección **"Actions"**:
   - ✅ **Send notifications for failed workflows only**
   - ✅ Marcá "Email" como canal de notificación
3. Verificá tu email primario en [github.com/settings/emails](https://github.com/settings/emails)

A partir de ahí, si un viernes el workflow falla, te llega un email automáticamente con el link al run que falló. No necesitás monitorear manualmente.

---

## Agregar un reporte nuevo (guía paso a paso)

Digamos que querés agregar un reporte que se llame "Consumos Semanales" en Cattler.

### Paso 1: Grabar el flujo con Playwright codegen

En tu máquina local, corré:

```bash
playwright codegen https://web.cattler.farm/
```

Se abren dos ventanas: un Chromium (donde interactuás) y el Playwright Inspector (que graba el código).

En el Chromium:
1. Hacé login normal
2. Clickeá REPORTS
3. Clickeá el reporte que querés automatizar
4. Configurá los filtros como los querés para la automatización (fechas, corrales, timeframe, etc.)
5. Click en "Obtener Datos"
6. Click en "CSV" y dejá que descargue

En el Inspector vas a ver el código Python generado. Copiálo, te va a servir de referencia.

### Paso 2: Crear el módulo del reporte

Creá un archivo nuevo: `reports/consumos_semanales.py`

Plantilla base:

```python
"""
Reporte: Consumos Semanales.
"""

from pathlib import Path
from reports.base import now, save_download


def download(page, download_dir: Path, **config) -> Path:
    print(f"[{now()}] Entrando a 'Consumos Semanales'")
    page.get_by_text("Consumos Semanales").click()
    page.wait_for_load_state("networkidle")

    # Si hay filtros, configurarlos acá.
    # Ejemplo con un dropdown:
    # page.get_by_test_id("FORMINPUT_nombre_del_campo").click()
    # page.get_by_text(config.get("opcion_filtro", "default")).click()

    print(f"[{now()}] Obteniendo datos")
    page.get_by_role("button", name="Obtener Datos").click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(2000)

    print(f"[{now()}] Descargando CSV")
    with page.expect_download(timeout=60_000) as download_info:
        page.get_by_role("button", name="CSV").click()
    csv_download = download_info.value

    return save_download(csv_download, download_dir, prefix="consumos_semanales")
```

Ajustá los `get_by_text` y selectores según lo que te mostró el codegen.

### Paso 3: Registrar el reporte

Editá `reports/__init__.py` y agregá el nuevo reporte:

```python
from reports import existencias, entregas_alimentacion, consumos_semanales  # <-- import nuevo

REPORTS = {
    "existencias": { ... },
    "entregas_alimentacion": { ... },
    "consumos_semanales": {                       # <-- entrada nueva
        "name": "Consumos Semanales",
        "download_fn": consumos_semanales.download,
        "config_keys": [],  # o ["CONSUMOS_PERIODO"] si tiene filtros parametrizables
    },
}
```

### Paso 4: Si tiene filtros parametrizables

Si el reporte usa un valor que puede cambiar (como un período, corral, categoría):

**En `main.py`**, agregá la config al dict `report_configs`:

```python
report_configs = {
    "entregas_alimentacion": {
        "timeframe": os.environ.get("ENTREGAS_TIMEFRAME", "Por dieta, Mensual"),
    },
    "consumos_semanales": {                                          # nuevo
        "periodo": os.environ.get("CONSUMOS_PERIODO", "Ultima semana"),
    },
}
```

**En `.env` local y en GitHub Variables**, agregá la nueva variable:

```
CONSUMOS_PERIODO=Ultima semana
```

### Paso 5: Activar el reporte

Editá la variable `ACTIVE_REPORTS` (en local `.env` y en GitHub Variables):

```
ACTIVE_REPORTS=existencias,entregas_alimentacion,consumos_semanales
```

### Paso 6: Probar

Local:
```bash
python main.py
```

Después commit, push, y disparo manual en GitHub Actions para confirmar que anda en el runner.

---

## Agregar más destinatarios

**Para cada número nuevo**, si estás con el número de prueba de Meta, primero hay que agregarlo a la lista de destinatarios autorizados:

1. Meta for Developers → API Setup → sección "To" → "Manage phone number list"
2. Agregar el número (formato internacional con `+`)
3. Meta manda un código por WhatsApp, se carga, queda verificado

Después, editar el secret `WHATSAPP_RECIPIENTS` en GitHub (Settings → Secrets):

```
541137850082,541145678900,541122334455
```

**Argentinos móviles: SIN el 9**. Ej: `+54 9 11 3785 0082` → `541137850082`.

---

## Troubleshooting

### El scraper tira timeout
- Bajá el artifact "error-screenshots" del run fallido en GitHub Actions
- La captura muestra dónde se quedó colgado
- Los `data-testid` de Cattler pueden haber cambiado → grabá de nuevo con `playwright codegen` y ajustá los selectores

### `132001 Template does not exist`
- Verificá en Meta Business Manager que el template esté en estado "Approved"
- Confirmá que `WHATSAPP_TEMPLATE_NAME` y `WHATSAPP_TEMPLATE_LANG` coincidan exactamente

### `132012 Parameter format does not match`
- El header del template espera otro tipo de archivo
- Verificá que el sample del template sea un PDF (si estás mandando PDFs)

### `131030 Recipient not in allowed list`
- Estás mandando a un número que no está verificado en el sandbox de Meta
- Agregalo en API Setup → Manage phone number list

### WhatsApp devuelve 200 pero no llega el mensaje
- Chequeá en Meta Business Manager → Insights si hay algún problema de calidad/cuota
- Si es la primera vez que un número recibe del bot, WhatsApp a veces demora

### El cron no se dispara los viernes
- El `keepalive.yml` ya maneja el tema de los 60 días de inactividad
- Si aun así falla, verificá en **Settings → Actions → General** que los workflows estén habilitados

---

## Mantenimiento esperado

| Cada cuánto | Qué puede pasar | Tiempo para arreglar |
|---|---|---|
| ~Anual | Cattler cambia algún selector | 10-30 min (grabar codegen + ajustar) |
| ~6 meses | Meta deprecia la versión de API | 1 min (cambiar `WHATSAPP_API_VERSION` en Variables) |
| Nunca (con keepalive) | GitHub pausa el cron | No aplica |
| Nunca | Token expira | No aplica (es permanente) |
