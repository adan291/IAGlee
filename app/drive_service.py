"""Servicio para interactuar con Google Drive API."""
import logging
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.oauth2.credentials import Credentials

logger = logging.getLogger(__name__)


class DriveServiceError(Exception):
    """Error contextual de operaciones Drive."""

    def __init__(self, operation: str, resource_id: str, original_error: Exception,
                 status_code: int = 0, hint: str = "") -> None:
        self.operation = operation
        self.resource_id = resource_id
        self.status_code = status_code
        self.hint = hint
        super().__init__(
            f"Error en {operation} para recurso {resource_id}: {hint}"
        )


def _handle_google_error(error: Exception, service_name: str, operation: str, resource_id: str) -> None:
    """Analiza el código HTTP del error y relanza con contexto apropiado.

    - 401 → mensaje de re-autenticación
    - 403 → mensaje de permisos/scope faltante
    - 429 → mensaje de cuota excedida
    - Otros → mensaje genérico con operación y recurso
    """
    status_code = 0
    hint = f"Error en {operation} para recurso {resource_id}: {error}"

    if isinstance(error, HttpError):
        status_code = error.resp.status
        if status_code == 401:
            hint = "Necesitas re-autenticarte en /auth/login"
        elif status_code == 403:
            hint = "Falta el permiso o scope necesario para esta operación"
        elif status_code == 429:
            hint = "Se ha excedido la cuota de la API de Google. Intenta más tarde."
        else:
            hint = f"Error en {operation} para recurso {resource_id}: {error}"

    logger.error("Drive %s falló para recurso %s: %s", operation, resource_id, hint)
    raise DriveServiceError(
        operation=operation,
        resource_id=resource_id,
        original_error=error,
        status_code=status_code,
        hint=hint,
    ) from error


def get_drive_service(credentials: Credentials):
    """Crea el cliente de Drive API."""
    return build("drive", "v3", credentials=credentials)


def list_files(credentials: Credentials, query: str = "", max_results: int = 50) -> list[dict]:
    """Lista archivos en Drive."""
    try:
        service = get_drive_service(credentials)
        q = query or "trashed = false"
        results = service.files().list(
            q=q, pageSize=max_results,
            fields="files(id, name, mimeType, parents, createdTime, modifiedTime, size)",
        ).execute()
        return results.get("files", [])
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "list_files", query or "root")


def create_folder(credentials: Credentials, name: str, parent_id: str = None) -> str:
    """Crea una carpeta en Drive. Devuelve el ID."""
    try:
        service = get_drive_service(credentials)
        metadata = {"name": name, "mimeType": "application/vnd.google-apps.folder"}
        if parent_id:
            metadata["parents"] = [parent_id]
        folder = service.files().create(body=metadata, fields="id").execute()
        return folder["id"]
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "create_folder", name)


def move_file(credentials: Credentials, file_id: str, new_parent_id: str,
              current_parents: list[str] | None = None):
    """Mueve un archivo a otra carpeta.

    Si se pasan current_parents (p. ej. del listado), se ahorra una llamada a la API.
    """
    try:
        service = get_drive_service(credentials)
        if current_parents is None:
            file = service.files().get(fileId=file_id, fields="parents").execute()
            current_parents = file.get("parents", [])
        previous_parents = ",".join(current_parents)
        service.files().update(
            fileId=file_id,
            addParents=new_parent_id,
            removeParents=previous_parents,
            fields="id, parents",
        ).execute()
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "move_file", file_id)


def delete_file(credentials: Credentials, file_id: str):
    """Mueve un archivo a la papelera."""
    try:
        service = get_drive_service(credentials)
        service.files().update(fileId=file_id, body={"trashed": True}).execute()
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "delete_file", file_id)


def find_duplicates(credentials: Credentials) -> dict[str, list[dict]]:
    """Encuentra archivos duplicados por nombre."""
    try:
        files = list_files(credentials, max_results=500)
        name_map: dict[str, list[dict]] = {}
        for f in files:
            name = f["name"]
            if name not in name_map:
                name_map[name] = []
            name_map[name].append(f)
        return {name: items for name, items in name_map.items() if len(items) > 1}
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "find_duplicates", "all")


def rename_file(credentials: Credentials, file_id: str, new_name: str) -> dict:
    """Renombra un archivo o carpeta en Drive."""
    try:
        service = get_drive_service(credentials)
        updated = service.files().update(
            fileId=file_id,
            body={"name": new_name},
            fields="id, name",
        ).execute()
        return updated
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "rename_file", file_id)


def copy_file(credentials: Credentials, file_id: str, new_name: str = None) -> dict:
    """Copia un archivo en Drive. Devuelve el archivo copiado."""
    try:
        service = get_drive_service(credentials)
        body = {}
        if new_name:
            body["name"] = new_name
        copied = service.files().copy(
            fileId=file_id,
            body=body,
            fields="id, name, mimeType, parents",
        ).execute()
        return copied
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "copy_file", file_id)


def list_folder(credentials: Credentials, folder_id: str = "root", max_results: int = 100) -> list[dict]:
    """Lista el contenido de una carpeta específica."""
    try:
        service = get_drive_service(credentials)
        q = f"'{folder_id}' in parents and trashed = false"
        results = service.files().list(
            q=q,
            pageSize=min(max_results, 1000),
            orderBy="folder,name",
            fields="files(id, name, mimeType, parents, createdTime, modifiedTime, size)",
        ).execute()
        return results.get("files", [])
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "list_folder", folder_id)


def list_all_in_folder(credentials: Credentials, folder_id: str = "root") -> list[dict]:
    """Lista TODOS los archivos de una carpeta usando paginación. Sin límite."""
    try:
        service = get_drive_service(credentials)
        q = f"'{folder_id}' in parents and trashed = false"
        all_files: list[dict] = []
        page_token = None
        while True:
            results = service.files().list(
                q=q,
                pageSize=1000,
                pageToken=page_token,
                fields=(
                    "nextPageToken, files(id, name, mimeType, parents, createdTime, "
                    "modifiedTime, size, imageMediaMetadata(time))"
                ),
            ).execute()
            all_files.extend(results.get("files", []))
            page_token = results.get("nextPageToken")
            if not page_token:
                break
        return all_files
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "list_all_in_folder", folder_id)


def get_file_metadata(credentials: Credentials, file_id: str) -> dict:
    """Obtiene metadatos de un archivo."""
    try:
        service = get_drive_service(credentials)
        return service.files().get(
            fileId=file_id,
            fields="id, name, mimeType, parents, createdTime, modifiedTime, size",
        ).execute()
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "get_file_metadata", file_id)


def get_or_create_folder(credentials: Credentials, path: str) -> str:
    """Obtiene o crea una carpeta por ruta (ej: 'Legal/Contratos')."""
    try:
        service = get_drive_service(credentials)
        parts = path.strip("/").split("/")
        parent_id = "root"

        for part in parts:
            safe_part = part.replace("\\", "\\\\").replace("'", "\\'")
            query = (
                f"name = '{safe_part}' and mimeType = 'application/vnd.google-apps.folder' "
                f"and '{parent_id}' in parents and trashed = false"
            )
            results = service.files().list(q=query, fields="files(id)").execute()
            files = results.get("files", [])

            if files:
                parent_id = files[0]["id"]
            else:
                parent_id = create_folder(credentials, part, parent_id)

        return parent_id
    except DriveServiceError:
        raise
    except Exception as e:
        _handle_google_error(e, "Drive", "get_or_create_folder", path)
