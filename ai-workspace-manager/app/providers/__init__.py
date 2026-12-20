"""Registry de proveedores — punto central para registrar y obtener proveedores."""
import logging
from typing import Optional

from app.providers.base import EmailProvider, StorageProvider, AuthProvider

logger = logging.getLogger(__name__)


class ProviderRegistry:
    """Registro central de proveedores de email, storage y auth.

    Permite registrar múltiples proveedores y seleccionar el activo
    dinámicamente (por config, por usuario, etc.).
    """

    def __init__(self):
        self._email_providers: dict[str, EmailProvider] = {}
        self._storage_providers: dict[str, StorageProvider] = {}
        self._auth_providers: dict[str, AuthProvider] = {}
        self._active_email: str = ""
        self._active_storage: str = ""
        self._active_auth: str = ""

    # ── Registro ──

    def register_email(self, name: str, provider: EmailProvider):
        """Registra un proveedor de email."""
        self._email_providers[name] = provider
        if not self._active_email:
            self._active_email = name
        logger.info(f"Proveedor de email registrado: {name}")

    def register_storage(self, name: str, provider: StorageProvider):
        """Registra un proveedor de storage."""
        self._storage_providers[name] = provider
        if not self._active_storage:
            self._active_storage = name
        logger.info(f"Proveedor de storage registrado: {name}")

    def register_auth(self, name: str, provider: AuthProvider):
        """Registra un proveedor de auth."""
        self._auth_providers[name] = provider
        if not self._active_auth:
            self._active_auth = name
        logger.info(f"Proveedor de auth registrado: {name}")

    # ── Selección del proveedor activo ──

    def set_active_email(self, name: str):
        if name not in self._email_providers:
            raise ValueError(f"Proveedor de email '{name}' no registrado. Disponibles: {list(self._email_providers.keys())}")
        self._active_email = name

    def set_active_storage(self, name: str):
        if name not in self._storage_providers:
            raise ValueError(f"Proveedor de storage '{name}' no registrado. Disponibles: {list(self._storage_providers.keys())}")
        self._active_storage = name

    def set_active_auth(self, name: str):
        if name not in self._auth_providers:
            raise ValueError(f"Proveedor de auth '{name}' no registrado. Disponibles: {list(self._auth_providers.keys())}")
        self._active_auth = name

    # ── Obtener proveedor activo ──

    def get_email(self, name: str = "") -> EmailProvider:
        """Retorna el proveedor de email activo o el especificado."""
        key = name or self._active_email
        if key not in self._email_providers:
            raise ValueError(f"Proveedor de email '{key}' no disponible")
        return self._email_providers[key]

    def get_storage(self, name: str = "") -> StorageProvider:
        """Retorna el proveedor de storage activo o el especificado."""
        key = name or self._active_storage
        if key not in self._storage_providers:
            raise ValueError(f"Proveedor de storage '{key}' no disponible")
        return self._storage_providers[key]

    def get_auth(self, name: str = "") -> AuthProvider:
        """Retorna el proveedor de auth activo o el especificado."""
        key = name or self._active_auth
        if key not in self._auth_providers:
            raise ValueError(f"Proveedor de auth '{key}' no disponible")
        return self._auth_providers[key]

    # ── Info ──

    def list_providers(self) -> dict:
        """Lista todos los proveedores registrados y cuáles están activos."""
        return {
            "email": {
                "active": self._active_email,
                "available": list(self._email_providers.keys()),
            },
            "storage": {
                "active": self._active_storage,
                "available": list(self._storage_providers.keys()),
            },
            "auth": {
                "active": self._active_auth,
                "available": list(self._auth_providers.keys()),
            },
        }


class AccountRegistry(ProviderRegistry):
    """Registry mejorado que soporta múltiples proveedores conectados simultáneamente.

    Extiende ProviderRegistry para integrar con ConnectionManager y permitir
    consultar qué proveedores están activamente conectados (con tokens válidos),
    no solo cuáles están registrados.

    Mantiene compatibilidad total con la API existente de ProviderRegistry.
    """

    def __init__(self, connection_manager: Optional["ConnectionManager"] = None):
        super().__init__()
        self._connection_manager: Optional["ConnectionManager"] = connection_manager

    @property
    def connection_manager(self) -> "ConnectionManager":
        """Retorna el ConnectionManager, creando uno por defecto si no fue inyectado."""
        if self._connection_manager is None:
            from app.providers.connection_manager import ConnectionManager
            self._connection_manager = ConnectionManager()
        return self._connection_manager

    @connection_manager.setter
    def connection_manager(self, manager: "ConnectionManager") -> None:
        """Permite inyectar un ConnectionManager después de la construcción."""
        self._connection_manager = manager

    def get_connected_email_providers(self) -> list[tuple[str, EmailProvider]]:
        """Retorna todos los proveedores de email conectados.

        Consulta el ConnectionManager para determinar cuáles de los proveedores
        de email registrados tienen una conexión activa (token válido).

        Returns:
            Lista de tuplas (provider_id, EmailProvider) para cada proveedor
            de email que está actualmente conectado.
        """
        connected: list[tuple[str, EmailProvider]] = []
        for provider_id, provider in self._email_providers.items():
            if self.is_connected(provider_id):
                connected.append((provider_id, provider))
        return connected

    def get_connected_storage_providers(self) -> list[tuple[str, StorageProvider]]:
        """Retorna todos los proveedores de storage conectados.

        Consulta el ConnectionManager para determinar cuáles de los proveedores
        de storage registrados tienen una conexión activa (token válido).

        Returns:
            Lista de tuplas (provider_id, StorageProvider) para cada proveedor
            de storage que está actualmente conectado.
        """
        connected: list[tuple[str, StorageProvider]] = []
        for provider_id, provider in self._storage_providers.items():
            if self.is_connected(provider_id):
                connected.append((provider_id, provider))
        return connected

    def is_connected(self, provider_id: str) -> bool:
        """Verifica si un proveedor está conectado.

        Usa ConnectionManager.get_status() para determinar si el proveedor
        tiene un token válido y activo.

        Args:
            provider_id: Identificador único del proveedor (ej: 'google', 'microsoft').

        Returns:
            True si el proveedor está conectado, False en caso contrario.
        """
        status = self.connection_manager.get_status(provider_id)
        return status.connected


# Instancia global — usa AccountRegistry para compatibilidad hacia adelante
# mientras mantiene toda la API de ProviderRegistry intacta.
registry = AccountRegistry()
