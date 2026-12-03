"""Tests unitarios para el router de Drive multi-proveedor.

Verifican:
- GET /drive/files con y sin provider query parameter
- POST /drive/move requiere provider explícito (400 PROVIDER_REQUIRED)
- POST /drive/rename requiere provider explícito (400 PROVIDER_REQUIRED)
- Manejo de ProviderNotConnectedError (401 PROVIDER_NOT_CONNECTED)

Requisitos: 4.1, 4.2, 4.4, 4.5
"""

import os
import pytest
from unittest.mock import patch, MagicMock

# Configurar variables de entorno antes de importar módulos de la app
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client-id")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("AI_PROVIDER", "ollama")

from fastapi.testclient import TestClient
from app.main import app
from app.providers.exceptions import ProviderNotConnectedError, ProviderRequiredError


client = TestClient(app)


class TestGetFilesEndpoint:
    """Tests para GET /drive/files con soporte multi-proveedor."""

    @patch("app.routers.drive._storage_service")
    def test_list_files_without_provider_aggregates(self, mock_service: MagicMock) -> None:
        """Sin provider, agrega archivos de todos los proveedores conectados."""
        mock_service.list_files.return_value = [
            {"id": "1", "name": "doc.pdf", "provider": "google"},
            {"id": "2", "name": "sheet.xlsx", "provider": "microsoft"},
        ]
        response = client.get("/drive/files")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert len(data["data"]) == 2
        mock_service.list_files.assert_called_once_with(
            provider=None, query="", max_results=50
        )

    @patch("app.routers.drive._storage_service")
    def test_list_files_with_provider_filters(self, mock_service: MagicMock) -> None:
        """Con provider, retorna archivos solo de ese proveedor."""
        mock_service.list_files.return_value = [
            {"id": "1", "name": "doc.pdf", "provider": "google"},
        ]
        response = client.get("/drive/files?provider=google")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert len(data["data"]) == 1
        mock_service.list_files.assert_called_once_with(
            provider="google", query="", max_results=50
        )

    @patch("app.routers.drive._storage_service")
    def test_list_files_with_query_and_max_results(self, mock_service: MagicMock) -> None:
        """Pasa query y max_results al servicio."""
        mock_service.list_files.return_value = []
        response = client.get("/drive/files?provider=google&query=report&max_results=10")
        assert response.status_code == 200
        mock_service.list_files.assert_called_once_with(
            provider="google", query="report", max_results=10
        )

    @patch("app.routers.drive._storage_service")
    def test_list_files_provider_not_connected(self, mock_service: MagicMock) -> None:
        """Retorna 401 PROVIDER_NOT_CONNECTED si el proveedor no está conectado."""
        mock_service.list_files.side_effect = ProviderNotConnectedError("microsoft")
        response = client.get("/drive/files?provider=microsoft")
        assert response.status_code == 401
        data = response.json()
        assert data["status"] == "error"
        assert data["code"] == "PROVIDER_NOT_CONNECTED"
        assert "microsoft" in data["detail"]


class TestMoveEndpoint:
    """Tests para POST /drive/move con provider requerido."""

    @patch("app.routers.drive._storage_service")
    def test_move_without_provider_returns_400(self, mock_service: MagicMock) -> None:
        """Sin provider, retorna 400 PROVIDER_REQUIRED."""
        response = client.post(
            "/drive/move",
            json={"file_id": "file1", "new_parent_id": "folder1"},
        )
        assert response.status_code == 400
        data = response.json()
        assert data["status"] == "error"
        assert data["code"] == "PROVIDER_REQUIRED"
        mock_service.move_file.assert_not_called()

    @patch("app.routers.drive._storage_service")
    def test_move_with_provider_succeeds(self, mock_service: MagicMock) -> None:
        """Con provider, ejecuta la operación de mover."""
        mock_service.move_file.return_value = True
        response = client.post(
            "/drive/move?provider=google",
            json={"file_id": "file1", "new_parent_id": "folder1"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["data"]["moved"] is True
        assert data["data"]["file_id"] == "file1"
        assert data["data"]["new_parent_id"] == "folder1"
        mock_service.move_file.assert_called_once_with(
            provider="google", file_id="file1", new_parent_id="folder1"
        )

    @patch("app.routers.drive._storage_service")
    def test_move_provider_not_connected(self, mock_service: MagicMock) -> None:
        """Retorna 401 si el proveedor no está conectado."""
        mock_service.move_file.side_effect = ProviderNotConnectedError("microsoft")
        response = client.post(
            "/drive/move?provider=microsoft",
            json={"file_id": "file1", "new_parent_id": "folder1"},
        )
        assert response.status_code == 401
        data = response.json()
        assert data["status"] == "error"
        assert data["code"] == "PROVIDER_NOT_CONNECTED"


class TestRenameEndpoint:
    """Tests para POST /drive/rename con provider requerido."""

    @patch("app.routers.drive._credential_resolver")
    @patch("app.routers.drive.registry")
    def test_rename_without_provider_returns_400(
        self, mock_registry: MagicMock, mock_resolver: MagicMock
    ) -> None:
        """Sin provider, retorna 400 PROVIDER_REQUIRED."""
        response = client.post(
            "/drive/rename",
            json={"file_id": "file1", "new_name": "new_name.txt"},
        )
        assert response.status_code == 400
        data = response.json()
        assert data["status"] == "error"
        assert data["code"] == "PROVIDER_REQUIRED"
        mock_resolver.resolve.assert_not_called()

    @patch("app.routers.drive._credential_resolver")
    @patch("app.routers.drive.registry")
    def test_rename_with_provider_succeeds(
        self, mock_registry: MagicMock, mock_resolver: MagicMock
    ) -> None:
        """Con provider, ejecuta la operación de renombrar."""
        mock_resolved = MagicMock()
        mock_resolver.resolve.return_value = mock_resolved
        mock_storage = MagicMock()
        mock_storage.rename_file.return_value = {"id": "file1", "name": "new_name.txt"}
        mock_registry.get_storage.return_value = mock_storage

        response = client.post(
            "/drive/rename?provider=google",
            json={"file_id": "file1", "new_name": "new_name.txt"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["data"]["name"] == "new_name.txt"
        mock_resolver.resolve.assert_called_once_with("google")
        mock_storage.rename_file.assert_called_once_with(
            mock_resolved.credentials, "file1", "new_name.txt"
        )

    @patch("app.routers.drive._credential_resolver")
    @patch("app.routers.drive.registry")
    def test_rename_provider_not_connected(
        self, mock_registry: MagicMock, mock_resolver: MagicMock
    ) -> None:
        """Retorna 401 si el proveedor no está conectado."""
        mock_resolver.resolve.side_effect = ProviderNotConnectedError("microsoft")
        response = client.post(
            "/drive/rename?provider=microsoft",
            json={"file_id": "file1", "new_name": "new_name.txt"},
        )
        assert response.status_code == 401
        data = response.json()
        assert data["status"] == "error"
        assert data["code"] == "PROVIDER_NOT_CONNECTED"
