"""
Orquestador del scraping.
Abre una sola sesion de navegador, loguea, y corre todos los reportes
activos reutilizando la sesion.
"""

import os
from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from reports import REPORTS
from reports.base import login, open_reports_menu, go_back, now


def run_active_reports(
    url: str,
    user: str,
    password: str,
    active_reports: list[str],
    download_dir: str,
    report_configs: dict[str, dict] | None = None,
    headless: bool = True,
) -> dict[str, Path]:
    """
    Ejecuta todos los reportes activos en una sola sesion.
    Retorna un dict: { clave_reporte: Path_al_csv }
    """
    download_path = Path(download_dir)
    download_path.mkdir(parents=True, exist_ok=True)
    report_configs = report_configs or {}
    results: dict[str, Path] = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        page.set_default_timeout(30_000)

        try:
            print(f"[{now()}] Abriendo {url}")
            page.goto(url)
            login(page, user, password)

            for i, key in enumerate(active_reports):
                if key not in REPORTS:
                    print(f"[WARN] Reporte desconocido: '{key}'. Ignorando.")
                    continue

                report = REPORTS[key]
                print(f"\n[{now()}] === Reporte {i+1}/{len(active_reports)}: {report['name']} ===")

                # Abrir el menu Reports antes de cada reporte (primer reporte lo abre;
                # los siguientes lo re-abren despues del go_back)
                open_reports_menu(page)

                config = report_configs.get(key, {})
                csv_path = report["download_fn"](page, download_path, **config)
                results[key] = csv_path

                # Si hay mas reportes despues, volver al menu
                if i < len(active_reports) - 1:
                    print(f"[{now()}] Volviendo atras")
                    go_back(page)

            print(f"\n[{now()}] Scraping completado. {len(results)} reporte(s) descargado(s).")
            return results

        except PlaywrightTimeoutError as e:
            screenshot_path = (
                download_path / f"error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            )
            try:
                page.screenshot(path=str(screenshot_path), full_page=True)
            except Exception:
                pass
            raise RuntimeError(
                f"Timeout en scraper. Screenshot: {screenshot_path}. Error: {e}"
            ) from e
        finally:
            context.close()
            browser.close()


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()

    active = [r.strip() for r in os.environ.get("ACTIVE_REPORTS", "existencias").split(",") if r.strip()]

    # Configs especificas por reporte
    configs = {
        "entregas_alimentacion": {
            "timeframe": os.environ.get("ENTREGAS_TIMEFRAME", "Por dieta, Mensual"),
        },
    }

    results = run_active_reports(
        url=os.environ["CATTLER_URL"],
        user=os.environ["CATTLER_USER"],
        password=os.environ["CATTLER_PASSWORD"],
        active_reports=active,
        download_dir=os.environ.get("DOWNLOAD_DIR", "./downloads"),
        report_configs=configs,
        headless=False,
    )
    for key, path in results.items():
        print(f"  {key}: {path}")
