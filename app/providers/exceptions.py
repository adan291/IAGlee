"""Excepciones personalizadas para el sistema multi-proveedor."""


class ProviderNotConnectedError(Exception):
    """El proveedor solicitado no está conectado."""

    def __init__(self, provider_id: str) -> None:
        self.provider_id = provider_id
        super().__init__(f"Provider '{provider_id}' is not connected")


class TokenRefreshError(Exception):
    """Error al refrescar el token de un proveedor."""

    def __init__(self, provider_id: str, reason: str) -> None:
        self.provider_id = provider_id
        self.reason = reason
        super().__init__(f"Token refresh failed for '{provider_id}': {reason}")


class ProviderRequiredError(Exception):
    """Se requiere un provider explícito para operaciones de escritura."""

    def __init__(self, operation: str) -> None:
        self.operation = operation
        super().__init__(f"Explicit provider required for '{operation}' operation")
