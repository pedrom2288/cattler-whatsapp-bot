# Cattler → WhatsApp Bot

Automatiza la descarga semanal de reportes desde [Cattler](https://web.cattler.farm/) y los envía por WhatsApp todos los viernes a las 9 AM Argentina, sin intervención manual.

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
      ├── converter.py            CSV → XLSX estilizado
      └── whatsapp.py             Template + documento, 1 sola request
```

El runner de GitHub Actions se destruye al terminar cada corrida — **no queda ningún archivo guardado en ningún lado** (ni en tu Mac, ni en GitHub, ni en los logs).

## Prerequisitos

- Cuenta de WhatsApp Business + App de Meta con Cloud API configurada
- Token permanente de Meta (System User, expiración "Nunca")
- Template de WhatsApp aprobado con:
  - Header tipo **Document**
  - Body con 3 variables: `{{1}}` nombre, `{{2}}` reporte, `{{3}}` fecha
  - Category: **Utility**
- Cuenta de GitHub (gratis)

## Setup local (para desarrollar y probar)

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
# Flujo completo end-to-end
python main.py

# Solo scraping (sin mandar WhatsApp)
python scraper.py

# Convertir un CSV a XLSX sueltito
python converter.py downloads/algun.csv "Nombre Hoja"
```

## Deploy en GitHub Actions

### 1. Subir el código a GitHub

```bash
cd ~/Desktop/cattler-whatsapp-bot

# Inicializar git (si no lo hiciste)
git init
git add .
git commit -m "Initial commit"

# Crear repo en github.com/new (puede ser privado)
# Despues conectarlo:
git remote add origin https://github.com/TU_USUARIO/cattler-whatsapp-bot.git
git branch -M main
git push -u origin main
```

**Importante**: el `.gitignore` ya excluye `.env` y `downloads/`, así que tus credenciales nunca van a subirse al repo. Verificá con `git status` antes del commit inicial que NO aparezca `.env` en la lista.

### 2. Configurar variables en GitHub

En el repo de GitHub, andá a **Settings → Secrets and variables → Actions**. Vas a cargar dos tipos de cosas:

**Secrets (datos sensibles, encriptados):** click en "New repository secret" para cada uno:

| Secret | Valor |
|---|---|
| `CATTLER_URL` | `https://web.cattler.farm/` |
| `CATTLER_USER` | Tu usuario de Cattler |
| `CATTLER_PASSWORD` | Tu password de Cattler |
| `WHATSAPP_PHONE_NUMBER_ID` | El ID del número (ej: `1008264532380827`) |
| `WHATSAPP_ACCESS_TOKEN` | El token permanente (empieza con `EAAW...`) |
| `WHATSAPP_RECIPIENTS` | Números destino separados por coma. **AR sin el 9**: `541137850082` |

**Variables (no sensibles):** solapa "Variables" → "New repository variable":

| Variable | Valor |
|---|---|
| `WHATSAPP_API_VERSION` | `v21.0` |
| `WHATSAPP_TEMPLATE_NAME` | `reporte_semanal_cattler` |
| `WHATSAPP_TEMPLATE_LANG` | `es` |
| `RECIPIENT_NAME` | `Pedro` |
| `ACTIVE_REPORTS` | `existencias,entregas_alimentacion` |
| `ENTREGAS_TIMEFRAME` | `Por dieta, Mensual` |

### 3. Probar el workflow a mano

No es necesario esperar al viernes para probar:

1. En el repo, andá a la solapa **Actions**
2. En el panel izquierdo, elegí **"Reporte Semanal Cattler"**
3. Click en **"Run workflow"** (botón arriba a la derecha) → **Run workflow**
4. Observá el run que se crea. Tarda ~3-5 min.
5. Si todo anda bien, recibís los dos reportes por WhatsApp.
6. Si falla, hacé click en el run → job "run-report" para ver los logs. Si hubo error en el scraper, vas a encontrar un artifact "error-screenshots" con la captura.

### 4. Cron automático

Una vez que el workflow anduvo manualmente, **no tenés que hacer nada más**. Todos los viernes a las 12:00 UTC (09:00 Argentina) GitHub lo ejecuta solo.

El schedule es: `0 12 * * 5` (minuto=0, hora=12 UTC, día-mes=*, mes=*, día-semana=viernes).

> **Nota sobre puntualidad**: GitHub Actions puede tener delays de 5-15 min en horarios de alta carga. Si necesitás precisión al minuto, Railway es una mejor opción. Para un reporte semanal no es un problema.

## Agregar un reporte nuevo

1. Grabar el flujo con `playwright codegen https://web.cattler.farm/`
2. Crear `reports/<nombre>.py` con:

```python
from pathlib import Path
from reports.base import now, save_download

def download(page, download_dir: Path, **config) -> Path:
    page.get_by_text("Nombre del Reporte en Cattler").click()
    # ... tus filtros ...
    page.get_by_role("button", name="Obtener Datos").click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(2000)
    with page.expect_download(timeout=60_000) as dl:
        page.get_by_role("button", name="CSV").click()
    return save_download(dl.value, download_dir, prefix="nombre_corto")
```

3. Registrarlo en `reports/__init__.py`
4. Agregarlo a `ACTIVE_REPORTS` (variable de GitHub)
5. Commit + push → el workflow lo toma en la próxima corrida

## Agregar un destinatario

Simplemente editar el secret `WHATSAPP_RECIPIENTS` en GitHub, separando los números con coma:

```
541137850082,541198765432,541122334455
```

Acordate: si el destinatario usa Argentina móvil, va **sin el 9**.

## Troubleshooting

### El scraper tira timeout
Descargá el artifact "error-screenshots" del run fallido en GitHub Actions. La captura te muestra en qué parte se quedó colgado. Los selectores de Cattler pueden haber cambiado — actualizá el módulo correspondiente en `reports/`.

### WhatsApp devuelve error 131026 "Message Undeliverable"
Meta está limitando el envío porque el template puede haber caído de calidad, el destinatario puede haber bloqueado el número, o hay un problema de cuota. Revisar en Meta Business Manager → WhatsApp Manager → Insights.

### WhatsApp devuelve error 132001 "Template does not exist"
Revisar que `WHATSAPP_TEMPLATE_NAME` y `WHATSAPP_TEMPLATE_LANG` coincidan EXACTO con lo que figura en Meta Business Manager → Templates. El código de idioma es case-sensitive (`es` ≠ `es_AR`).

### El run no se dispara automáticamente los viernes
GitHub Actions desactiva los crons si el repo lleva 60 días sin commits. Para mantenerlo vivo, alcanza con hacer cualquier commit cada tanto (actualizar el README, por ejemplo). Alternativa: agregar un workflow que haga un "keepalive" commit mensual.
