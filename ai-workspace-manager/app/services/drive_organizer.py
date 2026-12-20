"""Organización de archivos de Drive por tipo y fecha (sin IA).

Lo usan el botón "Organizar esta carpeta" de la web y la bandeja AIGlee/Entrada
que rellena la app móvil PicSwipe.
"""
import logging

from google.oauth2.credentials import Credentials

from app.drive_service import get_or_create_folder, move_file

logger = logging.getLogger(__name__)

FOLDER_MIME = "application/vnd.google-apps.folder"

_MONTH_NAMES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
    7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}
DATE_ORGANIZED_TYPES = ("image/", "video/", "audio/")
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
_CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".cpp", ".c", ".h", ".go", ".rs", ".rb", ".php",
    ".html", ".css", ".json", ".yaml", ".yml", ".xml", ".sql", ".sh", ".bat",
}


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


def fast_classify(name: str, mime_type: str, created_time: str = "", taken_time: str = "") -> dict:
    """Clasifica un archivo por mime type, extensión y fecha.

    Para fotos usa la fecha de captura (EXIF, taken_time) si existe;
    si no, la fecha de creación en Drive (created_time).
    """
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext in _CODE_EXTENSIONS:
        return {"category": "codigo", "suggested_folder": "Código"}
    for prefix, (category, base_folder) in _MIME_FOLDER_MAP.items():
        if mime_type.startswith(prefix):
            result = {"category": category, "suggested_folder": base_folder}
            if mime_type.startswith(DATE_ORGANIZED_TYPES):
                parsed, source = _parse_year_month(taken_time), "captura"
                if not parsed:
                    parsed, source = _parse_year_month(created_time), "subida"
                if parsed:
                    year, month = parsed
                    result["suggested_folder"] = f"{base_folder}/{year}/{_MONTH_NAMES[month]}"
                    result["date_source"] = source
            return result
    return {"category": "otro", "suggested_folder": None}


def build_organize_plan(files: list[dict], only_media: bool) -> list[dict]:
    """Calcula a qué carpeta iría cada archivo, sin mover nada."""
    plan = []
    for f in files:
        mime = f.get("mimeType", "")
        if mime == FOLDER_MIME:
            continue
        if only_media and not mime.startswith(DATE_ORGANIZED_TYPES):
            continue
        classification = fast_classify(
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


def execute_organize_plan(creds: Credentials, plan: list[dict], exclude_ids: set[str] | None = None) -> dict:
    """Mueve cada archivo del plan. Un fallo en un archivo no detiene el resto."""
    excluded = exclude_ids or set()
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
    return {"processed": len(results), "moved": moved, "failed": len(results) - moved, "results": results}
