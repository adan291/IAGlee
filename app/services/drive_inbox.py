"""Bandeja AIGlee/Entrada: coloca automáticamente lo que sube la app móvil PicSwipe.

PicSwipe crea la carpeta con el permiso drive.file (solo ve lo que ella crea), así
que no puede reutilizar una carpeta hecha por el backend. Para encontrarla sin
depender del nombre, PicSwipe la marca con la propiedad pública aiglee_role=inbox.
Pueden existir varias (p. ej. tras reinstalar la app): se procesan todas.
"""
import logging
import threading
import time
from datetime import datetime, timezone

from google.oauth2.credentials import Credentials

from app.drive_service import get_drive_service, list_all_in_folder
from app.services.drive_organizer import FOLDER_MIME, build_organize_plan, execute_organize_plan

logger = logging.getLogger(__name__)

INBOX_QUERY = (
    f"mimeType = '{FOLDER_MIME}' and trashed = false "
    "and properties has { key='aiglee_role' and value='inbox' }"
)

_lock = threading.Lock()
_state: dict = {"last_run": None, "last_result": None, "last_error": None}


def find_inbox_folders(creds: Credentials) -> list[dict]:
    service = get_drive_service(creds)
    result = service.files().list(q=INBOX_QUERY, fields="files(id, name)", pageSize=100).execute()
    return result.get("files", [])


def process_inbox(creds: Credentials) -> dict | None:
    """Organiza todo lo que haya en las bandejas. None si ya hay otra ejecución en curso."""
    if not _lock.acquire(blocking=False):
        return None
    started = time.monotonic()
    try:
        folders = find_inbox_folders(creds)
        totals = {"folders": len(folders), "processed": 0, "moved": 0, "failed": 0, "results": []}
        for folder in folders:
            plan = build_organize_plan(list_all_in_folder(creds, folder["id"]), only_media=False)
            if not plan:
                continue
            result = execute_organize_plan(creds, plan)
            for key in ("processed", "moved", "failed"):
                totals[key] += result[key]
            totals["results"].extend(result["results"])
        totals["duration_s"] = round(time.monotonic() - started, 2)
        if totals["processed"]:
            logger.info("Bandeja AIGlee: %d movidos, %d con error", totals["moved"], totals["failed"])
        _state.update(last_run=_now(), last_result=_summary(totals), last_error=None)
        return totals
    except Exception as exc:
        _state.update(last_run=_now(), last_error=str(exc))
        raise
    finally:
        _lock.release()


def status() -> dict:
    from app.config import INBOX_INTERVAL_MIN

    return {"enabled": INBOX_INTERVAL_MIN > 0, "interval_min": INBOX_INTERVAL_MIN, **_state}


def run_scheduled() -> None:
    """Tarea periódica: no hace nada si Google no está conectado; nunca lanza excepciones."""
    from app.auth import get_credentials
    from app.deps import DEFAULT_USER

    creds = get_credentials(DEFAULT_USER)
    if creds is None:
        return
    try:
        process_inbox(creds)
    except Exception as exc:  # noqa: BLE001 - un fallo de red no debe parar el scheduler
        logger.warning("Bandeja AIGlee: error en la revisión periódica: %s", exc)


def _summary(totals: dict) -> dict:
    return {k: totals[k] for k in ("folders", "processed", "moved", "failed")}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
