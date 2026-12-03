"""Proveedor de autenticación Microsoft (MSAL / OAuth 2.0).

Requiere: pip install msal
Configurar en .env:
  MICROSOFT_CLIENT_ID=...
  MICROSOFT_CLIENT_SECRET=...
  MICROSOFT_REDIRECT_URI=http://localhost:8000/auth/microsoft/callback
"""
import logging
import os
from app import oauth_state
from app.providers.base import AuthProvider, AuthCredentials

logger = logging.getLogger(__name__)

MICROSOFT_CLIENT_ID = os.getenv("MICROSOFT_CLIENT_ID", "")
MICROSOFT_CLIENT_SECRET = os.getenv("MICROSOFT_CLIENT_SECRET", "")
MICROSOFT_REDIRECT_URI = os.getenv("MICROSOFT_REDIRECT_URI", "http://localhost:8000/auth/microsoft/callback")
MICROSOFT_AUTHORITY = "https://login.microsoftonline.com/common"
MICROSOFT_SCOPES = [
    "Mail.ReadWrite",
    "Files.ReadWrite.All",
    "User.Read",
]


class MicrosoftAuthProvider(AuthProvider):
    """Implementación de autenticación con Microsoft MSAL."""

    name = "microsoft"

    def get_auth_url(self) -> str:
        """Genera la URL de autorización de Microsoft."""
        try:
            import msal
        except ImportError:
            raise RuntimeError("Instala msal: pip install msal")

        app = msal.ConfidentialClientApplication(
            MICROSOFT_CLIENT_ID,
            authority=MICROSOFT_AUTHORITY,
            client_credential=MICROSOFT_CLIENT_SECRET,
        )
        state = oauth_state.new_state()
        oauth_state.remember(state, "microsoft")
        return app.get_authorization_request_url(
            scopes=MICROSOFT_SCOPES,
            redirect_uri=MICROSOFT_REDIRECT_URI,
            state=state,
        )

    def exchange_code(self, code: str, state: str | None = None) -> AuthCredentials:
        """Valida el state e intercambia el código de autorización por tokens de Microsoft."""
        oauth_state.consume(state, "microsoft")
        import msal
        app = msal.ConfidentialClientApplication(
            MICROSOFT_CLIENT_ID,
            authority=MICROSOFT_AUTHORITY,
            client_credential=MICROSOFT_CLIENT_SECRET,
        )
        result = app.acquire_token_by_authorization_code(
            code, scopes=MICROSOFT_SCOPES, redirect_uri=MICROSOFT_REDIRECT_URI,
        )
        if "error" in result:
            raise RuntimeError(f"Error Microsoft OAuth: {result.get('error_description', result['error'])}")

        return AuthCredentials(
            provider="microsoft",
            access_token=result["access_token"],
            refresh_token=result.get("refresh_token", ""),
            token_uri=f"{MICROSOFT_AUTHORITY}/oauth2/v2.0/token",
            client_id=MICROSOFT_CLIENT_ID,
            client_secret=MICROSOFT_CLIENT_SECRET,
            scopes=MICROSOFT_SCOPES,
            raw=result,
        )

    def refresh_credentials(self, credentials: AuthCredentials) -> AuthCredentials:
        """Refresca tokens de Microsoft."""
        import msal
        app = msal.ConfidentialClientApplication(
            MICROSOFT_CLIENT_ID,
            authority=MICROSOFT_AUTHORITY,
            client_credential=MICROSOFT_CLIENT_SECRET,
        )
        result = app.acquire_token_by_refresh_token(
            credentials.refresh_token, scopes=MICROSOFT_SCOPES,
        )
        if "error" in result:
            raise RuntimeError(f"Error refrescando token: {result.get('error_description')}")

        return AuthCredentials(
            provider="microsoft",
            access_token=result["access_token"],
            refresh_token=result.get("refresh_token", credentials.refresh_token),
            token_uri=f"{MICROSOFT_AUTHORITY}/oauth2/v2.0/token",
            client_id=MICROSOFT_CLIENT_ID,
            client_secret=MICROSOFT_CLIENT_SECRET,
            scopes=MICROSOFT_SCOPES,
            raw=result,
        )

    def get_scopes(self) -> list[str]:
        """Retorna los scopes de Microsoft Graph necesarios."""
        return MICROSOFT_SCOPES
