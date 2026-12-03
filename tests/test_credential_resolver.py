"""Tests para CredentialResolver."""
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from app.cache import init_db, save_token, update_connection_state
from app.providers.base import AuthCredentials
from app.providers.credential_resolver import (
    CredentialResolver,
    ResolvedCredentials,
    _build_auth_credentials,
    PROVIDER_TYPE_MAP,
)
from app.providers.exceptions import ProviderNotConnectedError, TokenRefreshError


@pytest.fixture
def temp_db(tmp_path: Path) -> Path:
    """Crea una base de datos temporal para tests."""
    db_path = tmp_path / "test_cache.db"
    with patch("app.cache.DB_PATH", db_path):
        init_db()
    return db_path


@pytest.fixture
def resolver() -> CredentialResolver:
    """Instancia de CredentialResolver para tests."""
    return CredentialResolver()


class TestBuildAuthCredentials:
    """Tests para _build_auth_credentials helper."""

    def test_builds_credentials_from_token_data(self) -> None:
        """Verifica que construye AuthCredentials correctamente."""
        token_data = {
            "provider": "google",
            "access_token": "access_123",
            "refresh_token": "refresh_456",
            "token_uri": "https://oauth2.googleapis.com/token",
            "client_id": "client_id_789",
            "client_secret": "secret_abc",
            "scopes": ["email", "drive"],
        }
        creds = _build_auth_credentials("google", token_data)

        assert isinstance(creds, AuthCredentials)
        assert creds.provider == "google"
        assert creds.access_token == "access_123"
        assert creds.refresh_token == "refresh_456"
        assert creds.token_uri == "https://oauth2.googleapis.com/token"
        assert creds.client_id == "client_id_789"
        assert creds.client_secret == "secret_abc"
        assert creds.scopes == ["email", "drive"]

    def test_uses_token_field_as_fallback(self) -> None:
        """Verifica que usa 'token' si 'access_token' no está presente."""
        token_data = {"token": "tok_from_token_field", "provider": "google"}
        creds = _build_auth_credentials("google", token_data)
        assert creds.access_token == "tok_from_token_field"

    def test_defaults_for_missing_fields(self) -> None:
        """Verifica valores por defecto cuando faltan campos."""
        token_data = {"access_token": "tok", "provider": "google"}
        creds = _build_auth_credentials("google", token_data)
        assert creds.refresh_token == ""
        assert creds.token_uri == ""
        assert creds.client_id == ""
        assert creds.client_secret == ""
        assert creds.scopes == []


class TestResolve:
    """Tests para CredentialResolver.resolve()."""

    def test_resolves_connected_provider(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Verifica que resuelve credenciales de un proveedor conectado."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {
                "token": "access_123",
                "refresh_token": "refresh_456",
                "token_uri": "https://oauth2.googleapis.com/token",
                "client_id": "cid",
                "client_secret": "csec",
                "scopes": ["email"],
                "provider": "google",
            })

            result = resolver.resolve("google")

            assert isinstance(result, ResolvedCredentials)
            assert result.provider_id == "google"
            assert result.credentials.access_token == "access_123"
            assert result.credentials.refresh_token == "refresh_456"
            assert result.is_expired is False

    def test_raises_when_no_token(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Verifica que lanza ProviderNotConnectedError si no hay token."""
        with patch("app.cache.DB_PATH", temp_db):
            with pytest.raises(ProviderNotConnectedError) as exc_info:
                resolver.resolve("nonexistent")
            assert exc_info.value.provider_id == "nonexistent"

    def test_raises_when_disconnected(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Verifica que lanza ProviderNotConnectedError si el proveedor está desconectado."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "tok", "provider": "google"})
            update_connection_state("google", connected=False)

            with pytest.raises(ProviderNotConnectedError) as exc_info:
                resolver.resolve("google")
            assert exc_info.value.provider_id == "google"


class TestResolveAll:
    """Tests para CredentialResolver.resolve_all()."""

    def test_resolves_all_email_providers(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Verifica que resuelve credenciales de todos los proveedores de email."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})

            results = resolver.resolve_all("email")

            assert len(results) == 2
            provider_ids = {r.provider_id for r in results}
            assert provider_ids == {"google", "microsoft"}

    def test_skips_disconnected_provider(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Un proveedor desconectado se omite; se devuelven solo los conectados."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})
            update_connection_state("microsoft", connected=False)

            results = resolver.resolve_all("email")
            assert [r.provider_id for r in results] == ["google"]

    def test_skips_provider_without_token(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Un proveedor sin token se omite."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})

            results = resolver.resolve_all("email")
            assert [r.provider_id for r in results] == ["google"]

    def test_raises_when_none_connected(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Si ningún proveedor del tipo está conectado, lanza ProviderNotConnectedError."""
        with patch("app.cache.DB_PATH", temp_db):
            with pytest.raises(ProviderNotConnectedError):
                resolver.resolve_all("email")

    def test_raises_for_unknown_type(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Un tipo desconocido no tiene proveedores y lanza ProviderNotConnectedError."""
        with patch("app.cache.DB_PATH", temp_db):
            with pytest.raises(ProviderNotConnectedError):
                resolver.resolve_all("unknown_type")

    def test_resolves_storage_providers(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Verifica que resuelve credenciales de todos los proveedores de storage."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})

            results = resolver.resolve_all("storage")

            assert len(results) == 2
            provider_ids = {r.provider_id for r in results}
            assert provider_ids == {"google", "microsoft"}


class TestRefreshIfExpired:
    """Tests para CredentialResolver.refresh_if_expired()."""

    def test_raises_when_no_token(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Verifica que lanza ProviderNotConnectedError si no hay token."""
        with patch("app.cache.DB_PATH", temp_db):
            with pytest.raises(ProviderNotConnectedError):
                resolver.refresh_if_expired("nonexistent")

    def test_refreshes_token_successfully(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Verifica que refresca el token exitosamente."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {
                "token": "old_token",
                "refresh_token": "refresh_tok",
                "token_uri": "https://oauth2.googleapis.com/token",
                "client_id": "cid",
                "client_secret": "csec",
                "scopes": ["email"],
                "provider": "google",
            })

            refreshed_creds = AuthCredentials(
                provider="google",
                access_token="new_access_token",
                refresh_token="new_refresh_token",
                token_uri="https://oauth2.googleapis.com/token",
                client_id="cid",
                client_secret="csec",
                scopes=["email"],
            )

            mock_auth_provider = MagicMock()
            mock_auth_provider.refresh_credentials.return_value = refreshed_creds

            mock_registry = MagicMock()
            mock_registry.get_auth.return_value = mock_auth_provider

            with patch("app.providers.registry", mock_registry):
                result = resolver.refresh_if_expired("google")

            assert result.provider_id == "google"
            assert result.credentials.access_token == "new_access_token"
            assert result.is_expired is False

    def test_marks_disconnected_on_refresh_failure(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Verifica que marca como desconectado si el refresh falla."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {
                "token": "old_token",
                "refresh_token": "refresh_tok",
                "provider": "google",
            })

            mock_auth_provider = MagicMock()
            mock_auth_provider.refresh_credentials.side_effect = RuntimeError("Token revoked")

            mock_registry = MagicMock()
            mock_registry.get_auth.return_value = mock_auth_provider

            with patch("app.providers.registry", mock_registry):
                with pytest.raises(TokenRefreshError) as exc_info:
                    resolver.refresh_if_expired("google")

            assert exc_info.value.provider_id == "google"
            assert "Token revoked" in exc_info.value.reason

            # Verificar que se marcó como desconectado
            from app.cache import load_token
            token = load_token("google")
            assert token is not None
            assert token["connected"] is False

    def test_refresh_does_not_affect_other_providers(self, temp_db: Path, resolver: CredentialResolver) -> None:
        """Verifica que un refresh fallido no afecta otros proveedores."""
        with patch("app.cache.DB_PATH", temp_db):
            save_token("google", {"token": "g_tok", "provider": "google"})
            save_token("microsoft", {"token": "ms_tok", "provider": "microsoft"})

            mock_auth_provider = MagicMock()
            mock_auth_provider.refresh_credentials.side_effect = RuntimeError("Failed")

            mock_registry = MagicMock()
            mock_registry.get_auth.return_value = mock_auth_provider

            with patch("app.providers.registry", mock_registry):
                with pytest.raises(TokenRefreshError):
                    resolver.refresh_if_expired("google")

            # Microsoft no debe verse afectado
            from app.cache import load_token
            ms_token = load_token("microsoft")
            assert ms_token is not None
            assert ms_token["connected"] is True
