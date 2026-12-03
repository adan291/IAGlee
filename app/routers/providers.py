"""Router de proveedores y conexiones."""
from fastapi import APIRouter, HTTPException

from app.cache import load_token, list_connected_providers, delete_token
from app.providers import registry
from app.schemas import SwitchProviderRequest

router = APIRouter(tags=["providers"])


@router.get("/providers")
def list_providers():
    """Lista todos los proveedores registrados y cuáles están activos."""
    return {"status": "ok", "data": registry.list_providers()}


@router.post("/providers/switch")
def switch_provider(body: SwitchProviderRequest):
    """Cambia el proveedor activo."""
    switched = []
    try:
        if body.email:
            registry.set_active_email(body.email)
            switched.append(f"email → {body.email}")
        if body.storage:
            registry.set_active_storage(body.storage)
            switched.append(f"storage → {body.storage}")
        if body.auth:
            registry.set_active_auth(body.auth)
            switched.append(f"auth → {body.auth}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "ok", "data": registry.list_providers(),
            "message": f"Proveedores cambiados: {', '.join(switched)}" if switched else "Sin cambios"}


@router.get("/connections")
def get_connections():
    """Lista el estado de conexión de cada proveedor disponible."""
    connected_providers = list_connected_providers()
    connected_ids = {p["provider_id"] for p in connected_providers}
    all_providers = {
        "google": {"name": "Google", "icon": "🔵", "services": ["Gmail", "Google Drive"], "auth_key": "google"},
        "microsoft": {"name": "Microsoft", "icon": "🟦", "services": ["Outlook", "OneDrive"], "auth_key": "microsoft"},
    }
    connections = []
    for key, info in all_providers.items():
        is_connected = key in connected_ids or load_token(key) is not None
        connections.append({
            "id": key, "name": info["name"], "icon": info["icon"],
            "services": info["services"], "connected": is_connected,
            "login_url": f"/auth/{info['auth_key']}/login",
        })
    return {"status": "ok", "data": connections}


@router.delete("/connections/{provider_id}")
def disconnect_provider(provider_id: str):
    """Desconecta un proveedor eliminando su token."""
    deleted = delete_token(provider_id)
    if deleted:
        return {"status": "ok", "message": f"Proveedor {provider_id} desconectado"}
    return {"status": "ok", "message": f"Proveedor {provider_id} no estaba conectado"}
