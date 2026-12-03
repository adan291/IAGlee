"""Proveedor de autenticación Google OAuth 2.0."""
import logging
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials as GoogleCredentials
from app.config import GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI, GOOGLE_SCOPES
from app.providers.base import AuthProvider, AuthCredentials

logger = logging.getLogger(__name__)


class GoogleAuthProvider(AuthProvider):
    """Implementación de autenticación con Google OAuth 2.0."""

    name = "google"

    def _create_flow(self) -> Flow:
        """Crea el flujo OAuth de Google."""
        client_config = {
            "web": {
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uris": [GOOGLE_REDIRECT_URI],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        }
        flow = Flow.from_client_config(client_config, scopes=GOOGLE_SCOPES)
        flow.redirect_uri = GOOGLE_REDIRECT_URI
        return flow

    def get_auth_url(self) -> str:
        """Genera la URL de autorización de Google."""
        flow = self._create_flow()
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        return auth_url

    def exchange_code(self, code: str) -> AuthCredentials:
        """Intercambia el código de autorización por credenciales."""
        flow = self._create_flow()
        flow.fetch_token(code=code)
        creds = flow.credentials
        return AuthCredentials(
            provider="google",
            access_token=creds.token,
            refresh_token=creds.refresh_token or "",
            token_uri=creds.token_uri,
            client_id=creds.client_id,
            client_secret=creds.client_secret,
            scopes=list(creds.scopes) if creds.scopes else [],
            raw=creds,
        )

    def refresh_credentials(self, credentials: AuthCredentials) -> AuthCredentials:
        """Refresca credenciales de Google expiradas."""
        from google.auth.transport.requests import Request
        native_creds = self._to_native(credentials)
        if native_creds.expired and native_creds.refresh_token:
            native_creds.refresh(Request())
            return AuthCredentials(
                provider="google",
                access_token=native_creds.token,
                refresh_token=native_creds.refresh_token or "",
                token_uri=native_creds.token_uri,
                client_id=native_creds.client_id,
                client_secret=native_creds.client_secret,
                scopes=list(native_creds.scopes) if native_creds.scopes else [],
                raw=native_creds,
            )
        return credentials

    def get_scopes(self) -> list[str]:
        """Retorna los scopes de Google necesarios."""
        return GOOGLE_SCOPES

    @staticmethod
    def _to_native(credentials: AuthCredentials) -> GoogleCredentials:
        """Convierte AuthCredentials genéricas a google.oauth2.Credentials."""
        if isinstance(credentials.raw, GoogleCredentials):
            return credentials.raw
        return GoogleCredentials(
            token=credentials.access_token,
            refresh_token=credentials.refresh_token,
            token_uri=credentials.token_uri or "https://oauth2.googleapis.com/token",
            client_id=credentials.client_id or GOOGLE_CLIENT_ID,
            client_secret=credentials.client_secret or GOOGLE_CLIENT_SECRET,
            scopes=credentials.scopes,
        )
