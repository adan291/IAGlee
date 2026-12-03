"""Proveedor de storage: Google Drive.

Adaptador que implementa StorageProvider delegando al drive_service existente.
"""
import logging
from app.providers.base import StorageProvider, StorageFile, AuthCredentials
from app.providers.google.auth import GoogleAuthProvider
from app import drive_service as ds

logger = logging.getLogger(__name__)


class GoogleDriveProvider(StorageProvider):
    """Implementación de StorageProvider para Google Drive."""

    name = "google_drive"

    def _native_creds(self, credentials: AuthCredentials):
        """Extrae credenciales nativas de Google."""
        return GoogleAuthProvider._to_native(credentials)

    def list_files(self, credentials: AuthCredentials, query: str = "",
                   max_results: int = 50) -> list[StorageFile]:
        """Lista archivos de Google Drive."""
        raw_files = ds.list_files(self._native_creds(credentials), query, max_results)
        return [
            StorageFile(
                id=f["id"],
                name=f["name"],
                mime_type=f.get("mimeType", ""),
                size=int(f.get("size", 0)),
                parent_id=(f.get("parents") or [""])[0],
                created_at=f.get("createdTime", ""),
                modified_at=f.get("modifiedTime", ""),
                is_folder=f.get("mimeType") == "application/vnd.google-apps.folder",
                raw=f,
            )
            for f in raw_files
        ]

    def move_file(self, credentials: AuthCredentials, file_id: str,
                  new_parent_id: str) -> bool:
        """Mueve un archivo en Drive."""
        ds.move_file(self._native_creds(credentials), file_id, new_parent_id)
        return True

    def delete_file(self, credentials: AuthCredentials, file_id: str) -> bool:
        """Elimina un archivo en Drive (a papelera)."""
        ds.delete_file(self._native_creds(credentials), file_id)
        return True

    def find_duplicates(self, credentials: AuthCredentials) -> list[dict]:
        """Encuentra archivos duplicados en Drive."""
        dupes = ds.find_duplicates(self._native_creds(credentials))
        return [{"name": name, "files": files} for name, files in dupes.items()]

    def get_or_create_folder(self, credentials: AuthCredentials,
                             folder_name: str, parent_id: str = "") -> str:
        """Obtiene o crea una carpeta en Drive por ruta."""
        return ds.get_or_create_folder(self._native_creds(credentials), folder_name)

    def create_folder(self, credentials: AuthCredentials, name: str,
                      parent_id: str = "") -> str:
        """Crea una carpeta en Drive."""
        return ds.create_folder(
            self._native_creds(credentials), name, parent_id or None
        )

    def rename_file(self, credentials: AuthCredentials, file_id: str,
                    new_name: str) -> dict:
        """Renombra un archivo o carpeta en Drive."""
        return ds.rename_file(self._native_creds(credentials), file_id, new_name)

    def copy_file(self, credentials: AuthCredentials, file_id: str,
                  new_name: str = None) -> dict:
        """Copia un archivo en Drive."""
        return ds.copy_file(self._native_creds(credentials), file_id, new_name)

    def list_folder(self, credentials: AuthCredentials, folder_id: str = "root",
                    max_results: int = 100) -> list:
        """Lista el contenido de una carpeta específica."""
        return ds.list_folder(self._native_creds(credentials), folder_id, max_results)
