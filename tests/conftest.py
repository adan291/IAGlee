"""Configuración común de tests.

- API_KEY vacía antes de importar la app, para que la clave real de .env no se
  aplique (load_dotenv no sobrescribe variables existentes). La protección por
  API key se prueba aparte en test_security.py.
- Clave de cifrado propia y base de datos temporal para toda la sesión: los
  tests nunca deben leer ni usar los tokens reales de data/cache.db.
"""
import os
from unittest.mock import patch

import pytest
from cryptography.fernet import Fernet

os.environ.setdefault("API_KEY", "")
# Sin revisión periódica de la bandeja en tests (llamaría a Google)
os.environ["INBOX_INTERVAL_MIN"] = "0"
os.environ["TOKEN_ENCRYPTION_KEY"] = Fernet.generate_key().decode()


@pytest.fixture(autouse=True, scope="session")
def _isolated_database(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("db") / "cache.db"
    with patch("app.cache.DB_PATH", db_path):
        yield db_path


@pytest.fixture
def patch_router_creds():
    """Parchea get_creds en todos los routers (lo importan directamente de app.deps)."""
    from unittest.mock import MagicMock

    creds = MagicMock()
    modules = ["agents", "drive", "gmail", "misc", "quick_actions"]
    patchers = [patch(f"app.routers.{m}.get_creds", return_value=creds) for m in modules]
    for p in patchers:
        p.start()
    yield creds
    for p in patchers:
        p.stop()
