"""Servicio para interactuar con Gmail API."""
import base64
import logging
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.oauth2.credentials import Credentials

logger = logging.getLogger(__name__)


class GmailServiceError(Exception):
    """Error contextual de operaciones Gmail."""

    def __init__(self, operation: str, resource_id: str, original_error: Exception,
                 status_code: int = 0, hint: str = "") -> None:
        self.operation = operation
        self.resource_id = resource_id
        self.status_code = status_code
        self.hint = hint
        super().__init__(
            f"Error en {operation} para recurso {resource_id}: {hint}"
        )


def _handle_google_error(error: Exception, service_name: str, operation: str, resource_id: str) -> None:
    """Analiza el código HTTP del error y relanza con contexto apropiado.

    - 401 → mensaje de re-autenticación
    - 403 → mensaje de permisos/scope faltante
    - 429 → mensaje de cuota excedida
    - Otros → mensaje genérico con operación y recurso
    """
    status_code = 0
    hint = f"Error en {operation} para recurso {resource_id}: {error}"

    if isinstance(error, HttpError):
        status_code = error.resp.status
        if status_code == 401:
            hint = "Necesitas re-autenticarte en /auth/login"
        elif status_code == 403:
            hint = "Falta el permiso o scope necesario para esta operación"
        elif status_code == 429:
            hint = "Se ha excedido la cuota de la API de Google. Intenta más tarde."
        else:
            hint = f"Error en {operation} para recurso {resource_id}: {error}"

    logger.error("Gmail %s falló para recurso %s: %s", operation, resource_id, hint)
    raise GmailServiceError(
        operation=operation,
        resource_id=resource_id,
        original_error=error,
        status_code=status_code,
        hint=hint,
    ) from error


def get_gmail_service(credentials: Credentials):
    """Crea el cliente de Gmail API."""
    return build("gmail", "v1", credentials=credentials)


def list_emails(credentials: Credentials, query: str = "", max_results: int = 20,
                page_token: str = "") -> dict:
    """Lista correos con filtro opcional y paginación."""
    try:
        service = get_gmail_service(credentials)
        params = {"userId": "me", "q": query, "maxResults": max_results}
        if page_token:
            params["pageToken"] = page_token

        results = service.users().messages().list(**params).execute()

        messages = results.get("messages", [])
        next_page_token = results.get("nextPageToken", None)
        total_estimate = results.get("resultSizeEstimate", 0)

        emails = []
        for msg in messages:
            detail = service.users().messages().get(
                userId="me", id=msg["id"], format="metadata",
                metadataHeaders=["From", "Subject", "Date"],
            ).execute()
            headers = {h["name"]: h["value"] for h in detail["payload"]["headers"]}
            emails.append({
                "id": msg["id"],
                "from": headers.get("From", ""),
                "subject": headers.get("Subject", ""),
                "date": headers.get("Date", ""),
                "snippet": detail.get("snippet", ""),
                "labels": detail.get("labelIds", []),
            })
        return {
            "emails": emails,
            "nextPageToken": next_page_token,
            "totalEstimate": total_estimate,
        }
    except GmailServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Gmail", "list_emails", query or "inbox")


def get_email_content(credentials: Credentials, msg_id: str) -> dict:
    """Obtiene el contenido completo de un correo, incluyendo HTML."""
    try:
        service = get_gmail_service(credentials)
        msg = service.users().messages().get(userId="me", id=msg_id, format="full").execute()

        body = ""
        body_html = ""
        payload = msg.get("payload", {})
        if "parts" in payload:
            for part in payload["parts"]:
                mime = part["mimeType"]
                data = part.get("body", {}).get("data", "")
                if mime == "text/plain" and data and not body:
                    body = base64.urlsafe_b64decode(data).decode("utf-8")
                elif mime == "text/html" and data and not body_html:
                    body_html = base64.urlsafe_b64decode(data).decode("utf-8")
        elif "body" in payload and "data" in payload["body"]:
            body = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8")

        headers = {h["name"]: h["value"] for h in payload.get("headers", [])}
        return {
            "id": msg_id,
            "from": headers.get("From", ""),
            "to": headers.get("To", ""),
            "subject": headers.get("Subject", ""),
            "date": headers.get("Date", ""),
            "body": body,
            "body_html": body_html,
            "labels": msg.get("labelIds", []),
        }
    except GmailServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Gmail", "get_email_content", msg_id)


def apply_label(credentials: Credentials, msg_id: str, label_id: str) -> None:
    """Aplica una etiqueta a un correo."""
    try:
        service = get_gmail_service(credentials)
        service.users().messages().modify(
            userId="me", id=msg_id, body={"addLabelIds": [label_id]}
        ).execute()
    except GmailServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Gmail", "apply_label", msg_id)


def archive_email(credentials: Credentials, msg_id: str) -> None:
    """Archiva un correo (quita INBOX)."""
    try:
        service = get_gmail_service(credentials)
        service.users().messages().modify(
            userId="me", id=msg_id, body={"removeLabelIds": ["INBOX"]}
        ).execute()
    except GmailServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Gmail", "archive_email", msg_id)


def delete_email(credentials: Credentials, msg_id: str) -> None:
    """Mueve un correo a la papelera."""
    try:
        service = get_gmail_service(credentials)
        service.users().messages().trash(userId="me", id=msg_id).execute()
    except GmailServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Gmail", "delete_email", msg_id)


def get_or_create_label(credentials: Credentials, label_name: str) -> str:
    """Obtiene o crea una etiqueta en Gmail."""
    try:
        service = get_gmail_service(credentials)
        labels = service.users().labels().list(userId="me").execute().get("labels", [])

        for label in labels:
            if label["name"].lower() == label_name.lower():
                return label["id"]

        new_label = service.users().labels().create(
            userId="me", body={"name": label_name, "labelListVisibility": "labelShow"}
        ).execute()
        return new_label["id"]
    except GmailServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Gmail", "get_or_create_label", label_name)


def list_labels_with_counts(credentials: Credentials) -> list[dict]:
    """Obtiene todas las etiquetas de Gmail con sus contadores de mensajes."""
    try:
        service = get_gmail_service(credentials)
        labels_response = service.users().labels().list(userId="me").execute()
        labels = labels_response.get("labels", [])

        result = []
        for label in labels:
            # Obtener detalle con contadores
            detail = service.users().labels().get(
                userId="me", id=label["id"]
            ).execute()
            result.append({
                "id": detail["id"],
                "name": detail["name"],
                "type": detail.get("type", "user"),
                "total": detail.get("messagesTotal", 0),
                "unread": detail.get("messagesUnread", 0),
            })

        # Ordenar: sistema primero, luego usuario
        result.sort(key=lambda l: (0 if l["type"] == "system" else 1, l["name"]))
        return result
    except GmailServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Gmail", "list_labels", "all")
