"""Dependencias compartidas entre routers."""
from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import HTTPException
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.auth import get_credentials
from app.providers.credential_resolver import CredentialResolver
from app.providers.connection_manager import ConnectionManager

if TYPE_CHECKING:
    from app.providers import AccountRegistry

DEFAULT_USER = "google"

limiter = Limiter(key_func=get_remote_address)

# ─── Singletons para inyección de dependencias ──────────

_credential_resolver: CredentialResolver | None = None
_connection_manager: ConnectionManager | None = None


def get_creds():
    """Obtiene las credenciales del usuario actual o lanza 401."""
    creds = get_credentials(DEFAULT_USER)
    if not creds:
        raise HTTPException(status_code=401, detail="No autenticado. Ve a /auth/login primero.")
    return creds


def get_credential_resolver() -> CredentialResolver:
    """Retorna la instancia singleton de CredentialResolver para inyección de dependencias."""
    global _credential_resolver
    if _credential_resolver is None:
        _credential_resolver = CredentialResolver()
    return _credential_resolver


def get_connection_manager() -> ConnectionManager:
    """Retorna la instancia singleton de ConnectionManager para inyección de dependencias."""
    global _connection_manager
    if _connection_manager is None:
        _connection_manager = ConnectionManager()
    return _connection_manager


def get_account_registry() -> "AccountRegistry":
    """Retorna la instancia global de AccountRegistry para inyección de dependencias."""
    from app.providers import registry
    return registry


# Tareas destructivas que requieren flujo de confirmación
DESTRUCTIVE_TASKS = {"clean_spam", "remove_duplicates"}


def needs_confirmation(task: str, confirmed: bool) -> bool:
    """Determina si una tarea destructiva necesita confirmación del usuario."""
    from app.steering.loader import get_confirm_deletes
    if task not in DESTRUCTIVE_TASKS:
        return False
    if confirmed:
        return False
    return get_confirm_deletes()
