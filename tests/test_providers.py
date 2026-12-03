"""Tests para la capa de abstracción multi-proveedor.

Verifica:
- Dataclasses base (EmailMessage, StorageFile, AuthCredentials)
- ProviderRegistry: registro, selección y cambio de proveedores
- Adaptadores Google: GmailProvider, GoogleDriveProvider delegando a servicios legacy
- Endpoints /providers y /providers/switch
"""

import os
import pytest
from unittest.mock import MagicMock, patch

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client-id")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("AI_PROVIDER", "ollama")

from app.providers.base import (
    EmailMessage, StorageFile, AuthCredentials,
    EmailProvider, StorageProvider, AuthProvider,
)
from app.providers import ProviderRegistry


# ─── Dataclasses ────────────────────────────────────────


class TestEmailMessage:
    """Tests para el dataclass EmailMessage."""

    def test_create_with_required_fields(self) -> None:
        """Se puede crear con solo los campos requeridos."""
        msg = EmailMessage(id="1", subject="Hola", sender="a@b.com",
                           to=["c@d.com"], date="2025-01-01", body="texto")
        assert msg.id == "1"
        assert msg.subject == "Hola"
        assert msg.labels == []
        assert msg.attachments == []
        assert msg.is_read is True

    def test_defaults_are_independent(self) -> None:
        """Las listas por defecto no se comparten entre instancias."""
        msg1 = EmailMessage(id="1", subject="A", sender="a@b.com",
                            to=[], date="", body="")
        msg2 = EmailMessage(id="2", subject="B", sender="a@b.com",
                            to=[], date="", body="")
        msg1.labels.append("test")
        assert msg2.labels == []


class TestStorageFile:
    """Tests para el dataclass StorageFile."""

    def test_create_with_defaults(self) -> None:
        """Se puede crear con valores por defecto."""
        f = StorageFile(id="f1", name="doc.pdf", mime_type="application/pdf")
        assert f.size == 0
        assert f.is_folder is False
        assert f.raw == {}

    def test_folder_flag(self) -> None:
        """El flag is_folder se puede establecer."""
        f = StorageFile(id="f2", name="Docs", mime_type="folder", is_folder=True)
        assert f.is_folder is True


class TestAuthCredentials:
    """Tests para el dataclass AuthCredentials."""

    def test_create_google_credentials(self) -> None:
        """Se pueden crear credenciales de Google."""
        creds = AuthCredentials(
            provider="google",
            access_token="token123",
            refresh_token="refresh456",
            scopes=["gmail.modify"],
        )
        assert creds.provider == "google"
        assert creds.access_token == "token123"
        assert creds.raw is None

    def test_create_microsoft_credentials(self) -> None:
        """Se pueden crear credenciales de Microsoft."""
        creds = AuthCredentials(
            provider="microsoft",
            access_token="ms-token",
            raw={"id_token": "jwt-here"},
        )
        assert creds.provider == "microsoft"
        assert creds.raw["id_token"] == "jwt-here"


# ─── ProviderRegistry ──────────────────────────────────


class _FakeEmailProvider(EmailProvider):
    """Proveedor de email falso para tests."""
    name = "fake_email"
    def list_emails(self, *a, **kw): return {}
    def get_email(self, *a, **kw): return EmailMessage(id="1", subject="", sender="", to=[], date="", body="")
    def apply_label(self, *a, **kw): return True
    def archive_email(self, *a, **kw): return True
    def delete_email(self, *a, **kw): return True
    def get_or_create_label(self, *a, **kw): return "id"
    def list_labels(self, *a, **kw): return []


class _FakeStorageProvider(StorageProvider):
    """Proveedor de storage falso para tests."""
    name = "fake_storage"
    def list_files(self, *a, **kw): return []
    def move_file(self, *a, **kw): return True
    def delete_file(self, *a, **kw): return True
    def find_duplicates(self, *a, **kw): return []
    def get_or_create_folder(self, *a, **kw): return "id"
    def create_folder(self, *a, **kw): return "id"


class _FakeAuthProvider(AuthProvider):
    """Proveedor de auth falso para tests."""
    name = "fake_auth"
    def get_auth_url(self): return "https://fake.auth/login"
    def exchange_code(self, code): return AuthCredentials(provider="fake", access_token="tok")
    def refresh_credentials(self, creds): return creds
    def get_scopes(self): return ["fake.scope"]


class TestProviderRegistry:
    """Tests para el ProviderRegistry."""

    def _fresh_registry(self) -> ProviderRegistry:
        """Crea un registry limpio para cada test."""
        return ProviderRegistry()

    def test_register_and_get_email(self) -> None:
        """Registrar un proveedor de email y obtenerlo."""
        reg = self._fresh_registry()
        provider = _FakeEmailProvider()
        reg.register_email("fake", provider)
        assert reg.get_email() is provider
        assert reg.get_email("fake") is provider

    def test_register_and_get_storage(self) -> None:
        """Registrar un proveedor de storage y obtenerlo."""
        reg = self._fresh_registry()
        provider = _FakeStorageProvider()
        reg.register_storage("fake", provider)
        assert reg.get_storage() is provider

    def test_register_and_get_auth(self) -> None:
        """Registrar un proveedor de auth y obtenerlo."""
        reg = self._fresh_registry()
        provider = _FakeAuthProvider()
        reg.register_auth("fake", provider)
        assert reg.get_auth() is provider

    def test_first_registered_is_active_by_default(self) -> None:
        """El primer proveedor registrado se convierte en activo."""
        reg = self._fresh_registry()
        p1 = _FakeEmailProvider()
        p2 = _FakeEmailProvider()
        reg.register_email("first", p1)
        reg.register_email("second", p2)
        assert reg.get_email() is p1

    def test_switch_active_provider(self) -> None:
        """Se puede cambiar el proveedor activo."""
        reg = self._fresh_registry()
        p1 = _FakeEmailProvider()
        p2 = _FakeEmailProvider()
        reg.register_email("first", p1)
        reg.register_email("second", p2)
        reg.set_active_email("second")
        assert reg.get_email() is p2

    def test_switch_to_unknown_raises(self) -> None:
        """Cambiar a un proveedor no registrado lanza ValueError."""
        reg = self._fresh_registry()
        reg.register_email("fake", _FakeEmailProvider())
        with pytest.raises(ValueError, match="no registrado"):
            reg.set_active_email("nonexistent")

    def test_get_unknown_provider_raises(self) -> None:
        """Obtener un proveedor no registrado lanza ValueError."""
        reg = self._fresh_registry()
        with pytest.raises(ValueError, match="no disponible"):
            reg.get_email("nonexistent")

    def test_list_providers(self) -> None:
        """list_providers retorna la estructura correcta."""
        reg = self._fresh_registry()
        reg.register_email("gmail", _FakeEmailProvider())
        reg.register_email("outlook", _FakeEmailProvider())
        reg.register_storage("drive", _FakeStorageProvider())
        reg.register_auth("google", _FakeAuthProvider())

        info = reg.list_providers()
        assert info["email"]["active"] == "gmail"
        assert set(info["email"]["available"]) == {"gmail", "outlook"}
        assert info["storage"]["active"] == "drive"
        assert info["auth"]["active"] == "google"


# ─── Adaptadores Google ────────────────────────────────


class TestGmailProvider:
    """Tests para el adaptador GmailProvider."""

    @patch("app.providers.google.gmail.gs.list_emails")
    def test_list_emails_delegates(self, mock_list: MagicMock) -> None:
        """list_emails delega al gmail_service.list_emails."""
        from app.providers.google.gmail import GmailProvider
        mock_list.return_value = {"emails": [], "nextPageToken": None, "totalEstimate": 0}
        provider = GmailProvider()
        creds = AuthCredentials(provider="google", access_token="tok", raw=MagicMock())
        result = provider.list_emails(creds, query="test", max_results=5)
        mock_list.assert_called_once()
        assert result["emails"] == []

    @patch("app.providers.google.gmail.gs.get_email_content")
    def test_get_email_returns_email_message(self, mock_get: MagicMock) -> None:
        """get_email retorna un EmailMessage con los campos mapeados."""
        from app.providers.google.gmail import GmailProvider
        mock_get.return_value = {
            "id": "msg1", "subject": "Hola", "from": "a@b.com",
            "to": "c@d.com", "date": "2025-01-01", "body": "texto",
            "labels": ["INBOX"],
        }
        provider = GmailProvider()
        creds = AuthCredentials(provider="google", access_token="tok", raw=MagicMock())
        msg = provider.get_email(creds, "msg1")
        assert isinstance(msg, EmailMessage)
        assert msg.id == "msg1"
        assert msg.subject == "Hola"
        assert msg.sender == "a@b.com"

    @patch("app.providers.google.gmail.gs.archive_email")
    def test_archive_email_delegates(self, mock_archive: MagicMock) -> None:
        """archive_email delega al gmail_service."""
        from app.providers.google.gmail import GmailProvider
        provider = GmailProvider()
        creds = AuthCredentials(provider="google", access_token="tok", raw=MagicMock())
        result = provider.archive_email(creds, "msg1")
        assert result is True
        mock_archive.assert_called_once()

    @patch("app.providers.google.gmail.gs.delete_email")
    def test_delete_email_delegates(self, mock_delete: MagicMock) -> None:
        """delete_email delega al gmail_service."""
        from app.providers.google.gmail import GmailProvider
        provider = GmailProvider()
        creds = AuthCredentials(provider="google", access_token="tok", raw=MagicMock())
        result = provider.delete_email(creds, "msg1")
        assert result is True
        mock_delete.assert_called_once()


class TestGoogleDriveProvider:
    """Tests para el adaptador GoogleDriveProvider."""

    @patch("app.providers.google.drive.ds.list_files")
    def test_list_files_returns_storage_files(self, mock_list: MagicMock) -> None:
        """list_files retorna lista de StorageFile."""
        from app.providers.google.drive import GoogleDriveProvider
        mock_list.return_value = [
            {"id": "f1", "name": "doc.pdf", "mimeType": "application/pdf",
             "size": "1024", "parents": ["root"], "createdTime": "", "modifiedTime": ""},
        ]
        provider = GoogleDriveProvider()
        creds = AuthCredentials(provider="google", access_token="tok", raw=MagicMock())
        files = provider.list_files(creds)
        assert len(files) == 1
        assert isinstance(files[0], StorageFile)
        assert files[0].name == "doc.pdf"
        assert files[0].is_folder is False

    @patch("app.providers.google.drive.ds.list_files")
    def test_list_files_detects_folders(self, mock_list: MagicMock) -> None:
        """list_files marca carpetas con is_folder=True."""
        from app.providers.google.drive import GoogleDriveProvider
        mock_list.return_value = [
            {"id": "f2", "name": "Docs", "mimeType": "application/vnd.google-apps.folder",
             "parents": ["root"], "createdTime": "", "modifiedTime": ""},
        ]
        provider = GoogleDriveProvider()
        creds = AuthCredentials(provider="google", access_token="tok", raw=MagicMock())
        files = provider.list_files(creds)
        assert files[0].is_folder is True

    @patch("app.providers.google.drive.ds.move_file")
    def test_move_file_delegates(self, mock_move: MagicMock) -> None:
        """move_file delega al drive_service."""
        from app.providers.google.drive import GoogleDriveProvider
        provider = GoogleDriveProvider()
        creds = AuthCredentials(provider="google", access_token="tok", raw=MagicMock())
        result = provider.move_file(creds, "f1", "folder1")
        assert result is True
        mock_move.assert_called_once()

    @patch("app.providers.google.drive.ds.find_duplicates")
    def test_find_duplicates_formats_output(self, mock_dupes: MagicMock) -> None:
        """find_duplicates formatea la salida como lista de dicts."""
        from app.providers.google.drive import GoogleDriveProvider
        mock_dupes.return_value = {
            "doc.pdf": [{"id": "f1"}, {"id": "f2"}],
        }
        provider = GoogleDriveProvider()
        creds = AuthCredentials(provider="google", access_token="tok", raw=MagicMock())
        result = provider.find_duplicates(creds)
        assert len(result) == 1
        assert result[0]["name"] == "doc.pdf"
        assert len(result[0]["files"]) == 2


# ─── Endpoints /providers ──────────────────────────────


class TestProviderEndpoints:
    """Tests para los endpoints de proveedores en la API.

    Usa un único TestClient como context manager con el scheduler mockeado
    para evitar conflictos de event loop y job IDs duplicados.
    """

    @pytest.fixture(autouse=True)
    def _client(self):
        """Crea un TestClient con scheduler mockeado para todos los tests."""
        from fastapi.testclient import TestClient
        from app.main import app
        with patch("app.main.scheduler") as mock_sched:
            mock_sched.start = MagicMock()
            mock_sched.shutdown = MagicMock()
            mock_sched.add_job = MagicMock()
            with TestClient(app) as client:
                self.client = client
                yield

    def test_list_providers_endpoint(self) -> None:
        """GET /providers retorna los proveedores registrados."""
        resp = self.client.get("/providers")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "email" in data["data"]
        assert "storage" in data["data"]
        assert "auth" in data["data"]
        # Google debe estar registrado por el startup
        assert "gmail" in data["data"]["email"]["available"]
        assert "google_drive" in data["data"]["storage"]["available"]

    def test_switch_provider_unknown_returns_400(self) -> None:
        """POST /providers/switch con proveedor desconocido retorna 400."""
        resp = self.client.post("/providers/switch", json={"email": "yahoo"})
        assert resp.status_code == 400

    def test_switch_provider_no_changes(self) -> None:
        """POST /providers/switch sin campos retorna sin cambios."""
        resp = self.client.post("/providers/switch", json={})
        assert resp.status_code == 200
        assert "Sin cambios" in resp.json()["message"]

    def test_root_includes_providers(self) -> None:
        """GET / incluye info de proveedores."""
        resp = self.client.get("/")
        data = resp.json()
        assert "service_providers" in data
        assert "providers" in data
