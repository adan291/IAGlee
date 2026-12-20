"""Protección de la API local.

- API key: toda petición debe llevar la cabecera X-API-Key con el valor de
  API_KEY (.env). El proxy de Vite la añade en el servidor, así la clave no
  llega al navegador. Si API_KEY no está definida, la comprobación se
  desactiva y se avisa en el log.
- Origen: las peticiones que modifican datos (POST/PUT/PATCH/DELETE) con un
  Origin distinto de FRONTEND_URL, o marcadas como cross-site por el
  navegador, se rechazan (CSRF desde otras webs).
"""
import logging
import re
import secrets

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

API_KEY_HEADER = "x-api-key"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

# Rutas a las que el navegador navega directamente (OAuth) o documentación.
PUBLIC_PATHS = re.compile(
    r"^/(?:|docs|docs/oauth2-redirect|redoc|openapi\.json"
    r"|auth/login|auth/callback|auth/[a-z]+/login|auth/microsoft/callback)$"
)


def _error(status: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"status": "error", "code": code, "detail": detail})


class LocalApiProtectionMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, api_key: str, allowed_origins: list[str]):
        super().__init__(app)
        self.api_key = api_key
        self.allowed_origins = set(allowed_origins)
        if not api_key:
            logger.warning("API_KEY no definida: la API local queda sin autenticación")

    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return await call_next(request)

        if request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            if origin and origin not in self.allowed_origins:
                return _error(403, "FORBIDDEN_ORIGIN", "Origen no permitido")
            if request.headers.get("sec-fetch-site") == "cross-site":
                return _error(403, "FORBIDDEN_ORIGIN", "Petición cross-site no permitida")

        if self.api_key and not PUBLIC_PATHS.match(request.url.path):
            provided = request.headers.get(API_KEY_HEADER, "")
            if not secrets.compare_digest(provided.encode(), self.api_key.encode()):
                return _error(401, "INVALID_API_KEY", "Falta la API key o no es válida")

        return await call_next(request)
