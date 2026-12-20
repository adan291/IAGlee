"""Tests para ConnectionManager — gestión del ciclo de vida de conexiones."""
from pathlib import Path
from unittest.mock import patch

import pytest

from app.cache import init_db, load_token, save_token, update_connection_state
from app.providers.connection_manager import (
    ConnectionManager,
    ConnectionState,
    REGISTERED_PROVIDERS,
)


@pytest.fixture
def temp_db(tmp_path: Path) -> Path:
    """Crea una base de datos temporal para tests."""
    db_path = tmp_path / "test_cache.db"
    with patch("app.cache.DB_PATH", db_path):
        init_db()
    return db_path


@pytest.fixture
def cm() -> ConnectionManager:
    """Instancia de ConnectionManager para tests."""
    return ConnectionManager()


class TestConnectionState:
    """Tests para el dataclass ConnectionState."""

    def test_creates_with_required_fields(self) -> None:
        """Verifica creación con campos obligatorios."""
        state = ConnectionState(provider_id="google", connected=True)
        assert state.provider_id == "google"
        assert state.connected is True
        assert state.last_verified is None
        assert state.requires_reauth is False
        assert state.error is None

    def test_creates_with_all_fields(self) -> None:
        """Verifica creación con todos los campos."""
        from datetime import datetime

        now = datetime.now()
        state = ConnectionState(
            provider_id="microsoft",
            connected=False,
            last_verified=now,
            requires_reauth=True,
            error="Token expired",
        )
        assert state.provider_id == "microsoft"
        assert state.connected is False
        assert state.last_verified == now
        assert state.requires_reauth is True
        assert state.error == "Token expired"


class TestConnect:
    """Tests para ConnectionManager.connect()."""

    def test_connects_provider_successfully(self, temp_db: Path, cm: ConnectionManager) -> None:
        """Verifica que connect() almacena credenciales y retorna estado conectado."""
        with patch("app.cache.DB_PATH", temp_db), \
             patch("app.providers.connection_manager.save_token") as mock_save, \
             patch("app.providers.connection_manager.load_token"):
            mock_save.return_value = None
            token_data = {"token": "abc123", "refresh_token": "ref", "provider": "google"}
            state = cm.connect("google", token_data)

            assert state.connected is True
            assert state.provider_id == "google"
            assert state.error is None
            assert state.last_verified is not None
            mock_save.assert_called_once_with("google", token_data)

    def test_connect_preserves_other_providers(self, temp_db: Path, cm: ConnectionManager) -> None:
        """Verifica que conectar un proveedor no afecta a otros."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            cm.connect("microsoft", {"token": "ms_tok", "provider": "microsoft"})

            google_token = load_token("google")
            assert google_token is not None
            assert google_token["token"] == "g_tok"

    def test_connect_failure_does_not_modify_existing_tokens(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que un fallo en connect() no modifica tokens existentes."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})

            # Simular fallo en save_token
            with patch(
                "app.providers.connection_manager.save_token",
                side_effect=Exception("DB error"),
            ):
                state = cm.connect("microsoft", {"token": "ms_tok", "provider": "microsoft"})

            assert state.connected is False
            assert state.error is not None
            assert "DB error" in state.error

            # Google no fue afectado
            google_token = load_token("google")
            assert google_token is not None
            assert google_token["token"] == "g_tok"

    def test_connect_returns_error_state_on_failure(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que connect() retorna estado con error en caso de fallo."""
        with patch("app.cache.DB_PATH", temp_db):
            with patch(
                "app.providers.connection_manager.save_token",
                side_effect=RuntimeError("Connection refused"),
            ):
                state = cm.connect("google", {"token": "tok"})

            assert state.connected is False
            assert state.provider_id == "google"
            assert "Connection refused" in state.error


class TestDisconnect:
    """Tests para ConnectionManager.disconnect()."""

    def test_disconnects_existing_provider(self, temp_db: Path, cm: ConnectionManager) -> None:
        """Verifica que disconnect() elimina el token del proveedor."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            result = cm.disconnect("google")

            assert result is True
            assert load_token("google") is None

    def test_disconnect_returns_false_for_nonexistent(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que disconnect() retorna False si no existe el proveedor."""
        with patch("app.cache.DB_PATH", temp_db):
            result = cm.disconnect("nonexistent")
            assert result is False

    def test_disconnect_does_not_affect_other_providers(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que disconnect() no afecta a otros proveedores."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})

            cm.disconnect("google")

            ms_token = load_token("microsoft")
            assert ms_token is not None
            assert ms_token["token"] == "ms_tok"


class TestGetStatus:
    """Tests para ConnectionManager.get_status()."""

    def test_returns_connected_state_for_active_provider(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que retorna connected=True para proveedor activo."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            status = cm.get_status("google")

            assert status.provider_id == "google"
            assert status.connected is True
            assert status.requires_reauth is False
            assert status.last_verified is not None

    def test_returns_disconnected_state_for_nonexistent_provider(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que retorna connected=False para proveedor sin token."""
        with patch("app.cache.DB_PATH", temp_db):
            status = cm.get_status("microsoft")

            assert status.provider_id == "microsoft"
            assert status.connected is False
            assert status.requires_reauth is False

    def test_returns_requires_reauth_when_disconnected_with_token(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que requires_reauth=True cuando token existe pero connected=False."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            update_connection_state("google", connected=False)

            status = cm.get_status("google")

            assert status.provider_id == "google"
            assert status.connected is False
            assert status.requires_reauth is True


class TestGetAllStatuses:
    """Tests para ConnectionManager.get_all_statuses()."""

    def test_returns_status_for_all_registered_providers(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que retorna estado para todos los proveedores registrados."""
        with patch("app.cache.DB_PATH", temp_db):
            statuses = cm.get_all_statuses()

            assert set(statuses.keys()) == set(REGISTERED_PROVIDERS)
            for provider_id in REGISTERED_PROVIDERS:
                assert isinstance(statuses[provider_id], ConnectionState)

    def test_reflects_mixed_connection_states(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que refleja estados mixtos correctamente."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            # microsoft no tiene token

            statuses = cm.get_all_statuses()

            assert statuses["google"].connected is True
            assert statuses["microsoft"].connected is False


class TestMarkDisconnected:
    """Tests para ConnectionManager.mark_disconnected()."""

    def test_marks_provider_as_disconnected(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que marca el proveedor como desconectado."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            cm.mark_disconnected("google", "Token refresh failed")

            status = cm.get_status("google")
            assert status.connected is False
            assert status.requires_reauth is True

    def test_mark_disconnected_preserves_credentials(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que mark_disconnected no elimina las credenciales."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "my_token", "refresh_token": "my_ref", "provider": "google"})
            cm.mark_disconnected("google", "Refresh failed")

            token = load_token("google")
            assert token is not None
            assert token["token"] == "my_token"
            assert token["refresh_token"] == "my_ref"

    def test_mark_disconnected_does_not_affect_other_providers(
        self, temp_db: Path, cm: ConnectionManager
    ) -> None:
        """Verifica que mark_disconnected no afecta a otros proveedores."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})

            cm.mark_disconnected("google", "Error")

            ms_status = cm.get_status("microsoft")
            assert ms_status.connected is True
