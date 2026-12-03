"""Almacén en memoria de peticiones OAuth pendientes (state + PKCE).

Cada login genera un `state` aleatorio que el callback debe devolver.
Así se evita el CSRF de login y se conserva el `code_verifier` de PKCE
entre la redirección y el callback.
"""
import secrets
import threading
import time

STATE_TTL_SECONDS = 600

_pending: dict[str, tuple[float, str, str | None]] = {}
_lock = threading.Lock()


class InvalidOAuthState(Exception):
    """El parámetro state falta, es desconocido, ha caducado o no corresponde al proveedor."""


def _purge_expired(now: float) -> None:
    for key in [k for k, (ts, _, _) in _pending.items() if now - ts > STATE_TTL_SECONDS]:
        del _pending[key]


def new_state() -> str:
    """Genera un state aleatorio no predecible."""
    return secrets.token_urlsafe(32)


def remember(state: str, provider: str, code_verifier: str | None = None) -> None:
    """Registra un state emitido para el proveedor indicado."""
    now = time.time()
    with _lock:
        _purge_expired(now)
        _pending[state] = (now, provider, code_verifier)


def consume(state: str | None, provider: str) -> str | None:
    """Valida y elimina un state (uso único). Devuelve el code_verifier asociado."""
    if not state:
        raise InvalidOAuthState("Falta el parámetro state")
    now = time.time()
    with _lock:
        _purge_expired(now)
        entry = _pending.pop(state, None)
    if entry is None:
        raise InvalidOAuthState("State desconocido o caducado")
    _, stored_provider, code_verifier = entry
    if stored_provider != provider:
        raise InvalidOAuthState("State emitido para otro proveedor")
    return code_verifier
