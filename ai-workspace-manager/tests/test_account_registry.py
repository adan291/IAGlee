"""Tests para AccountRegistry — evolución de ProviderRegistry con soporte multi-proveedor.

Verifica:
- Compatibilidad hacia atrás con ProviderRegistry
- get_connected_email_providers() retorna solo proveedores conectados
- get_connected_storage_providers() retorna solo proveedores conectados
- is_connected() consulta ConnectionManager.get_status()
- Integración con ConnectionManager
"""
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client-id")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("AI_PROVIDER", "ollama")

from app.providers import AccountRegistry, ProviderRegistry, registry
from app.providers.base import (
    AuthCredentials,
    EmailMessage,
    EmailProvider,
    StorageFile,
    StorageProvider,
    AuthProvider,
)
from app.providers.connection_manager import ConnectionManager, ConnectionState


# ─── Fake Providers ────────────────────────────────────


class _FakeEmailProvider(EmailProvider):
    """Proveedor de email falso para tests."""

    name = "fake_email"

    def list_emails(self, *a, **kw):
        return {}

    def get_email(self, *a, **kw):
        return EmailMessage(id="1", subject="", sender="", to=[], date="", body="")

    def apply_label(self, *a, **kw):
        return True

    def archive_email(self, *a, **kw):
        return True

    def delete_email(self, *a, **kw):
        return True

    def get_or_create_label(self, *a, **kw):
        return "id"

    def list_labels(self, *a, **kw):
        return []


class _FakeStorageProvider(StorageProvider):
    """Proveedor de storage falso para tests."""

    name = "fake_storage"

    def list_files(self, *a, **kw):
        return []

    def move_file(self, *a, **kw):
        return True

    def delete_file(self, *a, **kw):
        return True

    def find_duplicates(self, *a, **kw):
        return []

    def get_or_create_folder(self, *a, **kw):
        return "id"

    def create_folder(self, *a, **kw):
        return "id"


class _FakeAuthProvider(AuthProvider):
    """Proveedor de auth falso para tests."""

    name = "fake_auth"

    def get_auth_url(self):
        return "https://fake.auth/login"

    def exchange_code(self, code):
        return AuthCredentials(provider="fake", access_token="tok")

    def refresh_credentials(self, creds):
        return creds

    def get_scopes(self):
        return ["fake.scope"]


# ─── Tests ─────────────────────────────────────────────


class TestAccountRegistryInheritance:
    """Verifica que AccountRegistry hereda correctamente de ProviderRegistry."""

    def test_is_subclass_of_provider_registry(self) -> None:
        """AccountRegistry es subclase de ProviderRegistry."""
        assert issubclass(AccountRegistry, ProviderRegistry)

    def test_global_registry_is_account_registry(self) -> None:
        """La instancia global registry es un AccountRegistry."""
        assert isinstance(registry, AccountRegistry)

    def test_global_registry_is_also_provider_registry(self) -> None:
        """La instancia global registry sigue siendo compatible con ProviderRegistry."""
        assert isinstance(registry, ProviderRegistry)


class TestAccountRegistryBackwardCompatibility:
    """Verifica que todos los métodos de ProviderRegistry siguen funcionando."""

    def _fresh_registry(self) -> AccountRegistry:
        """Crea un AccountRegistry limpio con ConnectionManager mockeado."""
        cm = MagicMock(spec=ConnectionManager)
        return AccountRegistry(connection_manager=cm)

    def test_register_and_get_email(self) -> None:
        """Registrar y obtener proveedor de email funciona igual."""
        reg = self._fresh_registry()
        provider = _FakeEmailProvider()
        reg.register_email("fake", provider)
        assert reg.get_email() is provider
        assert reg.get_email("fake") is provider

    def test_register_and_get_storage(self) -> None:
        """Registrar y obtener proveedor de storage funciona igual."""
        reg = self._fresh_registry()
        provider = _FakeStorageProvider()
        reg.register_storage("fake", provider)
        assert reg.get_storage() is provider

    def test_register_and_get_auth(self) -> None:
        """Registrar y obtener proveedor de auth funciona igual."""
        reg = self._fresh_registry()
        provider = _FakeAuthProvider()
        reg.register_auth("fake", provider)
        assert reg.get_auth() is provider

    def test_set_active_email(self) -> None:
        """set_active_email funciona correctamente."""
        reg = self._fresh_registry()
        p1 = _FakeEmailProvider()
        p2 = _FakeEmailProvider()
        reg.register_email("first", p1)
        reg.register_email("second", p2)
        reg.set_active_email("second")
        assert reg.get_email() is p2

    def test_set_active_storage(self) -> None:
        """set_active_storage funciona correctamente."""
        reg = self._fresh_registry()
        p1 = _FakeStorageProvider()
        p2 = _FakeStorageProvider()
        reg.register_storage("first", p1)
        reg.register_storage("second", p2)
        reg.set_active_storage("second")
        assert reg.get_storage() is p2

    def test_set_active_auth(self) -> None:
        """set_active_auth funciona correctamente."""
        reg = self._fresh_registry()
        p1 = _FakeAuthProvider()
        p2 = _FakeAuthProvider()
        reg.register_auth("first", p1)
        reg.register_auth("second", p2)
        reg.set_active_auth("second")
        assert reg.get_auth() is p2

    def test_list_providers(self) -> None:
        """list_providers retorna la estructura correcta."""
        reg = self._fresh_registry()
        reg.register_email("gmail", _FakeEmailProvider())
        reg.register_storage("drive", _FakeStorageProvider())
        reg.register_auth("google", _FakeAuthProvider())

        info = reg.list_providers()
        assert info["email"]["active"] == "gmail"
        assert "gmail" in info["email"]["available"]
        assert info["storage"]["active"] == "drive"
        assert info["auth"]["active"] == "google"

    def test_switch_to_unknown_raises(self) -> None:
        """Cambiar a un proveedor no registrado lanza ValueError."""
        reg = self._fresh_registry()
        reg.register_email("fake", _FakeEmailProvider())
        with pytest.raises(ValueError, match="no registrado"):
            reg.set_active_email("nonexistent")


class TestIsConnected:
    """Tests para AccountRegistry.is_connected()."""

    def test_returns_true_when_provider_connected(self) -> None:
        """is_connected retorna True cuando ConnectionManager reporta connected=True."""
        cm = MagicMock(spec=ConnectionManager)
        cm.get_status.return_value = ConnectionState(
            provider_id="google", connected=True
        )
        reg = AccountRegistry(connection_manager=cm)

        assert reg.is_connected("google") is True
        cm.get_status.assert_called_once_with("google")

    def test_returns_false_when_provider_disconnected(self) -> None:
        """is_connected retorna False cuando ConnectionManager reporta connected=False."""
        cm = MagicMock(spec=ConnectionManager)
        cm.get_status.return_value = ConnectionState(
            provider_id="microsoft", connected=False
        )
        reg = AccountRegistry(connection_manager=cm)

        assert reg.is_connected("microsoft") is False
        cm.get_status.assert_called_once_with("microsoft")

    def test_returns_false_for_unknown_provider(self) -> None:
        """is_connected retorna False para un proveedor sin token."""
        cm = MagicMock(spec=ConnectionManager)
        cm.get_status.return_value = ConnectionState(
            provider_id="unknown", connected=False
        )
        reg = AccountRegistry(connection_manager=cm)

        assert reg.is_connected("unknown") is False


class TestGetConnectedEmailProviders:
    """Tests para AccountRegistry.get_connected_email_providers()."""

    def test_returns_only_connected_providers(self) -> None:
        """Retorna solo los proveedores de email que están conectados."""
        cm = MagicMock(spec=ConnectionManager)
        cm.get_status.side_effect = lambda pid: ConnectionState(
            provider_id=pid, connected=(pid == "google")
        )

        reg = AccountRegistry(connection_manager=cm)
        gmail = _FakeEmailProvider()
        outlook = _FakeEmailProvider()
        reg.register_email("google", gmail)
        reg.register_email("microsoft", outlook)

        connected = reg.get_connected_email_providers()

        assert len(connected) == 1
        assert connected[0] == ("google", gmail)

    def test_returns_all_when_all_connected(self) -> None:
        """Retorna todos los proveedores cuando todos están conectados."""
        cm = MagicMock(spec=ConnectionManager)
        cm.get_status.return_value = ConnectionState(
            provider_id="any", connected=True
        )

        reg = AccountRegistry(connection_manager=cm)
        gmail = _FakeEmailProvider()
        outlook = _FakeEmailProvider()
        reg.register_email("google", gmail)
        reg.register_email("microsoft", outlook)

        connected = reg.get_connected_email_providers()

        assert len(connected) == 2
        provider_ids = [pid for pid, _ in connected]
        assert "google" in provider_ids
        assert "microsoft" in provider_ids

    def test_returns_empty_when_none_connected(self) -> None:
        """Retorna lista vacía cuando ningún proveedor está conectado."""
        cm = MagicMock(spec=ConnectionManager)
        cm.get_status.return_value = ConnectionState(
            provider_id="any", connected=False
        )

        reg = AccountRegistry(connection_manager=cm)
        reg.register_email("google", _FakeEmailProvider())
        reg.register_email("microsoft", _FakeEmailProvider())

        connected = reg.get_connected_email_providers()

        assert connected == []

    def test_returns_empty_when_no_providers_registered(self) -> None:
        """Retorna lista vacía cuando no hay proveedores registrados."""
        cm = MagicMock(spec=ConnectionManager)
        reg = AccountRegistry(connection_manager=cm)

        connected = reg.get_connected_email_providers()

        assert connected == []


class TestGetConnectedStorageProviders:
    """Tests para AccountRegistry.get_connected_storage_providers()."""

    def test_returns_only_connected_providers(self) -> None:
        """Retorna solo los proveedores de storage que están conectados."""
        cm = MagicMock(spec=ConnectionManager)
        cm.get_status.side_effect = lambda pid: ConnectionState(
            provider_id=pid, connected=(pid == "microsoft")
        )

        reg = AccountRegistry(connection_manager=cm)
        drive = _FakeStorageProvider()
        onedrive = _FakeStorageProvider()
        reg.register_storage("google", drive)
        reg.register_storage("microsoft", onedrive)

        connected = reg.get_connected_storage_providers()

        assert len(connected) == 1
        assert connected[0] == ("microsoft", onedrive)

    def test_returns_all_when_all_connected(self) -> None:
        """Retorna todos los proveedores cuando todos están conectados."""
        cm = MagicMock(spec=ConnectionManager)
        cm.get_status.return_value = ConnectionState(
            provider_id="any", connected=True
        )

        reg = AccountRegistry(connection_manager=cm)
        drive = _FakeStorageProvider()
        onedrive = _FakeStorageProvider()
        reg.register_storage("google", drive)
        reg.register_storage("microsoft", onedrive)

        connected = reg.get_connected_storage_providers()

        assert len(connected) == 2
        provider_ids = [pid for pid, _ in connected]
        assert "google" in provider_ids
        assert "microsoft" in provider_ids

    def test_returns_empty_when_none_connected(self) -> None:
        """Retorna lista vacía cuando ningún proveedor está conectado."""
        cm = MagicMock(spec=ConnectionManager)
        cm.get_status.return_value = ConnectionState(
            provider_id="any", connected=False
        )

        reg = AccountRegistry(connection_manager=cm)
        reg.register_storage("google", _FakeStorageProvider())

        connected = reg.get_connected_storage_providers()

        assert connected == []


class TestConnectionManagerIntegration:
    """Tests de integración con ConnectionManager real (usando DB temporal)."""

    @pytest.fixture
    def temp_db(self, tmp_path: Path) -> Path:
        """Crea una base de datos temporal para tests."""
        from app.cache import init_db

        db_path = tmp_path / "test_cache.db"
        with patch("app.cache.DB_PATH", db_path):
            init_db()
        return db_path

    def test_is_connected_with_real_connection_manager(self, temp_db: Path) -> None:
        """is_connected funciona con un ConnectionManager real y DB."""
        from app.cache import save_token

        with patch("app.cache.DB_PATH", temp_db):
            cm = ConnectionManager()
            reg = AccountRegistry(connection_manager=cm)
            reg.register_email("google", _FakeEmailProvider())

            # Sin token, no está conectado
            assert reg.is_connected("google") is False

            # Con token, está conectado
            save_token("google", {"token": "tok", "provider": "google"})
            assert reg.is_connected("google") is True

    def test_get_connected_email_providers_with_real_cm(self, temp_db: Path) -> None:
        """get_connected_email_providers funciona con ConnectionManager real."""
        from app.cache import save_token

        with patch("app.cache.DB_PATH", temp_db):
            cm = ConnectionManager()
            reg = AccountRegistry(connection_manager=cm)
            gmail = _FakeEmailProvider()
            outlook = _FakeEmailProvider()
            reg.register_email("google", gmail)
            reg.register_email("microsoft", outlook)

            # Solo google conectado
            save_token("google", {"token": "g_tok", "provider": "google"})

            connected = reg.get_connected_email_providers()
            assert len(connected) == 1
            assert connected[0] == ("google", gmail)

            # Ahora ambos conectados
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})

            connected = reg.get_connected_email_providers()
            assert len(connected) == 2


class TestConnectionManagerLazyInit:
    """Tests para la inicialización lazy del ConnectionManager."""

    def test_creates_connection_manager_on_first_access(self) -> None:
        """Crea un ConnectionManager si no se inyectó uno."""
        reg = AccountRegistry(connection_manager=None)

        # Acceder al connection_manager debería crear uno
        cm = reg.connection_manager
        assert cm is not None
        assert isinstance(cm, ConnectionManager)

    def test_uses_injected_connection_manager(self) -> None:
        """Usa el ConnectionManager inyectado en el constructor."""
        cm = MagicMock(spec=ConnectionManager)
        reg = AccountRegistry(connection_manager=cm)

        assert reg.connection_manager is cm

    def test_connection_manager_setter(self) -> None:
        """Permite inyectar un ConnectionManager después de la construcción."""
        reg = AccountRegistry()
        cm = MagicMock(spec=ConnectionManager)
        reg.connection_manager = cm

        assert reg.connection_manager is cm
