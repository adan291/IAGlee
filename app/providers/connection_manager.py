"""Gestión del ciclo de vida de conexiones de proveedores."""
import logging
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from app.cache import (
    delete_token,
    load_token,
    list_connected_providers,
    save_token,
    update_connection_state,
)

logger = logging.getLogger(__name__)

# Proveedores registrados en el sistema
REGISTERED_PROVIDERS = ("google", "microsoft")


@dataclass
class ConnectionState:
    """Estado de conexión de un proveedor."""

    provider_id: str
    connected: bool
    last_verified: Optional[datetime] = None
    requires_reauth: bool = False
    error: Optional[str] = None


class ConnectionManager:
    """Gestiona el ciclo de vida de conexiones de proveedores.

    Permite conectar y desconectar proveedores de forma independiente,
    garantizando que las operaciones sobre un proveedor no afectan
    las conexiones de otros proveedores.
    """

    def connect(self, provider_id: str, token_data: dict) -> ConnectionState:
        """Conecta un proveedor almacenando sus credenciales.

        No afecta las conexiones de otros proveedores. Si la operación
        falla, los tokens existentes permanecen sin modificar.

        Args:
            provider_id: Identificador único del proveedor (ej: 'google', 'microsoft').
            token_data: Diccionario con las credenciales OAuth del proveedor.

        Returns:
            ConnectionState con el estado resultante de la conexión.
        """
        try:
            save_token(provider_id, token_data)
            logger.info("Proveedor '%s' conectado exitosamente", provider_id)
            return ConnectionState(
                provider_id=provider_id,
                connected=True,
                last_verified=datetime.now(),
                requires_reauth=False,
                error=None,
            )
        except Exception as exc:
            # En caso de fallo, los tokens existentes no se modifican
            error_msg = f"Error al conectar proveedor '{provider_id}': {exc}"
            logger.error(error_msg)
            return ConnectionState(
                provider_id=provider_id,
                connected=False,
                last_verified=None,
                requires_reauth=False,
                error=error_msg,
            )

    def disconnect(self, provider_id: str) -> bool:
        """Desconecta un proveedor eliminando sus credenciales.

        No afecta las conexiones de otros proveedores.

        Args:
            provider_id: Identificador único del proveedor a desconectar.

        Returns:
            True si se eliminó el token, False si no existía.
        """
        result = delete_token(provider_id)
        if result:
            logger.info("Proveedor '%s' desconectado", provider_id)
        else:
            logger.warning("Proveedor '%s' no tenía token almacenado", provider_id)
        return result

    def get_status(self, provider_id: str) -> ConnectionState:
        """Obtiene el estado de conexión de un proveedor.

        Carga el token del proveedor y determina su estado actual.
        Si el token existe pero connected=False, marca requires_reauth=True.

        Args:
            provider_id: Identificador único del proveedor.

        Returns:
            ConnectionState con el estado actual del proveedor.
        """
        token_data = load_token(provider_id)

        if token_data is None:
            return ConnectionState(
                provider_id=provider_id,
                connected=False,
                last_verified=None,
                requires_reauth=False,
                error=None,
            )

        connected = token_data.get("connected", False)
        last_verified_ts = token_data.get("last_verified")
        last_verified = (
            datetime.fromtimestamp(last_verified_ts)
            if last_verified_ts is not None
            else None
        )

        # Si el token existe pero no está conectado, requiere reautenticación
        requires_reauth = not connected

        return ConnectionState(
            provider_id=provider_id,
            connected=connected,
            last_verified=last_verified,
            requires_reauth=requires_reauth,
            error=None,
        )

    def get_all_statuses(self) -> dict[str, ConnectionState]:
        """Obtiene el estado de todos los proveedores registrados.

        Returns:
            Diccionario {provider_id: ConnectionState} para cada proveedor registrado.
        """
        statuses: dict[str, ConnectionState] = {}
        for provider_id in REGISTERED_PROVIDERS:
            statuses[provider_id] = self.get_status(provider_id)
        return statuses

    def mark_disconnected(self, provider_id: str, error: str) -> None:
        """Marca un proveedor como desconectado tras un fallo de refresh.

        Actualiza el estado de conexión a False sin eliminar las credenciales,
        permitiendo que el usuario pueda reautenticarse posteriormente.

        Args:
            provider_id: Identificador único del proveedor.
            error: Descripción del error que causó la desconexión.
        """
        update_connection_state(provider_id, connected=False)
        logger.warning(
            "Proveedor '%s' marcado como desconectado: %s", provider_id, error
        )
