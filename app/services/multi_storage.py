"""Servicio de storage multi-proveedor.

Orquesta operaciones de almacenamiento a través de múltiples proveedores,
permitiendo listar archivos de uno o todos los proveedores conectados,
y ejecutar operaciones de escritura con provider explícito.
"""
import logging
from typing import Optional

from app.providers import registry
from app.providers.credential_resolver import CredentialResolver
from app.providers.exceptions import ProviderNotConnectedError, ProviderRequiredError

logger = logging.getLogger(__name__)


class MultiProviderStorageService:
    """Servicio de storage multi-proveedor."""

    def __init__(
        self,
        credential_resolver: Optional[CredentialResolver] = None,
    ) -> None:
        """Inicializa el servicio con un CredentialResolver.

        Args:
            credential_resolver: Resolver de credenciales. Si es None, crea uno nuevo.
        """
        self._resolver = credential_resolver or CredentialResolver()

    def list_files(
        self,
        provider: Optional[str] = None,
        query: str = "",
        max_results: int = 50,
    ) -> list[dict]:
        """Lista archivos de un proveedor específico o de todos los conectados.

        Si provider es especificado, retorna archivos solo de ese proveedor.
        Si provider es None, agrega archivos de todos los proveedores de storage
        conectados. Si algún proveedor no está conectado, lanza
        ProviderNotConnectedError (fail-closed).

        Args:
            provider: Identificador del proveedor (ej: 'google', 'microsoft').
                      Si es None, agrega de todos.
            query: Filtro de búsqueda para archivos.
            max_results: Número máximo de resultados por proveedor.

        Returns:
            Lista de diccionarios con información de archivos, cada uno
            incluyendo un campo 'provider' identificando su origen.

        Raises:
            ProviderNotConnectedError: Si el proveedor especificado o alguno
                de los registrados no está conectado.
        """
        if provider:
            return self._list_from_single_provider(provider, query, max_results)
        return self._list_from_all_providers(query, max_results)

    def move_file(
        self, provider: str, file_id: str, new_parent_id: str
    ) -> bool:
        """Mueve un archivo a otra carpeta (requiere provider explícito).

        Args:
            provider: Identificador del proveedor donde reside el archivo.
            file_id: ID del archivo a mover.
            new_parent_id: ID de la carpeta destino.

        Returns:
            True si la operación fue exitosa.

        Raises:
            ProviderRequiredError: Si provider es None o vacío.
            ProviderNotConnectedError: Si el proveedor no está conectado.
        """
        if not provider:
            raise ProviderRequiredError("move_file")

        resolved = self._resolver.resolve(provider)
        storage_provider = registry.get_storage(provider)
        result = storage_provider.move_file(
            resolved.credentials, file_id, new_parent_id
        )
        return result

    def delete_file(self, provider: str, file_id: str) -> bool:
        """Elimina un archivo (requiere provider explícito).

        Args:
            provider: Identificador del proveedor donde reside el archivo.
            file_id: ID del archivo a eliminar.

        Returns:
            True si la operación fue exitosa.

        Raises:
            ProviderRequiredError: Si provider es None o vacío.
            ProviderNotConnectedError: Si el proveedor no está conectado.
        """
        if not provider:
            raise ProviderRequiredError("delete_file")

        resolved = self._resolver.resolve(provider)
        storage_provider = registry.get_storage(provider)
        result = storage_provider.delete_file(resolved.credentials, file_id)
        return result

    def _list_from_single_provider(
        self, provider: str, query: str, max_results: int
    ) -> list[dict]:
        """Lista archivos de un solo proveedor.

        Args:
            provider: Identificador del proveedor.
            query: Filtro de búsqueda.
            max_results: Número máximo de resultados.

        Returns:
            Lista de archivos con campo 'provider' incluido.
        """
        resolved = self._resolver.resolve(provider)
        storage_provider = registry.get_storage(provider)
        files = storage_provider.list_files(
            resolved.credentials, query, max_results
        )
        return [self._file_to_dict(f, provider) for f in files]

    def _list_from_all_providers(
        self, query: str, max_results: int
    ) -> list[dict]:
        """Lista archivos de todos los proveedores de storage conectados.

        Usa resolve_all para verificar que todos estén conectados (fail-closed).

        Args:
            query: Filtro de búsqueda.
            max_results: Número máximo de resultados por proveedor.

        Returns:
            Lista agregada de archivos de todos los proveedores.

        Raises:
            ProviderNotConnectedError: Si algún proveedor registrado no está conectado.
        """
        all_resolved = self._resolver.resolve_all("storage")
        all_files: list[dict] = []

        for resolved in all_resolved:
            storage_provider = registry.get_storage(resolved.provider_id)
            files = storage_provider.list_files(
                resolved.credentials, query, max_results
            )
            all_files.extend(
                self._file_to_dict(f, resolved.provider_id) for f in files
            )

        return all_files

    @staticmethod
    def _file_to_dict(file: "StorageFile", provider_id: str) -> dict:
        """Convierte un StorageFile a diccionario con campo provider.

        Args:
            file: Objeto StorageFile del proveedor.
            provider_id: Identificador del proveedor origen.

        Returns:
            Diccionario con los datos del archivo y el campo 'provider'.
        """
        return {
            "id": file.id,
            "name": file.name,
            "mime_type": file.mime_type,
            "size": file.size,
            "modified_at": file.modified_at,
            "is_folder": file.is_folder,
            "provider": provider_id,
        }
