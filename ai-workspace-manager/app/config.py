import os
from dotenv import load_dotenv

load_dotenv()

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/auth/callback")
APP_SECRET_KEY = os.getenv("APP_SECRET_KEY", "dev-secret-key")
# URL del frontend (redirección tras OAuth y origen permitido por CORS)
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
# Cada cuántos minutos se colocan los archivos que sube PicSwipe a AIGlee/Entrada (0 = desactivado)
try:
    INBOX_INTERVAL_MIN = max(0, int(os.getenv("INBOX_INTERVAL_MIN", "5")))
except ValueError:
    INBOX_INTERVAL_MIN = 5
# Clave que exige la API local (cabecera X-API-Key). Vacía = sin autenticación.
API_KEY = os.getenv("API_KEY", "")
# Hosts aceptados (protección DNS rebinding). "testserver" es el host de TestClient.
ALLOWED_HOSTS = [
    h.strip() for h in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",") if h.strip()
]

# IA Provider: "gemini" o "ollama"
AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini")

# Google Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Ollama (local)
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")

# Proveedor de servicios activo: "google" o "microsoft"
SERVICE_PROVIDER = os.getenv("SERVICE_PROVIDER", "google")

# Microsoft (opcional)
MICROSOFT_CLIENT_ID = os.getenv("MICROSOFT_CLIENT_ID", "")
MICROSOFT_CLIENT_SECRET = os.getenv("MICROSOFT_CLIENT_SECRET", "")
MICROSOFT_REDIRECT_URI = os.getenv("MICROSOFT_REDIRECT_URI", "http://localhost:8000/auth/microsoft/callback")

# Scopes de Google que necesitamos
GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/gmail.labels",
]


class ConfigurationError(Exception):
    """Error lanzado cuando faltan variables de entorno críticas."""

    def __init__(self, missing_vars: list[str]) -> None:
        self.missing_vars = missing_vars
        vars_list = ", ".join(missing_vars)
        super().__init__(
            f"Faltan las siguientes variables de entorno críticas: {vars_list}"
        )


def validate_config() -> None:
    """Valida que las variables de entorno críticas estén presentes.

    Verifica que GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET contengan valores
    no vacíos. Cuando AI_PROVIDER es "gemini", también verifica GEMINI_API_KEY.

    Raises:
        ConfigurationError: con la lista de variables faltantes.
    """
    missing: list[str] = []

    if not GOOGLE_CLIENT_ID:
        missing.append("GOOGLE_CLIENT_ID")
    if not GOOGLE_CLIENT_SECRET:
        missing.append("GOOGLE_CLIENT_SECRET")
    if AI_PROVIDER == "gemini" and not GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")

    if missing:
        raise ConfigurationError(missing)


validate_config()
