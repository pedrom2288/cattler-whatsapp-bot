"""
Orquestador del scraping multi-fuente.

Para cada fuente activa (cattler, fielddata, etc):
1. Abre una sesion de navegador
2. Loguea en esa fuente
3. Corre todos los reportes activos de esa fuente
4. Cierra la sesion

Las fuentes se procesan en orden, y cada una tiene su propia sesion
para evitar conflictos de cookies/auth entre plataformas.
"""

import os
from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from sources import SOURCES


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def run_active_reports(
    active_reports_by_source: dict[str, list[str]],
    download_dir: str,
    report_configs: dict[str, dict] | None = None,
    headless: bool = True,
) -> dict[str, Path]:
    """
    Ejecuta todos los reportes activos agrupados por fuente.

    Args:
        active_reports_by_source: { 'cattler': ['existencias', ...], 'fielddata': [...] }
        download_dir: carpeta donde guardar los archivos descargados
        report_configs: { 'existencias': {...}, ... } - configs especificas por reporte
        headless: si correr el browser en modo headless

    Retorna: { clave_reporte: Path_al_csv } unificado de todas las fuentes.
    """
    download_path = Path(download_dir)
    download_path.mkdir(parents=True, exist_ok=True)
    report_configs = report_configs or {}
    results: dict[str, Path] = {}

    for source_key, report_keys in active_reports_by_source.items():
        if not report_keys:
            continue
        if source_key not in SOURCES:
            print(f"[WARN] Fuente desconocida: '{source_key}'. Ignorando.")
            continue

        source = SOURCES[source_key]
        print(f"\n[{now()}] === Fuente: {source_key.upper()} ===")

        # Leer credenciales segun el manifest de la fuente
        creds_env = source.CREDS_ENV
        url = os.environ[creds_env["url"]]
        user = os.environ[creds_env["user"]]
        password = os.environ[creds_env["password"]]

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            context = browser.new_context(accept_downloads=True)
            page = context.new_page()
            page.set_default_timeout(30_000)

            try:
                print(f"[{now()}] Abriendo {url}")
                page.goto(url)
                source.login(page, user, password)

                # Correr cada reporte activo de esta fuente
                for i, key in enumerate(report_keys):
                    if key not in source.REPORTS:
                        print(f"[WARN] Reporte '{key}' no existe en {source_key}. Ignorando.")
                        continue

                    report = source.REPORTS[key]
                    print(f"\n[{now()}] --- Reporte {i+1}/{len(report_keys)}: {report['name']} ---")

                    config = report_configs.get(key, {})
                    csv_path = report["download_fn"](page, download_path, **config)
                    results[key] = csv_path

            except PlaywrightTimeoutError as e:
                screenshot_path = (
                    download_path / f"error_{source_key}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                )
                try:
                    page.screenshot(path=str(screenshot_path), full_page=True)
                except Exception:
                    pass
                raise RuntimeError(
                    f"Timeout en scraper ({source_key}). Screenshot: {screenshot_path}. Error: {e}"
                ) from e
            finally:
                context.close()
                browser.close()

    print(f"\n[{now()}] Scraping completado. {len(results)} reporte(s) descargado(s).")
    return results


def parse_active_reports_env(active_reports_str: str) -> dict[str, list[str]]:
    """
    Parsea la variable ACTIVE_REPORTS al formato { source: [report_keys] }.

    Formato del env:
      ACTIVE_REPORTS=cattler:existencias,cattler:entregas_alimentacion,fielddata:lluvias

    Retro-compatibilidad: si no hay prefijo 'fuente:', se asume 'cattler'.
      ACTIVE_REPORTS=existencias,entregas_alimentacion -> {'cattler': ['existencias', 'entregas_alimentacion']}
    """
    grouped: dict[str, list[str]] = {}
    for token in active_reports_str.split(","):
        token = token.strip()
        if not token:
            continue
        if ":" in token:
            source, report = token.split(":", 1)
            source = source.strip()
            report = report.strip()
        else:
            # Retro-compat: sin prefijo, asumir cattler
            source = "cattler"
            report = token
        grouped.setdefault(source, []).append(report)
    return grouped


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()

    active_str = os.environ.get("ACTIVE_REPORTS", "cattler:existencias")
    active_by_source = parse_active_reports_env(active_str)

    configs = {
        "entregas_alimentacion": {
            "timeframe": os.environ.get("ENTREGAS_TIMEFRAME", "Por dieta, Mensual"),
        },
    }

    results = run_active_reports(
        active_reports_by_source=active_by_source,
        download_dir=os.environ.get("DOWNLOAD_DIR", "./downloads"),
        report_configs=configs,
        headless=False,
    )
    for key, path in results.items():
        print(f"  {key}: {path}")
