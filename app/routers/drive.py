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
from app.schemas import DriveRenameRequest, DriveCopyRequest, DriveMoveRequest, DriveCreateFolderRequest
from app.services.multi_storage import MultiProviderStorageService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/drive", tags=["drive"])

# ─── Instancias de servicios multi-proveedor ────────────

_storage_service = MultiProviderStorageService()
_credential_resolver = CredentialResolver()

# ─── Helpers de clasificación ───────────────────────────

_MONTH_NAMES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
    7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}
_DATE_ORGANIZED_TYPES = {"image/", "video/", "audio/"}
_MIME_FOLDER_MAP = {
    "image/": ("imagen", "Imágenes"), "video/": ("video", "Videos"), "audio/": ("audio", "Música"),
    "application/pdf": ("documento", "Documentos/PDFs"),
    "application/vnd.google-apps.document": ("documento", "Documentos"),
    "application/vnd.google-apps.spreadsheet": ("hoja_calculo", "Hojas de Cálculo"),
    "application/vnd.google-apps.presentation": ("presentacion", "Presentaciones"),
    "application/vnd.openxmlformats-officedocument.wordprocessingml": ("documento", "Documentos"),
    "application/vnd.openxmlformats-officedocument.spreadsheetml": ("hoja_calculo", "Hojas de Cálculo"),
    "application/vnd.openxmlformats-officedocument.presentationml": ("presentacion", "Presentaciones"),
    "application/msword": ("documento", "Documentos"),
    "application/vnd.ms-excel": ("hoja_calculo", "Hojas de Cálculo"),
    "application/vnd.ms-powerpoint": ("presentacion", "Presentaciones"),
    "application/zip": ("archivo", "Archivos Comprimidos"),
    "application/x-rar": ("archivo", "Archivos Comprimidos"),
    "application/x-7z": ("archivo", "Archivos Comprimidos"),
    "text/": ("documento", "Documentos/Texto"),
}
_CODE_EXTENSIONS = {".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".cpp", ".c", ".h", ".go", ".rs", ".rb", ".php", ".html", ".css", ".json", ".yaml", ".yml", ".xml", ".sql", ".sh", ".bat"}


def _fast_classify(name: str, mime_type: str, created_time: str = "") -> dict:
    """Clasifica un archivo por mime type, extensión y fecha. Sin IA."""
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext in _CODE_EXTENSIONS:
        return {"category": "codigo", "suggested_folder": "Código"}
    for prefix, (category, base_folder) in _MIME_FOLDER_MAP.items():
        if mime_type.startswith(prefix):
            folder = base_folder
            if any(mime_type.startswith(dt) for dt in _DATE_ORGANIZED_TYPES) and created_time:
                try:
                    year = created_time[:4]
                    month = int(created_time[5:7])
                    month_name = _MONTH_NAMES.get(month, str(month))
                    folder = f"{base_folder}/{year}/{month_name}"
                except (ValueError, IndexError):
                    pass
            return {"category": category, "suggested_folder": folder}
    return {"category": "otro", "suggested_folder": None}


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
def auto_organize_drive(request: Request):
    """Organiza archivos sueltos en la raíz de Drive por tipo y fecha."""
    creds = get_creds()
    files = list_all_in_folder(creds, "root")
    results = []
    folder_cache: dict[str, str] = {}

    for f in files:
        if f["mimeType"] == "application/vnd.google-apps.folder":
            continue
        classification = _fast_classify(f["name"], f["mimeType"], f.get("createdTime", ""))
        action_taken = None
        folder = classification.get("suggested_folder")
        if folder:
            if folder not in folder_cache:
                folder_cache[folder] = get_or_create_folder(creds, folder)
            move_file(creds, f["id"], folder_cache[folder])
            action_taken = f"moved to {folder}"
        results.append({"id": f["id"], "name": f["name"], "classification": classification, "action_taken": action_taken})
    return {"status": "ok", "data": {"processed": len(results), "results": results}}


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
