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


def _parse_year_month(value: str) -> tuple[str, int] | None:
    """Extrae (año, mes) de '2024-03-05T...' (Drive) o '2024:03:05 10:00:00' (EXIF)."""
    if not value or len(value) < 7 or not value[:4].isdigit():
        return None
    try:
        month = int(value[5:7])
    except ValueError:
        return None
    if not 1 <= month <= 12 or value[:4] == "0000":
        return None
    return value[:4], month


def _fast_classify(name: str, mime_type: str, created_time: str = "", taken_time: str = "") -> dict:
    """Clasifica un archivo por mime type, extensión y fecha. Sin IA.

    Para fotos usa la fecha de captura (EXIF, taken_time) si existe;
    si no, la fecha de subida a Drive (created_time).
    """
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext in _CODE_EXTENSIONS:
        return {"category": "codigo", "suggested_folder": "Código"}
    for prefix, (category, base_folder) in _MIME_FOLDER_MAP.items():
        if mime_type.startswith(prefix):
            result = {"category": category, "suggested_folder": base_folder}
            if any(mime_type.startswith(dt) for dt in _DATE_ORGANIZED_TYPES):
                parsed, source = _parse_year_month(taken_time), "captura"
                if not parsed:
                    parsed, source = _parse_year_month(created_time), "subida"
                if parsed:
                    year, month = parsed
                    result["suggested_folder"] = f"{base_folder}/{year}/{_MONTH_NAMES[month]}"
                    result["date_source"] = source
            return result
    return {"category": "otro", "suggested_folder": None}


def _build_organize_plan(files: list[dict], only_media: bool) -> list[dict]:
    """Calcula a qué carpeta iría cada archivo, sin mover nada."""
    plan = []
    for f in files:
        mime = f.get("mimeType", "")
        if mime == "application/vnd.google-apps.folder":
            continue
        if only_media and not any(mime.startswith(dt) for dt in _DATE_ORGANIZED_TYPES):
            continue
        classification = _fast_classify(
            f["name"], mime, f.get("createdTime", ""),
            (f.get("imageMediaMetadata") or {}).get("time", ""),
        )
        if not classification.get("suggested_folder"):
            continue
        plan.append({
            "id": f["id"],
            "name": f["name"],
            "mimeType": mime,
            "parents": f.get("parents", []),
            "target_folder": classification["suggested_folder"],
            "category": classification["category"],
            "date_source": classification.get("date_source"),
        })
    return plan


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

    excluded = set(body.exclude_ids)
    folder_cache: dict[str, str] = {}
    results = []
    for item in plan:
        if item["id"] in excluded:
            continue
        target = item["target_folder"]
        try:
            if target not in folder_cache:
                folder_cache[target] = get_or_create_folder(creds, target)
            move_file(creds, item["id"], folder_cache[target], current_parents=item["parents"])
            results.append({"id": item["id"], "name": item["name"], "action_taken": f"movido a {target}"})
        except Exception as exc:  # noqa: BLE001 - se informa por archivo y se continúa
            logger.warning("No se pudo mover %s: %s", item["id"], exc)
            results.append({"id": item["id"], "name": item["name"], "action_taken": None, "error": str(exc)})

    moved = sum(1 for r in results if r["action_taken"])
    return {"status": "ok", "data": {
        "dry_run": False, "processed": len(results), "moved": moved,
        "failed": len(results) - moved, "results": results,
    }}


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
