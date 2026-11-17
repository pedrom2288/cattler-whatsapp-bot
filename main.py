"""
Orquestador principal multi-fuente. Flujo end-to-end:
1. Scrapea reportes activos de TODAS las fuentes (Cattler, FieldData, etc).
2. Convierte cada CSV a PDF estilizado.
3. Envia cada PDF por WhatsApp usando un template pre-aprobado.
4. Limpia los archivos temporales.
"""

import os
import sys
import shutil
import traceback
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

from scraper import run_active_reports, parse_active_reports_env
from converter import csv_to_pdf
from xlsx_converter import xlsx_to_pdf
from whatsapp import send_report_via_template
from sources import SOURCES
from briefing import weather as briefing_weather
from briefing import hacienda_prices as briefing_hacienda
from briefing import grains_prices as briefing_grains
from briefing import kpis as briefing_kpis
from briefing.pdf import generate_briefing_pdf


def get_report_name(report_key: str) -> str:
    """Busca el 'name' visible de un reporte en cualquiera de las fuentes."""
    for source in SOURCES.values():
        if report_key in source.REPORTS:
            return source.REPORTS[report_key]["name"]
    return report_key.replace("_", " ").title()


def se_manda_por_whatsapp(report_key: str) -> bool:
    """
    Reportes con "whatsapp": False se bajan y van a Drive, pero no se
    convierten a PDF ni se envian. Es el caso de Planilla de Recorrido,
    Inventario y el Excel de FieldData: los consumen las planillas, no la gente.
    """
    for source in SOURCES.values():
        if report_key in source.REPORTS:
            return source.REPORTS[report_key].get("whatsapp", True)
    return True


def convert_to_pdf(source_file: Path, report_name: str, establishment: str) -> Path:
    """
    Convierte el archivo descargado al PDF final, eligiendo el converter
    apropiado segun la extension.
    """
    ext = source_file.suffix.lower()
    if ext == ".csv":
        return csv_to_pdf(source_file, report_title=report_name, establishment=establishment)
    elif ext in (".xlsx", ".xls"):
        return xlsx_to_pdf(source_file, report_title=report_name, establishment=establishment)
    else:
        raise ValueError(f"Extension no soportada: {ext} ({source_file.name})")


def main():
    load_dotenv()

    # --- Config WhatsApp ---
    wa_phone_id = os.environ["WHATSAPP_PHONE_NUMBER_ID"]
    wa_token = os.environ["WHATSAPP_ACCESS_TOKEN"]
    wa_version = os.environ.get("WHATSAPP_API_VERSION", "v21.0")
    recipients = [
        r.strip() for r in os.environ["WHATSAPP_RECIPIENTS"].split(",") if r.strip()
    ]

    # --- Config Template ---
    template_name = os.environ["WHATSAPP_TEMPLATE_NAME"]
    template_lang = os.environ.get("WHATSAPP_TEMPLATE_LANG", "es")
    recipient_name = os.environ.get("RECIPIENT_NAME", "Equipo")

    # --- Branding ---
    establishment = os.environ.get("FEEDLOT_NAME", "")

    # --- Reportes activos ---
    active_str = os.environ.get("ACTIVE_REPORTS", "cattler:existencias")
    active_by_source = parse_active_reports_env(active_str)

    # Configs por reporte
    report_configs = {
        "entregas_alimentacion": {
            "timeframe": os.environ.get("ENTREGAS_TIMEFRAME", "Por dieta, Mensual"),
        },
    }

    # --- Otros ---
    download_dir = os.environ.get("DOWNLOAD_DIR", "./downloads")
    cleanup_after = os.environ.get("CLEANUP_AFTER_SEND", "true").lower() == "true"
    download_path = Path(download_dir)
    today = datetime.now().strftime("%d/%m/%Y")
    todo_ok = False

    try:
        # --- 1. Scrapear todos los reportes ---
        csv_paths = run_active_reports(
            active_reports_by_source=active_by_source,
            download_dir=download_dir,
            report_configs=report_configs,
            headless=True,
        )

        # --- 1b. Normalizar y dejar en Drive ---
        from exports.publicar import publicar
        publicar(csv_paths)

        if not csv_paths:
            raise RuntimeError("No se descargo ningun reporte")

        # --- 2. Convertir cada archivo descargado a PDF ---
        pdf_paths: dict[str, tuple[str, Path]] = {}
        for key, source_file in csv_paths.items():
            if not se_manda_por_whatsapp(key):
                print(f"{key}: solo para las planillas, no se envia")
                continue
            report_name = get_report_name(key)
            print(f"Convirtiendo a PDF: {source_file.name}")
            pdf_path = convert_to_pdf(source_file, report_name, establishment)
            pdf_paths[key] = (report_name, pdf_path)

        # --- 2.5. Generar Briefing Semanal (KPIs + Clima + Precios) ---
        briefing_enabled = os.environ.get("BRIEFING_ENABLED", "true").lower() == "true"
        if briefing_enabled:
            try:
                print("\nGenerando Briefing Semanal")
                kpis_data = briefing_kpis.calculate_kpis(download_path)
                weather_data = briefing_weather.get_weekly_forecast()
                hacienda_data = briefing_hacienda.get_hacienda_prices()
                grains_data = briefing_grains.get_grains_prices()

                briefing_path = download_path / f"{datetime.now().strftime('%Y%m%d')}_briefing.pdf"
                generate_briefing_pdf(
                    output_path=briefing_path,
                    kpis=kpis_data,
                    weather=weather_data,
                    hacienda=hacienda_data,
                    grains=grains_data,
                    establishment=establishment,
                )
                pdf_paths["briefing"] = ("Briefing Semanal", briefing_path)
                print(f"Briefing generado: {briefing_path}")
            except Exception as briefing_err:
                # Si falla la generacion del briefing, lo logueamos pero
                # NO rompemos el resto del flujo. Los demas reportes igual se envian.
                print(f"[WARN] Briefing no se pudo generar: {briefing_err}")
                traceback.print_exc()

        # --- 3. Enviar cada PDF por WhatsApp ---
        for key, (report_name, pdf_path) in pdf_paths.items():
            body_params = [
                recipient_name,   # {{1}}
                report_name,      # {{2}}
                today,            # {{3}}
            ]

            send_report_via_template(
                file_path=pdf_path,
                recipients=recipients,
                template_name=template_name,
                language_code=template_lang,
                body_params=body_params,
                phone_number_id=wa_phone_id,
                access_token=wa_token,
                api_version=wa_version,
            )

        print(
            f"\n[OK] {len(pdf_paths)} reporte(s) enviado(s) a {len(recipients)} destinatario(s)"
        )
        todo_ok = True

    except Exception as e:
        error_msg = (
            f"Error generando reportes ({today}):\n"
            f"{type(e).__name__}: {str(e)[:300]}"
        )
        print(f"[ERROR] {error_msg}", file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)

    finally:
        # Solo se limpia si el run salio bien. Si fallo, en downloads/ quedan las
        # capturas de error y los diag_*.json, que son lo unico que permite
        # arreglar un selector roto. Borrarlos antes del step de artifacts es la
        # razon por la que el run del 21/08 quedo con "Artifacts -".
        if cleanup_after and todo_ok and download_path.exists():
            print(f"Limpiando {download_path}")
            try:
                shutil.rmtree(download_path)
            except Exception as cleanup_err:
                print(f"[WARN] No se pudo limpiar {download_path}: {cleanup_err}")


if __name__ == "__main__":
    main()
