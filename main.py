"""
Orquestador principal. Flujo end-to-end:
1. Scrapea los reportes activos de Cattler (CSV).
2. Convierte cada CSV a XLSX.
3. Envia cada XLSX por WhatsApp usando un template pre-aprobado
   (flujo autonomo, no requiere ventana de 24 hs abierta).
4. Limpia los archivos temporales.

Diseniado para correr en GitHub Actions sin intervencion manual.
"""

import os
import sys
import shutil
import traceback
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

from scraper import run_active_reports
from converter import csv_to_xlsx
from whatsapp import send_report_via_template, WhatsAppClient
from reports import REPORTS


def main():
    load_dotenv()

    # --- Config Cattler ---
    cattler_url = os.environ["CATTLER_URL"]
    cattler_user = os.environ["CATTLER_USER"]
    cattler_password = os.environ["CATTLER_PASSWORD"]
    download_dir = os.environ.get("DOWNLOAD_DIR", "./downloads")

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
    # Nombre del destinatario para usar en la variable {{1}} del body.
    # Si hay multiples destinatarios, se usa el mismo nombre generico.
    recipient_name = os.environ.get("RECIPIENT_NAME", "Pedro")

    # --- Reportes ---
    active = [
        r.strip()
        for r in os.environ.get("ACTIVE_REPORTS", "existencias").split(",")
        if r.strip()
    ]

    report_configs = {
        "entregas_alimentacion": {
            "timeframe": os.environ.get("ENTREGAS_TIMEFRAME", "Por dieta, Mensual"),
        },
    }

    today = datetime.now().strftime("%d/%m/%Y")
    cleanup_after = os.environ.get("CLEANUP_AFTER_SEND", "true").lower() == "true"
    download_path = Path(download_dir)

    try:
        # --- 1. Scrapear todos los reportes ---
        csv_paths = run_active_reports(
            url=cattler_url,
            user=cattler_user,
            password=cattler_password,
            active_reports=active,
            download_dir=download_dir,
            report_configs=report_configs,
            headless=True,
        )

        if not csv_paths:
            raise RuntimeError("No se descargo ningun reporte")

        # --- 2. Convertir cada CSV a XLSX ---
        xlsx_paths: dict[str, tuple[str, Path]] = {}
        for key, csv_path in csv_paths.items():
            report_name = REPORTS[key]["name"]
            print(f"Convirtiendo a XLSX: {csv_path.name}")
            xlsx_path = csv_to_xlsx(csv_path, sheet_name=report_name)
            xlsx_paths[key] = (report_name, xlsx_path)

        # --- 3. Enviar cada XLSX por WhatsApp usando el template ---
        for key, (report_name, xlsx_path) in xlsx_paths.items():
            # Variables del template (en orden {{1}}, {{2}}, {{3}})
            body_params = [
                recipient_name,   # {{1}}
                report_name,      # {{2}}
                today,            # {{3}}
            ]

            send_report_via_template(
                file_path=xlsx_path,
                recipients=recipients,
                template_name=template_name,
                language_code=template_lang,
                body_params=body_params,
                phone_number_id=wa_phone_id,
                access_token=wa_token,
                api_version=wa_version,
            )

        print(
            f"\n[OK] {len(xlsx_paths)} reporte(s) enviado(s) a {len(recipients)} destinatario(s)"
        )

    except Exception as e:
        error_msg = (
            f"Error generando reportes Cattler ({today}):\n"
            f"{type(e).__name__}: {str(e)[:300]}"
        )
        print(f"[ERROR] {error_msg}", file=sys.stderr)
        traceback.print_exc()
        # No mandamos notificacion de error por WhatsApp porque requiere ventana abierta
        # o otro template. Los errores se ven en los logs de GitHub Actions.
        sys.exit(1)

    finally:
        # --- 4. Limpieza ---
        if cleanup_after and download_path.exists():
            print(f"Limpiando {download_path}")
            try:
                shutil.rmtree(download_path)
            except Exception as cleanup_err:
                print(f"[WARN] No se pudo limpiar {download_path}: {cleanup_err}")


if __name__ == "__main__":
    main()
