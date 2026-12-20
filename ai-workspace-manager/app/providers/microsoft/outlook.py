"""Proveedor de email: Outlook/Hotmail via Microsoft Graph API.

Requiere: pip install httpx
Usa Microsoft Graph API v1.0 para operaciones de correo.
"""
import logging
import httpx
from app.providers.base import EmailProvider, EmailMessage, AuthCredentials

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def _headers(credentials: AuthCredentials) -> dict:
    """Headers de autorización para Microsoft Graph."""
    return {"Authorization": f"Bearer {credentials.access_token}"}


class OutlookProvider(EmailProvider):
    """Implementación de EmailProvider para Outlook/Hotmail."""

    name = "outlook"

    def list_emails(self, credentials: AuthCredentials, query: str = "",
                    max_results: int = 20, page_token: str = "") -> dict:
        """Lista correos de Outlook via Graph API."""
        url = f"{GRAPH_BASE}/me/messages"
        params = {"$top": max_results, "$orderby": "receivedDateTime desc"}
        if query:
            params["$search"] = f'"{query}"'
        if page_token:
            url = page_token  # Graph usa URLs completas para paginación

        resp = httpx.get(url, headers=_headers(credentials), params=params, timeout=30.0)
        resp.raise_for_status()
        data = resp.json()

        emails = []
        for msg in data.get("value", []):
            emails.append({
                "id": msg["id"],
                "from": msg.get("from", {}).get("emailAddress", {}).get("address", ""),
                "subject": msg.get("subject", ""),
                "date": msg.get("receivedDateTime", ""),
                "snippet": msg.get("bodyPreview", ""),
                "labels": [c["displayName"] for c in msg.get("categories", [])],
            })

        return {
            "emails": emails,
            "nextPageToken": data.get("@odata.nextLink"),
            "totalEstimate": len(emails),
        }

    def get_email(self, credentials: AuthCredentials, msg_id: str) -> EmailMessage:
        """Obtiene un correo completo de Outlook."""
        url = f"{GRAPH_BASE}/me/messages/{msg_id}"
        resp = httpx.get(url, headers=_headers(credentials), timeout=30.0)
        resp.raise_for_status()
        msg = resp.json()

        return EmailMessage(
            id=msg["id"],
            subject=msg.get("subject", ""),
            sender=msg.get("from", {}).get("emailAddress", {}).get("address", ""),
            to=[r.get("emailAddress", {}).get("address", "")
                for r in msg.get("toRecipients", [])],
            date=msg.get("receivedDateTime", ""),
            body=msg.get("body", {}).get("content", ""),
            snippet=msg.get("bodyPreview", ""),
            labels=[c["displayName"] for c in msg.get("categories", [])],
            is_read=msg.get("isRead", True),
            raw=msg,
        )

    def apply_label(self, credentials: AuthCredentials, msg_id: str, label: str) -> bool:
        """Aplica una categoría a un correo en Outlook."""
        url = f"{GRAPH_BASE}/me/messages/{msg_id}"
        # Graph usa categories como equivalente a labels
        msg = httpx.get(url, headers=_headers(credentials), timeout=30.0).json()
        categories = msg.get("categories", [])
        if label not in categories:
            categories.append(label)
        resp = httpx.patch(
            url, headers=_headers(credentials),
            json={"categories": categories}, timeout=30.0,
        )
        resp.raise_for_status()
        return True

    def archive_email(self, credentials: AuthCredentials, msg_id: str) -> bool:
        """Mueve un correo a la carpeta Archive en Outlook."""
        url = f"{GRAPH_BASE}/me/messages/{msg_id}/move"
        # Obtener ID de la carpeta Archive
        folders_url = f"{GRAPH_BASE}/me/mailFolders"
        folders = httpx.get(folders_url, headers=_headers(credentials), timeout=30.0).json()
        archive_id = None
        for f in folders.get("value", []):
            if f["displayName"].lower() == "archive":
                archive_id = f["id"]
                break
        if not archive_id:
            return False
        resp = httpx.post(
            url, headers=_headers(credentials),
            json={"destinationId": archive_id}, timeout=30.0,
        )
        resp.raise_for_status()
        return True

    def delete_email(self, credentials: AuthCredentials, msg_id: str) -> bool:
        """Mueve un correo a la papelera en Outlook."""
        url = f"{GRAPH_BASE}/me/messages/{msg_id}/move"
        resp = httpx.post(
            url, headers=_headers(credentials),
            json={"destinationId": "deleteditems"}, timeout=30.0,
        )
        resp.raise_for_status()
        return True

    def get_or_create_label(self, credentials: AuthCredentials, label_name: str) -> str:
        """En Outlook las categorías no necesitan crearse previamente. Retorna el nombre."""
        # Microsoft Graph categories se crean implícitamente al asignarlas
        return label_name

    def list_labels(self, credentials: AuthCredentials) -> list[dict]:
        """Lista las categorías de Outlook."""
        url = f"{GRAPH_BASE}/me/outlook/masterCategories"
        resp = httpx.get(url, headers=_headers(credentials), timeout=30.0)
        resp.raise_for_status()
        return [
            {"id": c["displayName"], "name": c["displayName"], "type": "user", "total": 0, "unread": 0}
            for c in resp.json().get("value", [])
        ]
