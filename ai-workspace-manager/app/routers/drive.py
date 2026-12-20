"""Router de Drive: gestión de archivos y organización automática."""
import logging
from typing import Optional

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse

from app.drive_service import (
    list_files, move_file, find_duplicates, get_or_create_folder,
    rename_file, copy_file, list_folder, list_all_in_folder,
    create_folder, get_file_metadata,
)
from app.deps import get_creds, limiter
from app.providers import registry
from app.providers.credential_resolver import CredentialResolver
from app.providers.exceptions import ProviderNotConnectedError, ProviderRequiredError
from app.schemas import (
    DriveRenameRequest, DriveCopyRequest, DriveMoveRequest, DriveCreateFolderRequest, DriveOrganizeRequest,
)
from app.services import drive_inbox
from app.services.drive_organizer import build_organize_plan, execute_organize_plan, fast_classify
from app.services.multi_storage import MultiProviderStorageService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/drive", tags=["drive"])

# ─── Instancias de servicios multi-proveedor ────────────

_storage_service = MultiProviderStorageService()
_credential_resolver = CredentialResolver()

# ─── Clasificación (compartida con la bandeja AIGlee/Entrada) ───

# Alias con guion bajo: nombres históricos que usan los tests
_fast_classify = fast_classify
_build_organize_plan = build_organize_plan


# ─── Endpoints ──────────────────────────────────────────

@router.get("/files")
def get_files(
    provider: Optional[str] = Query(None, description="Provider filter: google, microsoft, or omit for all"),
    query: str = "",
    max_results: int = Query(default=50, le=200),
):
    """Lista archivos de un proveedor específico o de todos los conectados.

    Si se especifica provider, retorna archivos solo de ese proveedor.
    Si se omite, agrega archivos de todos los proveedores de storage conectados.
    """
    try:
        files = _storage_service.list_files(
            provider=provider, query=query, max_results=max_results
        )
        return {"status": "ok", "data": files}
    except ProviderNotConnectedError as exc:
        return JSONResponse(
            status_code=401,
            content={
                "status": "error",
                "detail": str(exc),
                "code": "PROVIDER_NOT_CONNECTED",
            },
        )


@router.get("/duplicates")
def get_duplicates():
    """Encuentra archivos duplicados en Drive."""
    return {"status": "ok", "data": find_duplicates(get_creds())}


@router.post("/auto-organize")
@limiter.limit("15/minute")
def auto_organize_drive(request: Request, body: Optional[DriveOrganizeRequest] = None):
    """Organiza los archivos de una carpeta por tipo y fecha.

    Con dry_run=True (por defecto) solo devuelve el plan. Para ejecutarlo,
    se vuelve a llamar con dry_run=False; el plan se recalcula en el servidor
    y se omiten los exclude_ids. Un fallo en un archivo no detiene el resto.
    """
    body = body or DriveOrganizeRequest()
    creds = get_creds()
    plan = _build_organize_plan(list_all_in_folder(creds, body.folder_id), body.only_media)

    if body.dry_run:
        return {"status": "ok", "data": {"dry_run": True, "count": len(plan), "items": plan}}

    result = execute_organize_plan(creds, plan, set(body.exclude_ids))
    return {"status": "ok", "data": {"dry_run": False, **result}}


# ─── Bandeja AIGlee/Entrada (fotos subidas desde PicSwipe) ───

@router.get("/inbox")
def get_inbox_status():
    """Estado de la revisión automática de AIGlee/Entrada."""
    return {"status": "ok", "data": drive_inbox.status()}


@router.post("/inbox/process")
@limiter.limit("15/minute")
def process_inbox_now(request: Request):
    """Coloca ya los archivos de AIGlee/Entrada, sin esperar al siguiente ciclo."""
    result = drive_inbox.process_inbox(get_creds())
    if result is None:
        return JSONResponse(status_code=409, content={
            "status": "error", "code": "INBOX_BUSY", "detail": "Ya se está procesando la bandeja",
        })
    return {"status": "ok", "data": result}


@router.get("/folder/{folder_id}")
def get_folder_contents(folder_id: str, max_results: int = Query(default=100, le=500)):
    """Lista el contenido de una carpeta específica."""
    return {"status": "ok", "data": list_folder(get_creds(), folder_id, max_results)}


@router.get("/file/{file_id}")
def get_file_info(file_id: str):
    """Obtiene metadatos de un archivo."""
    return {"status": "ok", "data": get_file_metadata(get_creds(), file_id)}


@router.post("/folder")
def create_drive_folder(body: DriveCreateFolderRequest):
    """Crea una carpeta en Drive."""
    folder_id = create_folder(get_creds(), body.name, body.parent_id)
    return {"status": "ok", "data": {"id": folder_id, "name": body.name}}


@router.post("/rename")
def rename_drive_file(
    body: DriveRenameRequest,
    provider: Optional[str] = Query(None, description="Provider is required for write operations"),
):
    """Renombra un archivo o carpeta (requiere provider explícito)."""
    if not provider:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "detail": "Explicit provider required for 'rename' operation",
                "code": "PROVIDER_REQUIRED",
            },
        )
    try:
        resolved = _credential_resolver.resolve(provider)
        storage_provider = registry.get_storage(provider)
        result = storage_provider.rename_file(
            resolved.credentials, body.file_id, body.new_name
        )
        return {"status": "ok", "data": result}
    except ProviderNotConnectedError as exc:
        return JSONResponse(
            status_code=401,
            content={
                "status": "error",
                "detail": str(exc),
                "code": "PROVIDER_NOT_CONNECTED",
            },
        )


@router.post("/copy")
def copy_drive_file(body: DriveCopyRequest):
    """Copia un archivo."""
    return {"status": "ok", "data": copy_file(get_creds(), body.file_id, body.new_name)}


@router.post("/move")
def move_drive_file(
    body: DriveMoveRequest,
    provider: Optional[str] = Query(None, description="Provider is required for write operations"),
):
    """Mueve un archivo a otra carpeta (requiere provider explícito)."""
    if not provider:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "detail": "Explicit provider required for 'move' operation",
                "code": "PROVIDER_REQUIRED",
            },
        )
    try:
        _storage_service.move_file(
            provider=provider,
            file_id=body.file_id,
            new_parent_id=body.new_parent_id,
        )
        return {
            "status": "ok",
            "data": {
                "moved": True,
                "file_id": body.file_id,
                "new_parent_id": body.new_parent_id,
            },
        }
    except ProviderNotConnectedError as exc:
        return JSONResponse(
            status_code=401,
            content={
                "status": "error",
                "detail": str(exc),
                "code": "PROVIDER_NOT_CONNECTED",
            },
        )
