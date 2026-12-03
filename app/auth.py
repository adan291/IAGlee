"""Autenticación OAuth con Google."""
import logging
import os
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from app.config import GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI, GOOGLE_SCOPES
from app.cache import save_token, load_token
from app import oauth_state

logger = logging.getLogger(__name__)

# oauthlib lanza un error si Google devuelve permisos distintos a los pedidos, aunque
# sean de más. Se relaja y se comprueba a mano que estén todos los necesarios.
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

# Caché en memoria para no leer SQLite en cada request
_token_cache: dict[str, Credentials] = {}


def create_auth_flow() -> Flow:
    """Crea el flujo OAuth para conectar la cuenta de Google."""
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


def get_auth_url() -> str:
    """Genera la URL para que el usuario autorice la app (con state y PKCE)."""
    flow = create_auth_flow()
    state = oauth_state.new_state()
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        # select_account: deja elegir la cuenta de Gmail; consent: garantiza refresh_token
        prompt="select_account consent",
        state=state,
    )
    oauth_state.remember(state, "google", flow.code_verifier)
    return auth_url


class MissingScopesError(Exception):
    """El usuario no concedió todos los permisos necesarios en la pantalla de Google."""

    def __init__(self, missing: list[str]) -> None:
        self.missing = missing
        super().__init__("Faltan permisos de Google: " + ", ".join(missing))


def exchange_code(code: str, state: str | None = None) -> Credentials:
    """Valida el state e intercambia el código de autorización por credenciales.

    Google puede devolver más permisos de los pedidos (los ya concedidos en el
    proyecto, p. ej. drive.file de PicSwipe) o menos (el usuario desmarca casillas).
    Más es aceptable; menos no, porque la app fallaría después.
    """
    code_verifier = oauth_state.consume(state, "google")
    flow = create_auth_flow()
    flow.code_verifier = code_verifier
    flow.fetch_token(code=code)
    creds = flow.credentials
    granted = set(creds.granted_scopes or creds.scopes or [])
    missing = [s for s in GOOGLE_SCOPES if s not in granted]
    if granted and missing:
        raise MissingScopesError(missing)
    return creds


def save_credentials(user_id: str, credentials: Credentials):
    """Guarda las credenciales del usuario en memoria y SQLite."""
    _token_cache[user_id] = credentials
    # Persistir en SQLite
    token_data = {
        "token": credentials.token,
        "refresh_token": credentials.refresh_token,
        "token_uri": credentials.token_uri,
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "scopes": list(credentials.scopes) if credentials.scopes else [],
    }
    save_token(user_id, token_data)
    logger.info("Credenciales guardadas para usuario %s", user_id)


def get_credentials(user_id: str) -> Credentials | None:
    """Recupera las credenciales del usuario (memoria → SQLite)."""
    # Primero buscar en memoria
    if user_id in _token_cache:
        return _token_cache[user_id]

    # Si no está en memoria, buscar en SQLite
    token_data = load_token(user_id)
    if token_data:
        # `or` y no .get(k, default): la BD puede tener la columna a NULL y entonces
        # .get devuelve None, lo que impide refrescar el token caducado.
        creds = Credentials(
            token=token_data["token"],
            refresh_token=token_data.get("refresh_token"),
            token_uri=token_data.get("token_uri") or "https://oauth2.googleapis.com/token",
            client_id=token_data.get("client_id") or GOOGLE_CLIENT_ID,
            client_secret=token_data.get("client_secret") or GOOGLE_CLIENT_SECRET,
            scopes=token_data.get("scopes"),
        )
        _token_cache[user_id] = creds
        logger.info("Credenciales restauradas desde caché para usuario %s", user_id)
        return creds

    return None
