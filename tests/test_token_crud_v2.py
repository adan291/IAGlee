"""Tests para las funciones CRUD de tokens usando tokens_v2."""
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from app.crypto import decrypt

from app.cache import (
    _get_conn,
    delete_token,
    init_db,
    list_connected_providers,
    load_token,
    save_token,
    update_connection_state,
)


@pytest.fixture
def temp_db(tmp_path: Path) -> Path:
    """Crea una base de datos temporal para tests."""
    db_path = tmp_path / "test_cache.db"
    with patch("app.cache.DB_PATH", db_path):
        init_db()
    return db_path


class TestSaveToken:
    """Tests para save_token() con tokens_v2."""

    def test_saves_token_to_tokens_v2(self, temp_db: Path) -> None:
        """Verifica que save_token guarda en tokens_v2."""
        with patch("app.cache.DB_PATH", temp_db):
            token_data = {
                "token": "access_123",
                "refresh_token": "refresh_456",
                "token_uri": "https://oauth2.googleapis.com/token",
                "client_id": "client_id_789",
                "client_secret": "secret_abc",
                "scopes": ["email", "drive"],
                "provider": "google",
            }
            save_token("google", token_data)

            conn = _get_conn()
            try:
                row = conn.execute(
                    "SELECT * FROM tokens_v2 WHERE provider_id = ?", ("google",)
                ).fetchone()
                assert row is not None
                assert decrypt(row["access_token"]) == "access_123"
                assert decrypt(row["refresh_token"]) == "refresh_456"
                assert row["token_uri"] == "https://oauth2.googleapis.com/token"
                assert row["client_id"] == "client_id_789"
                assert decrypt(row["client_secret"]) == "secret_abc"
                assert row["provider_name"] == "google"
                assert row["connected"] == 1
            finally:
                conn.close()

    def test_upsert_replaces_existing_token(self, temp_db: Path) -> None:
        """Verifica que save_token reemplaza tokens existentes (UPSERT)."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "old_token", "provider": "google"})
            save_token("google", {"token": "new_token", "provider": "google"})

            conn = _get_conn()
            try:
                rows = conn.execute(
                    "SELECT * FROM tokens_v2 WHERE provider_id = ?", ("google",)
                ).fetchall()
                assert len(rows) == 1
                assert decrypt(rows[0]["access_token"]) == "new_token"
            finally:
                conn.close()

    def test_saves_multiple_providers_independently(self, temp_db: Path) -> None:
        """Verifica que se pueden guardar tokens de múltiples proveedores."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "google_token", "provider": "google"})
            save_token("microsoft", {"token": "ms_token", "provider": "microsoft"})

            conn = _get_conn()
            try:
                rows = conn.execute("SELECT * FROM tokens_v2").fetchall()
                assert len(rows) == 2
            finally:
                conn.close()

    def test_sets_connected_to_true_on_save(self, temp_db: Path) -> None:
        """Verifica que save_token marca el proveedor como conectado."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            result = load_token("google")
            assert result is not None
            assert result["connected"] is True


class TestLoadToken:
    """Tests para load_token() con tokens_v2."""

    def test_loads_existing_token(self, temp_db: Path) -> None:
        """Verifica que load_token retorna los datos correctos."""
        with patch("app.cache.DB_PATH", temp_db):
            token_data = {
                "token": "access_123",
                "refresh_token": "refresh_456",
                "token_uri": "https://oauth2.googleapis.com/token",
                "client_id": "client_id_789",
                "client_secret": "secret_abc",
                "scopes": ["email", "drive"],
                "provider": "google",
            }
            save_token("google", token_data)
            result = load_token("google")

            assert result is not None
            assert result["token"] == "access_123"
            assert result["access_token"] == "access_123"
            assert result["refresh_token"] == "refresh_456"
            assert result["token_uri"] == "https://oauth2.googleapis.com/token"
            assert result["client_id"] == "client_id_789"
            assert result["client_secret"] == "secret_abc"
            assert result["scopes"] == ["email", "drive"]
            assert result["provider"] == "google"
            assert result["provider_name"] == "google"
            assert result["connected"] is True
            assert result["last_verified"] is not None

    def test_returns_none_for_nonexistent_provider(self, temp_db: Path) -> None:
        """Verifica que load_token retorna None si no existe el proveedor."""
        with patch("app.cache.DB_PATH", temp_db):
            result = load_token("nonexistent")
            assert result is None

    def test_loads_token_without_scopes(self, temp_db: Path) -> None:
        """Verifica que load_token maneja tokens sin scopes."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            result = load_token("google")
            assert result is not None
            assert result["scopes"] is None


class TestDeleteToken:
    """Tests para delete_token() con tokens_v2."""

    def test_deletes_existing_token(self, temp_db: Path) -> None:
        """Verifica que delete_token elimina el token."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            result = delete_token("google")
            assert result is True
            assert load_token("google") is None

    def test_returns_false_for_nonexistent(self, temp_db: Path) -> None:
        """Verifica que delete_token retorna False si no existe."""
        with patch("app.cache.DB_PATH", temp_db):
            result = delete_token("nonexistent")
            assert result is False

    def test_does_not_affect_other_providers(self, temp_db: Path) -> None:
        """Verifica que delete_token no afecta otros proveedores."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})
            delete_token("google")
            assert load_token("microsoft") is not None
            assert load_token("microsoft")["token"] == "ms_tok"


class TestListConnectedProviders:
    """Tests para list_connected_providers() con tokens_v2."""

    def test_returns_empty_when_no_providers(self, temp_db: Path) -> None:
        """Verifica que retorna lista vacía sin proveedores."""
        with patch("app.cache.DB_PATH", temp_db):
            result = list_connected_providers()
            assert result == []

    def test_returns_connected_providers(self, temp_db: Path) -> None:
        """Verifica que retorna solo proveedores conectados."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})
            result = list_connected_providers()
            assert len(result) == 2
            provider_ids = {p["provider_id"] for p in result}
            assert provider_ids == {"google", "microsoft"}

    def test_excludes_disconnected_providers(self, temp_db: Path) -> None:
        """Verifica que no retorna proveedores desconectados."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})
            update_connection_state("microsoft", connected=False)
            result = list_connected_providers()
            assert len(result) == 1
            assert result[0]["provider_id"] == "google"

    def test_returns_provider_name_and_last_verified(self, temp_db: Path) -> None:
        """Verifica que retorna provider_name y last_verified."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "Google"})
            result = list_connected_providers()
            assert len(result) == 1
            assert result[0]["provider_name"] == "Google"
            assert result[0]["last_verified"] is not None


class TestUpdateConnectionState:
    """Tests para update_connection_state()."""

    def test_marks_provider_as_disconnected(self, temp_db: Path) -> None:
        """Verifica que puede marcar un proveedor como desconectado."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            result = update_connection_state("google", connected=False)
            assert result is True
            token = load_token("google")
            assert token is not None
            assert token["connected"] is False

    def test_marks_provider_as_connected(self, temp_db: Path) -> None:
        """Verifica que puede marcar un proveedor como conectado."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            update_connection_state("google", connected=False)
            result = update_connection_state("google", connected=True)
            assert result is True
            token = load_token("google")
            assert token is not None
            assert token["connected"] is True

    def test_updates_last_verified(self, temp_db: Path) -> None:
        """Verifica que actualiza last_verified."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            custom_time = 1700000000.0
            update_connection_state("google", connected=True, last_verified=custom_time)
            token = load_token("google")
            assert token is not None
            assert token["last_verified"] == custom_time

    def test_returns_false_for_nonexistent_provider(self, temp_db: Path) -> None:
        """Verifica que retorna False si el proveedor no existe."""
        with patch("app.cache.DB_PATH", temp_db):
            result = update_connection_state("nonexistent", connected=True)
            assert result is False

    def test_does_not_modify_credentials(self, temp_db: Path) -> None:
        """Verifica que no modifica las credenciales almacenadas."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {
                "token": "access_123",
                "refresh_token": "refresh_456",
                "provider": "google",
            })
            update_connection_state("google", connected=False)
            token = load_token("google")
            assert token is not None
            assert token["token"] == "access_123"
            assert token["refresh_token"] == "refresh_456"
