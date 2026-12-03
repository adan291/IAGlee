"""Servicio de email multi-proveedor.

Orquesta operaciones de email a través de múltiples proveedores,
soportando consultas por proveedor específico o agregación de todos.
"""
import logging
from typing import Optional

from app.providers import registry
from app.providers.base import EmailMessage
from app.providers.credential_resolver import CredentialResolver, ResolvedCredentials
from app.providers.exceptions import ProviderNotConnectedError, TokenRefreshError

logger = logging.getLogger(__name__)


def _is_auth_error(exc: Exception) -> bool:
    """Detecta si una excepción es un error de autenticación/token expirado.

    Cubre errores de Google (invalid_grant, 401) y Microsoft Graph (401 Unauthorized).
    """
    text = str(exc).lower()
    return (
        "invalid_grant" in text
        or "401" in text
        or "unauthorized" in text
        or "invalid credentials" in text
        or "token" in text and "expired" in text
    )


class MultiProviderEmailService:
    """Servicio de email multi-proveedor.

    Permite listar y obtener emails de un proveedor específico o agregar
    resultados de todos los proveedores de email conectados.
    """

    def __init__(self, credential_resolver: Optional[CredentialResolver] = None) -> None:
        """Inicializa el servicio con un CredentialResolver.

        Args:
            credential_resolver: Resolver de credenciales. Si es None, crea uno nuevo.
        """
        self._resolver = credential_resolver or CredentialResolver()

    def list_emails(
        self,
        provider: Optional[str] = None,
        query: str = "",
        max_results: int = 20,
        page_token: str = "",
    ) -> dict:
        """Lista emails de un proveedor específico o de todos los conectados.

        Si provider es especificado, obtiene emails solo de ese proveedor.
        Si provider es None, agrega emails de todos los proveedores de email
        conectados, ordenados por fecha descendente.

        Args:
            provider: Identificador del proveedor (ej: 'google', 'microsoft').
                     Si es None, agrega de todos los conectados.
            query: Filtro de búsqueda para emails.
            max_results: Número máximo de resultados por proveedor.
            page_token: Token de paginación.

        Returns:
            Dict con 'emails', 'nextPageToken', 'totalEstimate'.

        Raises:
            ProviderNotConnectedError: Si el proveedor especificado no está conectado,
                o si algún proveedor no está conectado durante la agregación.
        """
        if provider is not None:
            return self._list_from_single_provider(provider, query, max_results, page_token)
        return self._list_from_all_providers(query, max_results, page_token)

    def get_email(self, provider: str, msg_id: str) -> dict:
        """Obtiene un email específico de un proveedor (requiere provider explícito).

        Args:
            provider: Identificador del proveedor (obligatorio).
            msg_id: ID del mensaje a obtener.

        Returns:
            Dict con los datos del email incluyendo campo 'provider'.

        Raises:
            ProviderNotConnectedError: Si el proveedor no está conectado.
        """
        resolved = self._resolver.resolve(provider)
        email_provider = registry.get_email(provider)

        email: EmailMessage = email_provider.get_email(resolved.credentials, msg_id)

        return {
            "id": email.id,
            "subject": email.subject,
            "sender": email.sender,
            "to": email.to,
            "date": email.date,
            "body": email.body,
            "snippet": email.snippet,
            "labels": email.labels,
            "is_read": email.is_read,
            "provider": provider,
        }

    def _list_from_single_provider(
        self, provider: str, query: str, max_results: int, page_token: str
    ) -> dict:
        """Lista emails de un solo proveedor.

        Args:
            provider: Identificador del proveedor.
            query: Filtro de búsqueda.
            max_results: Número máximo de resultados.
            page_token: Token de paginación.

        Returns:
            Dict con 'emails' (cada uno con campo 'provider'), 'nextPageToken', 'totalEstimate'.

        Raises:
            ProviderNotConnectedError: Si el proveedor no está conectado.
        """
        resolved = self._resolver.resolve(provider)
        email_provider = registry.get_email(provider)

        try:
            result = email_provider.list_emails(
                resolved.credentials, query, max_results, page_token
            )
        except Exception as exc:
            if _is_auth_error(exc):
                # Token expirado: intentar refrescar y reintentar una vez
                logger.info("Token expirado para '%s', intentando refrescar...", provider)
                refreshed = self._resolver.refresh_if_expired(provider)
                result = email_provider.list_emails(
                    refreshed.credentials, query, max_results, page_token
                )
            else:
                raise

        # Agregar campo 'provider' a cada email
        for email in result.get("emails", []):
            email["provider"] = provider

        return result

    def _list_from_all_providers(
        self, query: str, max_results: int, page_token: str
    ) -> dict:
        """Agrega emails de todos los proveedores de email conectados.

        Usa resolve_all para verificar que TODOS los proveedores estén conectados
        (fail-closed). Si alguno no está conectado, lanza ProviderNotConnectedError.

        Los resultados se ordenan por fecha descendente.

        Args:
            query: Filtro de búsqueda.
            max_results: Número máximo de resultados por proveedor.
            page_token: Token de paginación.

        Returns:
            Dict con 'emails' agregados y ordenados por fecha desc.

        Raises:
            ProviderNotConnectedError: Si algún proveedor no está conectado.
        """
        # Fail-closed: verifica que todos los proveedores de email estén conectados
        all_resolved = self._resolver.resolve_all("email")

        all_emails: list[dict] = []

        for resolved in all_resolved:
            email_provider = registry.get_email(resolved.provider_id)
            try:
                result = email_provider.list_emails(
                    resolved.credentials, query, max_results, page_token
                )
                for email in result.get("emails", []):
                    email["provider"] = resolved.provider_id
                all_emails.extend(result.get("emails", []))
            except Exception as exc:
                logger.error(
                    "Error obteniendo emails de '%s': %s",
                    resolved.provider_id,
                    exc,
                )
                raise

        # Ordenar por fecha descendente
        all_emails.sort(key=self._email_date_sort_key, reverse=True)

        return {
            "emails": all_emails,
            "nextPageToken": None,
            "totalEstimate": len(all_emails),
        }

    @staticmethod
    def _email_date_sort_key(email: dict) -> str:
        """Clave de ordenamiento por fecha para emails.

        Usa el campo 'date' como string para ordenamiento lexicográfico.
        Los formatos ISO 8601 se ordenan correctamente de forma lexicográfica.
        Para formatos RFC 2822, se intenta parsear; si falla, se usa string vacío.

        Args:
            email: Dict con datos del email.

        Returns:
            String para ordenamiento.
        """
        date_str = email.get("date", "")
        if not date_str:
            return ""

        # Intentar parsear como fecha para ordenamiento consistente
        try:
            from email.utils import parsedate_to_datetime
            dt = parsedate_to_datetime(date_str)
            return dt.isoformat()
        except (ValueError, TypeError):
            pass

        # Si ya es ISO 8601, funciona directamente
        return date_str
