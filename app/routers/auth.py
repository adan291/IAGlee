"""Router de autenticación OAuth multi-proveedor."""
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

from app.auth import MissingScopesError, get_auth_url, exchange_code, save_credentials
from app.config import FRONTEND_URL
from app.cache import load_token, save_token
from app.deps import DEFAULT_USER
from app.providers import registry
from app.providers.connection_manager import ConnectionManager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

# Instancia del ConnectionManager para gestionar conexiones
_connection_manager = ConnectionManager()


@router.get("/login")
def login():
    """Redirige al usuario a Google para autorizar."""
    return RedirectResponse(get_auth_url())


@router.get("/callback")
def auth_callback(code: str, state: str | None = None):
    """Callback de Google OAuth.

    Usa ConnectionManager.connect() para preservar conexiones existentes.
    """
    try:
        creds = exchange_code(code, state)
        token_data = {
            "token": creds.token,
            "refresh_token": creds.refresh_token,
            "token_uri": creds.token_uri,
            "client_id": creds.client_id,
            "client_secret": creds.client_secret,
            "scopes": list(creds.scopes) if creds.scopes else [],
            "provider": "google",
        }
        state = _connection_manager.connect("google", token_data)
        if not state.connected:
            raise Exception(state.error or "Error desconocido al conectar Google")
        # Mantener compatibilidad con caché en memoria de app/auth.py
        save_credentials(DEFAULT_USER, creds)
        logger.info("Usuario autenticado correctamente con Google")
        return RedirectResponse(url=f"{FRONTEND_URL}?auth=success&provider=google")
    except MissingScopesError as e:
        logger.warning("Login Google sin todos los permisos: %s", e.missing)
        raise HTTPException(
            status_code=400,
            detail="Faltan permisos. Vuelve a conectar y en la pantalla de Google marca todas las casillas (Gmail y Drive).",
        )
    except Exception as e:
        logger.error(f"Error en autenticación Google: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/microsoft/callback")
def microsoft_auth_callback(code: str, state: str | None = None):
    """Callback de Microsoft OAuth.

    Usa ConnectionManager.connect() para preservar conexiones existentes.
    """
    try:
        auth_provider = registry.get_auth("microsoft")
        creds = auth_provider.exchange_code(code, state)
        token_data = {
            "token": creds.access_token,
            "refresh_token": creds.refresh_token,
            "token_uri": creds.token_uri,
            "client_id": creds.client_id,
            "client_secret": creds.client_secret,
            "scopes": creds.scopes,
            "provider": "microsoft",
        }
        state = _connection_manager.connect("microsoft", token_data)
        if not state.connected:
            raise Exception(state.error or "Error desconocido al conectar Microsoft")
        logger.info("Usuario autenticado correctamente con Microsoft")
        return RedirectResponse(url=f"{FRONTEND_URL}?auth=success&provider=microsoft")
    except Exception as e:
        logger.error(f"Error en autenticación Microsoft: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/status")
def auth_status():
    """Retorna el estado de conexión de cada proveedor usando ConnectionManager.

    Devuelve por cada proveedor: connected, provider_name, last_verified, requires_reauth.
    """
    statuses = _connection_manager.get_all_statuses()
    data: dict[str, dict] = {}
    for provider_id, state in statuses.items():
        data[provider_id] = {
            "connected": state.connected,
            "provider_name": provider_id,
            "last_verified": state.last_verified.isoformat() if state.last_verified else None,
            "requires_reauth": state.requires_reauth,
        }
    return {"status": "ok", "data": data}


@router.get("/connections")
def auth_connections():
    """Lista el estado de conexión de cada proveedor usando ConnectionManager.

    Soporta múltiples proveedores conectados simultáneamente.
    """
    statuses = _connection_manager.get_all_statuses()
    connections: list[dict] = []
    provider_meta = {
        "google": {"name": "Google", "icon": "🔵", "services": ["Gmail", "Google Drive"]},
        "microsoft": {"name": "Microsoft", "icon": "🟦", "services": ["Outlook", "OneDrive"]},
    }
    for provider_id, state in statuses.items():
        meta = provider_meta.get(provider_id, {"name": provider_id, "icon": "⚪", "services": []})
        connections.append({
            "id": provider_id,
            "name": meta["name"],
            "icon": meta["icon"],
            "services": meta["services"],
            "connected": state.connected,
            "provider_name": provider_id,
            "last_verified": state.last_verified.isoformat() if state.last_verified else None,
            "requires_reauth": state.requires_reauth,
            "login_url": f"/auth/{provider_id}/login",
        })
    return {"status": "ok", "data": connections}


@router.get("/{provider_name}/login")
def provider_login(provider_name: str):
    """Redirige al usuario al proveedor especificado para autorizar."""
    try:
        auth = registry.get_auth(provider_name)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Proveedor de auth '{provider_name}' no disponible")
    return RedirectResponse(auth.get_auth_url())
