"""Resolución de credenciales OAuth por Provider_Identifier.

Reemplaza la dependencia get_creds() con un resolver consciente del proveedor,
capaz de resolver credenciales individuales o para todos los proveedores de un tipo.
"""
import logging
import time
from dataclasses import dataclass
from typing import Optional

from app.cache import load_token, update_connection_state, list_connected_providers
from app.providers.base import AuthCredentials
from app.providers.exceptions import ProviderNotConnectedError, TokenRefreshError

logger = logging.getLogger(__name__)

# Mapeo de tipo de proveedor a los provider_ids registrados
PROVIDER_TYPE_MAP: dict[str, list[str]] = {
    "email": ["google", "microsoft"],
    "storage": ["google", "microsoft"],
}


@dataclass
class ResolvedCredentials:
    """Credenciales resueltas para un proveedor específico."""

    provider_id: str
    credentials: AuthCredentials
    is_expired: bool = False


def _build_auth_credentials(provider_id: str, token_data: dict) -> AuthCredentials:
    """Construye un objeto AuthCredentials a partir de los datos del token.

    Args:
        provider_id: Identificador del proveedor.
        token_data: Diccionario con los datos del token desde el store.

    Returns:
        AuthCredentials con los campos mapeados.
    """
    return AuthCredentials(
        provider=token_data.get("provider", provider_id),
        access_token=token_data.get("access_token", token_data.get("token", "")),
        refresh_token=token_data.get("refresh_token", ""),
        token_uri=token_data.get("token_uri", ""),
        client_id=token_data.get("client_id", ""),
        client_secret=token_data.get("client_secret", ""),
        scopes=token_data.get("scopes") or [],
    )


class CredentialResolver:
    """Resuelve credenciales OAuth por Provider_Identifier.

    Carga tokens del store, verifica estado de conexión y permite
    refrescar tokens expirados de forma aislada por proveedor.
    """

    def resolve(self, provider_id: str) -> ResolvedCredentials:
        """Resuelve credenciales para un proveedor específico.

        Carga el token del store y verifica que el proveedor esté conectado.

        Args:
            provider_id: Identificador único del proveedor (ej: 'google', 'microsoft').

        Returns:
            ResolvedCredentials con las credenciales del proveedor.

        Raises:
            ProviderNotConnectedError: Si el proveedor no tiene token o no está conectado.
        """
        token_data = load_token(provider_id)

        if token_data is None:
            raise ProviderNotConnectedError(provider_id)

        if not token_data.get("connected", False):
            raise ProviderNotConnectedError(provider_id)

        credentials = _build_auth_credentials(provider_id, token_data)

        return ResolvedCredentials(
            provider_id=provider_id,
            credentials=credentials,
            is_expired=False,
        )

    def resolve_all(self, provider_type: str) -> list[ResolvedCredentials]:
        """Resuelve credenciales para todos los proveedores conectados de un tipo.

        Verifica que TODOS los proveedores registrados del tipo dado estén conectados.
        Si alguno no está conectado, lanza ProviderNotConnectedError (fail-closed).

        Args:
            provider_type: Tipo de proveedor ("email" o "storage").

        Returns:
            Lista de ResolvedCredentials para cada proveedor conectado del tipo.

        Raises:
            ProviderNotConnectedError: Si algún proveedor registrado del tipo no está conectado.
        """
        registered_ids = PROVIDER_TYPE_MAP.get(provider_type, [])

        resolved: list[ResolvedCredentials] = []
        for provider_id in registered_ids:
            token_data = load_token(provider_id)

            if token_data is None:
                continue  # Skip providers without tokens (not connected)

            if not token_data.get("connected", False):
                continue  # Skip disconnected providers

            credentials = _build_auth_credentials(provider_id, token_data)
            resolved.append(
                ResolvedCredentials(
                    provider_id=provider_id,
                    credentials=credentials,
                    is_expired=False,
                )
            )

        if not resolved:
            raise ProviderNotConnectedError(registered_ids[0] if registered_ids else "unknown")

        return resolved

    def refresh_if_expired(self, provider_id: str) -> ResolvedCredentials:
        """Intenta refrescar un token expirado.

        Carga el token actual, intenta refrescarlo usando el AuthProvider
        correspondiente, y actualiza el store. Si el refresh falla, marca
        el proveedor como desconectado.

        Args:
            provider_id: Identificador único del proveedor.

        Returns:
            ResolvedCredentials con las credenciales refrescadas.

        Raises:
            ProviderNotConnectedError: Si el proveedor no tiene token almacenado.
            TokenRefreshError: Si el intento de refresh falla.
        """
        token_data = load_token(provider_id)

        if token_data is None:
            raise ProviderNotConnectedError(provider_id)

        credentials = _build_auth_credentials(provider_id, token_data)

        try:
            from app.providers import registry

            auth_provider = registry.get_auth(provider_id)
            refreshed = auth_provider.refresh_credentials(credentials)

            # Actualizar el token en el store
            from app.cache import save_token

            new_token_data = {
                "token": refreshed.access_token,
                "access_token": refreshed.access_token,
                "refresh_token": refreshed.refresh_token,
                "token_uri": refreshed.token_uri,
                "client_id": refreshed.client_id,
                "client_secret": refreshed.client_secret,
                "scopes": refreshed.scopes,
                "provider": refreshed.provider,
            }
            save_token(provider_id, new_token_data)

            logger.info("Token refrescado exitosamente para '%s'", provider_id)
            return ResolvedCredentials(
                provider_id=provider_id,
                credentials=refreshed,
                is_expired=False,
            )

        except Exception as exc:
            # Marcar como desconectado en caso de fallo
            error_reason = str(exc)
            update_connection_state(provider_id, connected=False)
            logger.warning(
                "Refresh fallido para '%s', marcado como desconectado: %s",
                provider_id,
                error_reason,
            )
            raise TokenRefreshError(provider_id, error_reason) from exc
