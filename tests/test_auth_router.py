"""Tests para el router de autenticación multi-proveedor.

Verifica:
- /auth/status retorna estado por proveedor usando ConnectionManager
- /auth/connections retorna conexiones con campos requeridos
- OAuth callbacks usan ConnectionManager.connect()

Requisitos: 7.1, 7.2, 7.3, 7.4, 7.5, 1.2, 1.3
"""
import os
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# Configurar variables de entorno antes de importar módulos de la app
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client-id")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("AI_PROVIDER", "ollama")

from fastapi.testclient import TestClient
from app.main import app
from app.providers.connection_manager import ConnectionState


@pytest.fixture
def client():
    """Cliente de test para la API."""
    return TestClient(app, raise_server_exceptions=False)


class TestAuthStatus:
    """Tests para GET /auth/status."""

    def test_returns_ok_status(self, client: TestClient) -> None:
        """Verifica que retorna status ok con datos de proveedores."""
        mock_statuses = {
            "google": ConnectionState(
                provider_id="google",
                connected=True,
                last_verified=datetime(2024, 1, 15, 10, 30, 0),
                requires_reauth=False,
            ),
            "microsoft": ConnectionState(
                provider_id="microsoft",
                connected=False,
                last_verified=None,
                requires_reauth=False,
            ),
        }
        with patch(
            "app.routers.auth._connection_manager.get_all_statuses",
            return_value=mock_statuses,
        ):
            response = client.get("/auth/status")

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert "data" in body

    def test_returns_per_provider_fields(self, client: TestClient) -> None:
        """Verifica que cada proveedor tiene connected, provider_name, last_verified, requires_reauth."""
        mock_statuses = {
            "google": ConnectionState(
                provider_id="google",
                connected=True,
                last_verified=datetime(2024, 1, 15, 10, 30, 0),
                requires_reauth=False,
            ),
            "microsoft": ConnectionState(
                provider_id="microsoft",
                connected=False,
                last_verified=None,
                requires_reauth=True,
            ),
        }
        with patch(
            "app.routers.auth._connection_manager.get_all_statuses",
            return_value=mock_statuses,
        ):
            response = client.get("/auth/status")

        data = response.json()["data"]

        # Google
        assert data["google"]["connected"] is True
        assert data["google"]["provider_name"] == "google"
        assert data["google"]["last_verified"] == "2024-01-15T10:30:00"
        assert data["google"]["requires_reauth"] is False

        # Microsoft
        assert data["microsoft"]["connected"] is False
        assert data["microsoft"]["provider_name"] == "microsoft"
        assert data["microsoft"]["last_verified"] is None
        assert data["microsoft"]["requires_reauth"] is True

    def test_uses_connection_manager_get_all_statuses(self, client: TestClient) -> None:
        """Verifica que el endpoint usa ConnectionManager.get_all_statuses()."""
        mock_statuses = {
            "google": ConnectionState(provider_id="google", connected=False),
            "microsoft": ConnectionState(provider_id="microsoft", connected=False),
        }
        with patch(
            "app.routers.auth._connection_manager.get_all_statuses",
            return_value=mock_statuses,
        ) as mock_method:
            client.get("/auth/status")
            mock_method.assert_called_once()


class TestAuthConnections:
    """Tests para GET /auth/connections."""

    def test_returns_ok_status_with_connections_list(self, client: TestClient) -> None:
        """Verifica que retorna status ok con lista de conexiones."""
        mock_statuses = {
            "google": ConnectionState(provider_id="google", connected=True),
            "microsoft": ConnectionState(provider_id="microsoft", connected=False),
        }
        with patch(
            "app.routers.auth._connection_manager.get_all_statuses",
            return_value=mock_statuses,
        ):
            response = client.get("/auth/connections")

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert isinstance(body["data"], list)
        assert len(body["data"]) == 2

    def test_connections_include_required_fields(self, client: TestClient) -> None:
        """Verifica que cada conexión incluye los campos requeridos."""
        mock_statuses = {
            "google": ConnectionState(
                provider_id="google",
                connected=True,
                last_verified=datetime(2024, 6, 1, 12, 0, 0),
                requires_reauth=False,
            ),
            "microsoft": ConnectionState(
                provider_id="microsoft",
                connected=False,
                last_verified=None,
                requires_reauth=True,
            ),
        }
        with patch(
            "app.routers.auth._connection_manager.get_all_statuses",
            return_value=mock_statuses,
        ):
            response = client.get("/auth/connections")

        data = response.json()["data"]
        google_conn = next(c for c in data if c["id"] == "google")
        ms_conn = next(c for c in data if c["id"] == "microsoft")

        # Google
        assert google_conn["connected"] is True
        assert google_conn["provider_name"] == "google"
        assert google_conn["last_verified"] == "2024-06-01T12:00:00"
        assert google_conn["requires_reauth"] is False
        assert google_conn["name"] == "Google"
        assert google_conn["login_url"] == "/auth/google/login"

        # Microsoft
        assert ms_conn["connected"] is False
        assert ms_conn["provider_name"] == "microsoft"
        assert ms_conn["last_verified"] is None
        assert ms_conn["requires_reauth"] is True
        assert ms_conn["name"] == "Microsoft"
        assert ms_conn["login_url"] == "/auth/microsoft/login"

    def test_connections_support_simultaneous_providers(self, client: TestClient) -> None:
        """Verifica que soporta múltiples proveedores conectados simultáneamente."""
        mock_statuses = {
            "google": ConnectionState(provider_id="google", connected=True),
            "microsoft": ConnectionState(provider_id="microsoft", connected=True),
        }
        with patch(
            "app.routers.auth._connection_manager.get_all_statuses",
            return_value=mock_statuses,
        ):
            response = client.get("/auth/connections")

        data = response.json()["data"]
        connected_count = sum(1 for c in data if c["connected"])
        assert connected_count == 2


class TestOAuthCallbackUsesConnectionManager:
    """Tests para verificar que los callbacks usan ConnectionManager.connect()."""

    def test_google_callback_uses_connection_manager(self, client: TestClient) -> None:
        """Verifica que el callback de Google usa ConnectionManager.connect()."""
        mock_creds = MagicMock()
        mock_creds.token = "access_token"
        mock_creds.refresh_token = "refresh_token"
        mock_creds.token_uri = "https://oauth2.googleapis.com/token"
        mock_creds.client_id = "client_id"
        mock_creds.client_secret = "client_secret"
        mock_creds.scopes = ["scope1"]

        mock_state = ConnectionState(provider_id="google", connected=True)

        with patch("app.routers.auth.exchange_code", return_value=mock_creds), \
             patch("app.routers.auth._connection_manager.connect", return_value=mock_state) as mock_connect, \
             patch("app.routers.auth.save_credentials"):
            response = client.get("/auth/callback?code=test_code", follow_redirects=False)

        mock_connect.assert_called_once()
        call_args = mock_connect.call_args
        assert call_args[0][0] == "google"
        assert call_args[0][1]["provider"] == "google"

    def test_microsoft_callback_uses_connection_manager(self, client: TestClient) -> None:
        """Verifica que el callback de Microsoft usa ConnectionManager.connect()."""
        mock_auth_provider = MagicMock()
        mock_creds = MagicMock()
        mock_creds.access_token = "ms_access_token"
        mock_creds.refresh_token = "ms_refresh_token"
        mock_creds.token_uri = "https://login.microsoftonline.com/token"
        mock_creds.client_id = "ms_client_id"
        mock_creds.client_secret = "ms_client_secret"
        mock_creds.scopes = ["Mail.Read"]
        mock_auth_provider.exchange_code.return_value = mock_creds

        mock_state = ConnectionState(provider_id="microsoft", connected=True)

        with patch("app.routers.auth.registry.get_auth", return_value=mock_auth_provider), \
             patch("app.routers.auth._connection_manager.connect", return_value=mock_state) as mock_connect:
            response = client.get("/auth/microsoft/callback?code=test_code", follow_redirects=False)

        mock_connect.assert_called_once()
        call_args = mock_connect.call_args
        assert call_args[0][0] == "microsoft"
        assert call_args[0][1]["provider"] == "microsoft"

    def test_google_callback_preserves_existing_connections_on_failure(
        self, client: TestClient
    ) -> None:
        """Verifica que un fallo en Google callback no afecta conexiones existentes."""
        mock_state = ConnectionState(
            provider_id="google",
            connected=False,
            error="DB error",
        )

        with patch("app.routers.auth.exchange_code", return_value=MagicMock(
            token="t", refresh_token="r", token_uri="u",
            client_id="c", client_secret="s", scopes=["sc"]
        )), \
             patch("app.routers.auth._connection_manager.connect", return_value=mock_state):
            response = client.get("/auth/callback?code=test_code", follow_redirects=False)

        # Debe retornar error, no éxito
        assert response.status_code == 400
