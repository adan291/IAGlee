"""Cifrado simétrico (Fernet) de secretos guardados en SQLite.

La clave se toma de TOKEN_ENCRYPTION_KEY. Si no está definida, se genera una
y se guarda en data/token.key (data/ está en .gitignore). Es preferible
definirla en .env para que la clave no viaje junto a la base de datos.
"""
import logging
import os
from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv

# Garantiza que TOKEN_ENCRYPTION_KEY se lea de .env aunque app.config no se
# haya importado (scripts sueltos); si no, se generaría una clave distinta.
load_dotenv()

logger = logging.getLogger(__name__)

KEY_FILE = Path(__file__).parent.parent / "data" / "token.key"
_PREFIX = "enc:v1:"


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    key = os.getenv("TOKEN_ENCRYPTION_KEY", "").strip()
    if not key:
        if KEY_FILE.exists():
            key = KEY_FILE.read_text(encoding="ascii").strip()
        else:
            key = Fernet.generate_key().decode("ascii")
            KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
            KEY_FILE.write_text(key, encoding="ascii")
            logger.warning(
                "TOKEN_ENCRYPTION_KEY no definida: se ha generado %s. "
                "Muévela a .env para mayor seguridad.", KEY_FILE,
            )
    return Fernet(key.encode("ascii"))


def is_encrypted(value: str | None) -> bool:
    return isinstance(value, str) and value.startswith(_PREFIX)


def encrypt(value: str | None) -> str | None:
    """Cifra un valor. None, vacío o ya cifrado se devuelven sin cambios."""
    if not value or is_encrypted(value):
        return value
    return _PREFIX + _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(value: str | None) -> str | None:
    """Descifra un valor. Los valores antiguos en claro se devuelven tal cual."""
    if not is_encrypted(value):
        return value
    try:
        return _fernet().decrypt(value[len(_PREFIX):].encode("ascii")).decode("utf-8")
    except InvalidToken:
        logger.error("No se pudo descifrar un token: la clave de cifrado ha cambiado")
        return None
