"""Proveedor de email: Gmail.

Adaptador que implementa EmailProvider delegando al gmail_service existente.
"""
import logging
from app.providers.base import EmailProvider, EmailMessage, AuthCredentials
from app.providers.google.auth import GoogleAuthProvider
from app import gmail_service as gs

logger = logging.getLogger(__name__)


class GmailProvider(EmailProvider):
    """Implementación de EmailProvider para Gmail."""

    name = "gmail"

    def _native_creds(self, credentials: AuthCredentials):
        """Extrae credenciales nativas de Google."""
        return GoogleAuthProvider._to_native(credentials)

    def list_emails(self, credentials: AuthCredentials, query: str = "",
                    max_results: int = 20, page_token: str = "") -> dict:
        """Lista correos de Gmail."""
        return gs.list_emails(
            self._native_creds(credentials), query, max_results, page_token
        )

    def get_email(self, credentials: AuthCredentials, msg_id: str) -> EmailMessage:
        """Obtiene un correo completo de Gmail."""
        data = gs.get_email_content(self._native_creds(credentials), msg_id)
        return EmailMessage(
            id=data["id"],
            subject=data.get("subject", ""),
            sender=data.get("from", ""),
            to=[data.get("to", "")],
            date=data.get("date", ""),
            body=data.get("body", ""),
            labels=data.get("labels", []),
            raw=data,
        )

    def apply_label(self, credentials: AuthCredentials, msg_id: str, label: str) -> bool:
        """Aplica una etiqueta en Gmail."""
        label_id = self.get_or_create_label(credentials, label)
        gs.apply_label(self._native_creds(credentials), msg_id, label_id)
        return True

    def archive_email(self, credentials: AuthCredentials, msg_id: str) -> bool:
        """Archiva un correo en Gmail."""
        gs.archive_email(self._native_creds(credentials), msg_id)
        return True

    def delete_email(self, credentials: AuthCredentials, msg_id: str) -> bool:
        """Elimina un correo en Gmail (a papelera)."""
        gs.delete_email(self._native_creds(credentials), msg_id)
        return True

    def get_or_create_label(self, credentials: AuthCredentials, label_name: str) -> str:
        """Obtiene o crea una etiqueta en Gmail."""
        return gs.get_or_create_label(self._native_creds(credentials), label_name)

    def list_labels(self, credentials: AuthCredentials) -> list[dict]:
        """Lista todas las etiquetas de Gmail con contadores."""
        return gs.list_labels_with_counts(self._native_creds(credentials))
