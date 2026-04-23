"""
Envio de archivos por WhatsApp Cloud API (Meta).

Flujo para envios autonomos (sin ventana de 24 hs abierta):
1. Subir el archivo al endpoint /media -> devuelve media_id
2. Enviar un mensaje de tipo 'template' con:
     - header.type = document, con el media_id
     - body con parametros de texto

Esto permite iniciar conversaciones sin que el usuario haya respondido
previamente, usando un template pre-aprobado por Meta.
"""

import os
import mimetypes
from pathlib import Path
import requests


# WhatsApp no acepta text/csv en su API, asi que mapeamos a text/plain.
# El contenido del archivo no cambia, solo el rotulo que le ponemos al subirlo.
MIME_TYPE_OVERRIDES = {
    "text/csv": "text/plain",
}

# Tipos soportados por WhatsApp Cloud API como documentos
SUPPORTED_DOCUMENT_TYPES = {
    "text/plain",
    "application/pdf",
    "application/vnd.ms-powerpoint",
    "application/msword",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def resolve_mime_type(file_path: Path) -> str:
    """Detecta el mime type del archivo y lo ajusta si WhatsApp no lo soporta."""
    mime_type, _ = mimetypes.guess_type(file_path)
    if mime_type is None:
        mime_type = "application/octet-stream"

    if mime_type in MIME_TYPE_OVERRIDES:
        return MIME_TYPE_OVERRIDES[mime_type]

    if mime_type not in SUPPORTED_DOCUMENT_TYPES:
        print(f"[WARN] MIME type {mime_type} no soportado, usando text/plain")
        return "text/plain"

    return mime_type


class WhatsAppClient:
    def __init__(
        self,
        phone_number_id: str,
        access_token: str,
        api_version: str = "v21.0",
    ):
        self.phone_number_id = phone_number_id
        self.access_token = access_token
        self.base_url = f"https://graph.facebook.com/{api_version}/{phone_number_id}"
        self.headers = {"Authorization": f"Bearer {access_token}"}

    def upload_media(self, file_path: Path) -> str:
        """Sube un archivo a WhatsApp y retorna el media_id."""
        mime_type = resolve_mime_type(file_path)

        url = f"{self.base_url}/media"
        with open(file_path, "rb") as f:
            files = {
                "file": (file_path.name, f, mime_type),
            }
            data = {
                "messaging_product": "whatsapp",
                "type": mime_type,
            }
            resp = requests.post(url, headers=self.headers, files=files, data=data, timeout=60)

        if not resp.ok:
            raise RuntimeError(
                f"Error subiendo media ({resp.status_code}): {resp.text}"
            )

        media_id = resp.json().get("id")
        if not media_id:
            raise RuntimeError(f"No se obtuvo media_id en upload: {resp.text}")
        return media_id

    def send_template_with_document(
        self,
        recipient: str,
        template_name: str,
        language_code: str,
        media_id: str,
        filename: str,
        body_params: list[str],
    ) -> dict:
        """
        Envia un template con documento en el header.

        body_params: lista de strings que reemplazan {{1}}, {{2}}, ... en el body.
        """
        url = f"{self.base_url}/messages"

        components = [
            {
                "type": "header",
                "parameters": [
                    {
                        "type": "document",
                        "document": {
                            "id": media_id,
                            "filename": filename,
                        },
                    }
                ],
            }
        ]

        if body_params:
            components.append(
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": str(p)} for p in body_params
                    ],
                }
            )

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
                "components": components,
            },
        }

        resp = requests.post(
            url,
            headers={**self.headers, "Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
        if not resp.ok:
            raise RuntimeError(
                f"Error enviando template a {recipient} ({resp.status_code}): {resp.text}"
            )
        return resp.json()

    def send_text(self, recipient: str, text: str) -> dict:
        """Mensaje de texto libre. Solo funciona con ventana de 24 hs abierta."""
        url = f"{self.base_url}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "text",
            "text": {"body": text},
        }
        resp = requests.post(
            url,
            headers={**self.headers, "Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
        if not resp.ok:
            raise RuntimeError(
                f"Error enviando texto a {recipient} ({resp.status_code}): {resp.text}"
            )
        return resp.json()


def send_report_via_template(
    file_path: Path,
    recipients: list[str],
    template_name: str,
    language_code: str,
    body_params: list[str],
    phone_number_id: str,
    access_token: str,
    api_version: str = "v21.0",
) -> None:
    """
    Sube el archivo una vez y lo envia via template a todos los destinatarios.
    Este metodo funciona sin necesidad de ventana de 24 hs abierta.
    """
    client = WhatsAppClient(phone_number_id, access_token, api_version)

    print(f"Subiendo {file_path.name} a WhatsApp...")
    media_id = client.upload_media(file_path)
    print(f"media_id: {media_id}")

    for recipient in recipients:
        recipient = recipient.strip()
        if not recipient:
            continue
        print(f"Enviando template '{template_name}' a {recipient}...")
        client.send_template_with_document(
            recipient=recipient,
            template_name=template_name,
            language_code=language_code,
            media_id=media_id,
            filename=file_path.name,
            body_params=body_params,
        )
        print(f"  OK")
