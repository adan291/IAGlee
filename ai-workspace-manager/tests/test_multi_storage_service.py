"""Tests para MultiProviderStorageService."""
from unittest.mock import patch, MagicMock

import pytest

from app.providers.base import StorageFile, AuthCredentials
from app.providers.credential_resolver import CredentialResolver, ResolvedCredentials
from app.providers.exceptions import ProviderNotConnectedError, ProviderRequiredError
from app.services.multi_storage import MultiProviderStorageService


def _make_resolved(provider_id: str) -> ResolvedCredentials:
    """Helper para crear ResolvedCredentials de prueba."""
    return ResolvedCredentials(
        provider_id=provider_id,
        credentials=AuthCredentials(
            provider=provider_id,
            access_token=f"token_{provider_id}",
            refresh_token=f"refresh_{provider_id}",
        ),
        is_expired=False,
    )


def _make_storage_file(file_id: str, name: str) -> StorageFile:
    """Helper para crear StorageFile de prueba."""
    return StorageFile(
        id=file_id,
        name=name,
        mime_type="application/pdf",
        size=1024,
        modified_at="2024-01-15T10:00:00Z",
        is_folder=False,
    )


@pytest.fixture
def mock_resolver() -> MagicMock:
    """Mock del CredentialResolver."""
    return MagicMock(spec=CredentialResolver)


@pytest.fixture
def service(mock_resolver: MagicMock) -> MultiProviderStorageService:
    """Instancia del servicio con resolver mockeado."""
    return MultiProviderStorageService(credential_resolver=mock_resolver)


class TestListFiles:
    """Tests para list_files."""

    def test_list_from_single_provider(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que lista archivos de un solo proveedor especificado."""
        mock_resolver.resolve.return_value = _make_resolved("google")

        mock_storage = MagicMock()
        mock_storage.list_files.return_value = [
            _make_storage_file("f1", "doc.pdf"),
            _make_storage_file("f2", "report.xlsx"),
        ]

        with patch("app.services.multi_storage.registry") as mock_registry:
            mock_registry.get_storage.return_value = mock_storage
            result = service.list_files(provider="google", query="", max_results=50)

        assert len(result) == 2
        assert result[0]["id"] == "f1"
        assert result[0]["name"] == "doc.pdf"
        assert result[0]["provider"] == "google"
        assert result[1]["provider"] == "google"
        mock_resolver.resolve.assert_called_once_with("google")

    def test_list_from_all_providers(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que agrega archivos de todos los proveedores cuando provider es None."""
        mock_resolver.resolve_all.return_value = [
            _make_resolved("google"),
            _make_resolved("microsoft"),
        ]

        google_storage = MagicMock()
        google_storage.list_files.return_value = [
            _make_storage_file("g1", "google_doc.pdf"),
        ]

        ms_storage = MagicMock()
        ms_storage.list_files.return_value = [
            _make_storage_file("m1", "onedrive_file.docx"),
        ]

        with patch("app.services.multi_storage.registry") as mock_registry:
            mock_registry.get_storage.side_effect = lambda name: (
                google_storage if name == "google" else ms_storage
            )
            result = service.list_files(provider=None, query="", max_results=50)

        assert len(result) == 2
        providers = {f["provider"] for f in result}
        assert providers == {"google", "microsoft"}
        mock_resolver.resolve_all.assert_called_once_with("storage")

    def test_list_raises_when_provider_not_connected(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que lanza ProviderNotConnectedError si el proveedor no está conectado."""
        mock_resolver.resolve.side_effect = ProviderNotConnectedError("google")

        with pytest.raises(ProviderNotConnectedError) as exc_info:
            service.list_files(provider="google")

        assert exc_info.value.provider_id == "google"

    def test_list_all_raises_when_any_disconnected(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica fail-closed: lanza error si algún proveedor está desconectado."""
        mock_resolver.resolve_all.side_effect = ProviderNotConnectedError("microsoft")

        with pytest.raises(ProviderNotConnectedError) as exc_info:
            service.list_files(provider=None)

        assert exc_info.value.provider_id == "microsoft"

    def test_list_passes_query_and_max_results(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que pasa query y max_results al proveedor."""
        mock_resolver.resolve.return_value = _make_resolved("google")

        mock_storage = MagicMock()
        mock_storage.list_files.return_value = []

        with patch("app.services.multi_storage.registry") as mock_registry:
            mock_registry.get_storage.return_value = mock_storage
            service.list_files(provider="google", query="budget", max_results=10)

        mock_storage.list_files.assert_called_once()
        call_args = mock_storage.list_files.call_args
        assert call_args[0][1] == "budget"
        assert call_args[0][2] == 10

    def test_each_file_includes_provider_field(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que cada archivo en la respuesta incluye el campo 'provider'."""
        mock_resolver.resolve.return_value = _make_resolved("microsoft")

        mock_storage = MagicMock()
        mock_storage.list_files.return_value = [
            _make_storage_file("f1", "file1.txt"),
            _make_storage_file("f2", "file2.txt"),
        ]

        with patch("app.services.multi_storage.registry") as mock_registry:
            mock_registry.get_storage.return_value = mock_storage
            result = service.list_files(provider="microsoft")

        for file_dict in result:
            assert "provider" in file_dict
            assert file_dict["provider"] == "microsoft"


class TestMoveFile:
    """Tests para move_file."""

    def test_move_file_success(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que mueve un archivo exitosamente."""
        mock_resolver.resolve.return_value = _make_resolved("google")

        mock_storage = MagicMock()
        mock_storage.move_file.return_value = True

        with patch("app.services.multi_storage.registry") as mock_registry:
            mock_registry.get_storage.return_value = mock_storage
            result = service.move_file(
                provider="google", file_id="file_123", new_parent_id="folder_456"
            )

        assert result is True
        mock_storage.move_file.assert_called_once()

    def test_move_file_raises_without_provider(
        self, service: MultiProviderStorageService
    ) -> None:
        """Verifica que lanza ProviderRequiredError si provider es vacío."""
        with pytest.raises(ProviderRequiredError) as exc_info:
            service.move_file(provider="", file_id="f1", new_parent_id="folder")

        assert exc_info.value.operation == "move_file"

    def test_move_file_raises_with_none_provider(
        self, service: MultiProviderStorageService
    ) -> None:
        """Verifica que lanza ProviderRequiredError si provider es None."""
        with pytest.raises(ProviderRequiredError) as exc_info:
            service.move_file(provider=None, file_id="f1", new_parent_id="folder")  # type: ignore[arg-type]

        assert exc_info.value.operation == "move_file"

    def test_move_file_raises_when_not_connected(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que lanza ProviderNotConnectedError si el proveedor no está conectado."""
        mock_resolver.resolve.side_effect = ProviderNotConnectedError("microsoft")

        with pytest.raises(ProviderNotConnectedError):
            service.move_file(
                provider="microsoft", file_id="f1", new_parent_id="folder"
            )


class TestDeleteFile:
    """Tests para delete_file."""

    def test_delete_file_success(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que elimina un archivo exitosamente."""
        mock_resolver.resolve.return_value = _make_resolved("google")

        mock_storage = MagicMock()
        mock_storage.delete_file.return_value = True

        with patch("app.services.multi_storage.registry") as mock_registry:
            mock_registry.get_storage.return_value = mock_storage
            result = service.delete_file(provider="google", file_id="file_789")

        assert result is True
        mock_storage.delete_file.assert_called_once()

    def test_delete_file_raises_without_provider(
        self, service: MultiProviderStorageService
    ) -> None:
        """Verifica que lanza ProviderRequiredError si provider es vacío."""
        with pytest.raises(ProviderRequiredError) as exc_info:
            service.delete_file(provider="", file_id="f1")

        assert exc_info.value.operation == "delete_file"

    def test_delete_file_raises_with_none_provider(
        self, service: MultiProviderStorageService
    ) -> None:
        """Verifica que lanza ProviderRequiredError si provider es None."""
        with pytest.raises(ProviderRequiredError) as exc_info:
            service.delete_file(provider=None, file_id="f1")  # type: ignore[arg-type]

        assert exc_info.value.operation == "delete_file"

    def test_delete_file_raises_when_not_connected(
        self, service: MultiProviderStorageService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que lanza ProviderNotConnectedError si el proveedor no está conectado."""
        mock_resolver.resolve.side_effect = ProviderNotConnectedError("google")

        with pytest.raises(ProviderNotConnectedError):
            service.delete_file(provider="google", file_id="f1")


class TestFileToDict:
    """Tests para _file_to_dict."""

    def test_converts_storage_file_to_dict(self) -> None:
        """Verifica que convierte StorageFile a dict con todos los campos."""
        file = StorageFile(
            id="abc123",
            name="report.pdf",
            mime_type="application/pdf",
            size=2048,
            modified_at="2024-03-01T12:00:00Z",
            is_folder=False,
        )

        result = MultiProviderStorageService._file_to_dict(file, "google")

        assert result == {
            "id": "abc123",
            "name": "report.pdf",
            "mime_type": "application/pdf",
            "size": 2048,
            "modified_at": "2024-03-01T12:00:00Z",
            "is_folder": False,
            "provider": "google",
        }

    def test_converts_folder_to_dict(self) -> None:
        """Verifica que convierte una carpeta correctamente."""
        folder = StorageFile(
            id="folder_1",
            name="Documents",
            mime_type="application/vnd.google-apps.folder",
            size=0,
            modified_at="2024-02-20T08:30:00Z",
            is_folder=True,
        )

        result = MultiProviderStorageService._file_to_dict(folder, "microsoft")

        assert result["is_folder"] is True
        assert result["provider"] == "microsoft"
