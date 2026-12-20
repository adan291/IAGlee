"""Proveedor de storage: OneDrive via Microsoft Graph API.

Usa Microsoft Graph API v1.0 para operaciones de archivos.
"""
import logging
import httpx
from app.providers.base import StorageProvider, StorageFile, AuthCredentials

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def _headers(credentials: AuthCredentials) -> dict:
    """Headers de autorización para Microsoft Graph."""
    return {"Authorization": f"Bearer {credentials.access_token}"}


class OneDriveProvider(StorageProvider):
    """Implementación de StorageProvider para OneDrive."""

    name = "onedrive"

    def list_files(self, credentials: AuthCredentials, query: str = "",
                   max_results: int = 50) -> list[StorageFile]:
        """Lista archivos de OneDrive."""
        if query:
            url = f"{GRAPH_BASE}/me/drive/root/search(q='{query}')"
        else:
            url = f"{GRAPH_BASE}/me/drive/root/children"
        params = {"$top": max_results}
        resp = httpx.get(url, headers=_headers(credentials), params=params, timeout=30.0)
        resp.raise_for_status()

        return [
            StorageFile(
                id=item["id"],
                name=item["name"],
                mime_type=item.get("file", {}).get("mimeType", "folder"),
                size=item.get("size", 0),
                parent_id=item.get("parentReference", {}).get("id", ""),
                created_at=item.get("createdDateTime", ""),
                modified_at=item.get("lastModifiedDateTime", ""),
                is_folder="folder" in item,
                raw=item,
            )
            for item in resp.json().get("value", [])
        ]

    def move_file(self, credentials: AuthCredentials, file_id: str,
                  new_parent_id: str) -> bool:
        """Mueve un archivo en OneDrive."""
        url = f"{GRAPH_BASE}/me/drive/items/{file_id}"
        resp = httpx.patch(
            url, headers=_headers(credentials),
            json={"parentReference": {"id": new_parent_id}}, timeout=30.0,
        )
        resp.raise_for_status()
        return True

    def delete_file(self, credentials: AuthCredentials, file_id: str) -> bool:
        """Elimina un archivo en OneDrive."""
        url = f"{GRAPH_BASE}/me/drive/items/{file_id}"
        resp = httpx.delete(url, headers=_headers(credentials), timeout=30.0)
        resp.raise_for_status()
        return True

    def find_duplicates(self, credentials: AuthCredentials) -> list[dict]:
        """Encuentra archivos duplicados en OneDrive por nombre."""
        files = self.list_files(credentials, max_results=500)
        name_map: dict[str, list[StorageFile]] = {}
        for f in files:
            if f.is_folder:
                continue
            if f.name not in name_map:
                name_map[f.name] = []
            name_map[f.name].append(f)
        return [
            {"name": name, "files": [{"id": f.id, "name": f.name, "size": f.size} for f in items]}
            for name, items in name_map.items() if len(items) > 1
        ]

    def get_or_create_folder(self, credentials: AuthCredentials,
                             folder_name: str, parent_id: str = "") -> str:
        """Obtiene o crea una carpeta en OneDrive por ruta."""
        parts = folder_name.strip("/").split("/")
        current_parent = parent_id or "root"

        for part in parts:
            # Buscar si existe
            if current_parent == "root":
                url = f"{GRAPH_BASE}/me/drive/root/children"
            else:
                url = f"{GRAPH_BASE}/me/drive/items/{current_parent}/children"

            resp = httpx.get(
                url, headers=_headers(credentials),
                params={"$filter": f"name eq '{part}'"}, timeout=30.0,
            )
            resp.raise_for_status()
            items = resp.json().get("value", [])
            folders = [i for i in items if "folder" in i and i["name"] == part]

            if folders:
                current_parent = folders[0]["id"]
            else:
                current_parent = self.create_folder(credentials, part, current_parent)

        return current_parent

    def create_folder(self, credentials: AuthCredentials, name: str,
                      parent_id: str = "") -> str:
        """Crea una carpeta en OneDrive."""
        parent = parent_id or "root"
        if parent == "root":
            url = f"{GRAPH_BASE}/me/drive/root/children"
        else:
            url = f"{GRAPH_BASE}/me/drive/items/{parent}/children"

        resp = httpx.post(
            url, headers=_headers(credentials),
            json={"name": name, "folder": {}, "@microsoft.graph.conflictBehavior": "rename"},
            timeout=30.0,
        )
        resp.raise_for_status()
        return resp.json()["id"]
