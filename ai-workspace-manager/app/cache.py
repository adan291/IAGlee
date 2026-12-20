"""Capa de persistencia con SQLite para tokens, correos y clasificaciones."""
import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Any

from app.crypto import decrypt, encrypt, is_encrypted

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "data" / "cache.db"
# Tiempo de vida del caché de correos (5 minutos)
EMAIL_CACHE_TTL = 300


def _get_conn() -> sqlite3.Connection:
    """Obtiene conexión a la base de datos, creando el directorio si no existe."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    # timeout: espera hasta 5 s si otro hilo está escribiendo en vez de fallar
    conn = sqlite3.connect(str(DB_PATH), timeout=5.0)
    conn.row_factory = sqlite3.Row
    # WAL: lecturas y escrituras concurrentes sin bloquearse (persistente en el archivo)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def migrate_token_store() -> None:
    """Crea la tabla tokens_v2 y migra datos existentes desde tokens.

    La tabla tokens_v2 usa provider_id como clave primaria en lugar de user_id,
    permitiendo almacenar credenciales independientes por proveedor.
    Los registros existentes con user_id='default' se migran como provider_id='google'.
    """
    conn = _get_conn()
    try:
        # Crear la nueva tabla tokens_v2
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tokens_v2 (
                provider_id TEXT PRIMARY KEY,
                access_token TEXT NOT NULL,
                refresh_token TEXT,
                token_uri TEXT,
                client_id TEXT,
                client_secret TEXT,
                scopes TEXT,
                provider_name TEXT NOT NULL,
                connected BOOLEAN DEFAULT 1,
                last_verified REAL,
                updated_at REAL NOT NULL
            )
        """)

        # Verificar si hay datos en tokens que aún no se han migrado
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='tokens'"
        )
        tokens_table_exists = cursor.fetchone() is not None

        if tokens_table_exists:
            # Verificar si hay registros en tokens que no están en tokens_v2
            rows = conn.execute("SELECT user_id, token_data, updated_at FROM tokens").fetchall()
            for row in rows:
                user_id = row["user_id"]
                provider_id = "google" if user_id == "default" else user_id
                provider_name = provider_id

                # Solo migrar si no existe ya en tokens_v2
                existing = conn.execute(
                    "SELECT 1 FROM tokens_v2 WHERE provider_id = ?", (provider_id,)
                ).fetchone()
                if existing:
                    continue

                token_data = json.loads(row["token_data"])
                access_token = token_data.get("token", "")
                refresh_token = token_data.get("refresh_token")
                token_uri = token_data.get("token_uri")
                client_id = token_data.get("client_id")
                client_secret = token_data.get("client_secret")
                scopes = json.dumps(token_data.get("scopes")) if token_data.get("scopes") else None
                updated_at = row["updated_at"]

                conn.execute(
                    """INSERT INTO tokens_v2
                       (provider_id, access_token, refresh_token, token_uri,
                        client_id, client_secret, scopes, provider_name,
                        connected, last_verified, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
                    (provider_id, encrypt(access_token) or "", encrypt(refresh_token), token_uri,
                     client_id, encrypt(client_secret), scopes, provider_name,
                     updated_at, updated_at),
                )

        conn.commit()
        logger.info("Migración de token store completada (tokens_v2)")
    finally:
        conn.close()


def migrate_classifications_provider() -> None:
    """Agrega la columna provider_id a la tabla classifications.

    Permite asociar cada clasificación con su proveedor de origen.
    Los registros existentes se asignan a 'google' por defecto.
    """
    conn = _get_conn()
    try:
        # Verificar si la columna provider_id ya existe
        cursor = conn.execute("PRAGMA table_info(classifications)")
        columns = [row["name"] for row in cursor.fetchall()]
        if "provider_id" in columns:
            return

        conn.execute(
            "ALTER TABLE classifications ADD COLUMN provider_id TEXT DEFAULT 'google'"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_classifications_provider ON classifications(provider_id)"
        )
        conn.commit()
        logger.info("Migración de classifications completada (provider_id agregado)")
    finally:
        conn.close()


def init_db() -> None:
    """Crea las tablas si no existen y ejecuta migraciones pendientes."""
    conn = _get_conn()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tokens (
                user_id TEXT PRIMARY KEY,
                token_data TEXT NOT NULL,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS email_cache (
                cache_key TEXT PRIMARY KEY,
                emails_json TEXT NOT NULL,
                cached_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS classifications (
                email_id TEXT PRIMARY KEY,
                classification_json TEXT NOT NULL,
                classified_at REAL NOT NULL
            );
        """)
        conn.commit()
        logger.info("Base de datos de caché inicializada en %s", DB_PATH)
    finally:
        conn.close()

    # Ejecutar migración de token store a tokens_v2
    migrate_token_store()

    # Ejecutar migración de classifications para soporte multi-proveedor
    migrate_classifications_provider()

    # Cifrar tokens guardados en claro por versiones anteriores
    encrypt_plaintext_tokens()


def encrypt_plaintext_tokens() -> None:
    """Cifra en sitio los secretos de tokens_v2 que sigan en claro."""
    conn = _get_conn()
    try:
        rows = conn.execute(
            "SELECT provider_id, access_token, refresh_token, client_secret FROM tokens_v2"
        ).fetchall()
        updated = 0
        for row in rows:
            values = (row["access_token"], row["refresh_token"], row["client_secret"])
            if all(not v or is_encrypted(v) for v in values):
                continue
            conn.execute(
                """UPDATE tokens_v2 SET access_token = ?, refresh_token = ?, client_secret = ?
                   WHERE provider_id = ?""",
                (encrypt(values[0]) or "", encrypt(values[1]), encrypt(values[2]),
                 row["provider_id"]),
            )
            updated += 1
        conn.commit()
        if updated:
            logger.info("Cifrados %d tokens guardados en claro", updated)
    finally:
        conn.close()


# ─── Tokens OAuth ────────────────────────────────────────

def save_token(provider_id: str, token_data: dict) -> None:
    """Guarda el token OAuth en tokens_v2 con semántica UPSERT.

    Almacena las credenciales desglosadas por columna en la tabla tokens_v2,
    garantizando que cada provider_id mapea a exactamente un conjunto de credenciales.

    Args:
        provider_id: Identificador único del proveedor (ej: 'google', 'microsoft').
        token_data: Diccionario con las credenciales OAuth del proveedor.
    """
    conn = _get_conn()
    try:
        access_token = token_data.get("token", token_data.get("access_token", ""))
        refresh_token = token_data.get("refresh_token")
        token_uri = token_data.get("token_uri")
        client_id = token_data.get("client_id")
        client_secret = token_data.get("client_secret")
        scopes = json.dumps(token_data.get("scopes")) if token_data.get("scopes") else None
        provider_name = token_data.get("provider", token_data.get("provider_name", provider_id))

        conn.execute(
            """INSERT OR REPLACE INTO tokens_v2
               (provider_id, access_token, refresh_token, token_uri,
                client_id, client_secret, scopes, provider_name,
                connected, last_verified, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
            (provider_id, encrypt(access_token) or "", encrypt(refresh_token), token_uri,
             client_id, encrypt(client_secret), scopes, provider_name,
             time.time(), time.time()),
        )
        conn.commit()
    finally:
        conn.close()


def load_token(provider_id: str) -> dict | None:
    """Carga el token OAuth desde tokens_v2 para un proveedor específico.

    Args:
        provider_id: Identificador único del proveedor.

    Returns:
        Diccionario con los datos del token o None si no existe.
    """
    conn = _get_conn()
    try:
        row = conn.execute(
            """SELECT access_token, refresh_token, token_uri, client_id,
                      client_secret, scopes, provider_name, connected,
                      last_verified, updated_at
               FROM tokens_v2 WHERE provider_id = ?""",
            (provider_id,),
        ).fetchone()
        if row:
            scopes_raw = row["scopes"]
            scopes = json.loads(scopes_raw) if scopes_raw else None
            access_token = decrypt(row["access_token"])
            return {
                "token": access_token,
                "access_token": access_token,
                "refresh_token": decrypt(row["refresh_token"]),
                "token_uri": row["token_uri"],
                "client_id": row["client_id"],
                "client_secret": decrypt(row["client_secret"]),
                "scopes": scopes,
                "provider": row["provider_name"],
                "provider_name": row["provider_name"],
                "connected": bool(row["connected"]),
                "last_verified": row["last_verified"],
                "updated_at": row["updated_at"],
            }
        return None
    finally:
        conn.close()


def delete_token(provider_id: str) -> bool:
    """Elimina el token OAuth de un proveedor de tokens_v2.

    Args:
        provider_id: Identificador único del proveedor a eliminar.

    Returns:
        True si se eliminó un registro, False si no existía.
    """
    conn = _get_conn()
    try:
        cursor = conn.execute(
            "DELETE FROM tokens_v2 WHERE provider_id = ?", (provider_id,)
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def list_connected_providers() -> list[dict[str, Any]]:
    """Lista los proveedores conectados desde tokens_v2.

    Retorna solo los proveedores cuyo campo connected es verdadero.

    Returns:
        Lista de diccionarios con provider_id y provider_name de cada proveedor conectado.
    """
    conn = _get_conn()
    try:
        rows = conn.execute(
            "SELECT provider_id, provider_name, last_verified FROM tokens_v2 WHERE connected = 1"
        ).fetchall()
        return [
            {
                "provider_id": row["provider_id"],
                "provider_name": row["provider_name"],
                "last_verified": row["last_verified"],
            }
            for row in rows
        ]
    finally:
        conn.close()


def update_connection_state(provider_id: str, connected: bool, last_verified: float | None = None) -> bool:
    """Actualiza el estado de conexión de un proveedor en tokens_v2.

    Permite marcar un proveedor como conectado o desconectado sin modificar
    sus credenciales almacenadas.

    Args:
        provider_id: Identificador único del proveedor.
        connected: True si el proveedor está conectado, False si no.
        last_verified: Timestamp de la última verificación (usa time.time() si es None).

    Returns:
        True si se actualizó un registro, False si el provider_id no existe.
    """
    if last_verified is None:
        last_verified = time.time()
    conn = _get_conn()
    try:
        cursor = conn.execute(
            """UPDATE tokens_v2
               SET connected = ?, last_verified = ?, updated_at = ?
               WHERE provider_id = ?""",
            (1 if connected else 0, last_verified, time.time(), provider_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


# ─── Caché de correos ───────────────────────────────────

def _build_email_cache_key(provider_id: str, query: str, max_results: int, page_token: str) -> str:
    """Construye la clave de caché con namespace de proveedor.

    Formato: {provider_id}:emails:{query}:{max_results}:{page_token}
    """
    return f"{provider_id}:emails:{query}:{max_results}:{page_token}"


def cache_emails(cache_key: str, emails: list[dict], provider_id: str = "google") -> None:
    """Guarda la lista de correos en caché con namespace de proveedor.

    Args:
        cache_key: Clave base del caché (ej: 'emails:query:20:token').
        emails: Lista de correos a cachear.
        provider_id: Identificador del proveedor para namespace.
    """
    namespaced_key = f"{provider_id}:{cache_key}" if not cache_key.startswith(f"{provider_id}:") else cache_key
    conn = _get_conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO email_cache (cache_key, emails_json, cached_at) VALUES (?, ?, ?)",
            (namespaced_key, json.dumps(emails), time.time()),
        )
        conn.commit()
    finally:
        conn.close()


def get_cached_emails(cache_key: str, provider_id: str = "google") -> list[dict] | None:
    """Obtiene correos del caché si no han expirado, con namespace de proveedor.

    Args:
        cache_key: Clave base del caché (ej: 'emails:query:20:token').
        provider_id: Identificador del proveedor para namespace.

    Returns:
        Lista de correos cacheados o None si no hay caché válido.
    """
    namespaced_key = f"{provider_id}:{cache_key}" if not cache_key.startswith(f"{provider_id}:") else cache_key
    conn = _get_conn()
    try:
        row = conn.execute(
            "SELECT emails_json, cached_at FROM email_cache WHERE cache_key = ?",
            (namespaced_key,),
        ).fetchone()
        if row and (time.time() - row["cached_at"]) < EMAIL_CACHE_TTL:
            return json.loads(row["emails_json"])
        return None
    finally:
        conn.close()


def invalidate_provider_email_cache(provider_id: str) -> None:
    """Invalida el caché de correos de un proveedor específico.

    Solo elimina las entradas cuya clave comienza con el provider_id dado,
    dejando intacto el caché de otros proveedores.

    Args:
        provider_id: Identificador del proveedor cuyo caché se invalida.
    """
    conn = _get_conn()
    try:
        conn.execute(
            "DELETE FROM email_cache WHERE cache_key LIKE ?",
            (f"{provider_id}:%",),
        )
        conn.commit()
    finally:
        conn.close()


def invalidate_email_cache() -> None:
    """Invalida todo el caché de correos de todos los proveedores."""
    conn = _get_conn()
    try:
        conn.execute("DELETE FROM email_cache")
        conn.commit()
    finally:
        conn.close()


# ─── Clasificaciones ────────────────────────────────────

def save_classifications(classifications: dict[str, dict], provider_id: str = "google") -> None:
    """Guarda clasificaciones de correos asociadas a un proveedor.

    Args:
        classifications: Diccionario {email_id: clasificación}.
        provider_id: Identificador del proveedor de origen.
    """
    conn = _get_conn()
    try:
        now = time.time()
        conn.executemany(
            "INSERT OR REPLACE INTO classifications (email_id, classification_json, classified_at, provider_id) VALUES (?, ?, ?, ?)",
            [(eid, json.dumps(cls), now, provider_id) for eid, cls in classifications.items()],
        )
        conn.commit()
    finally:
        conn.close()


def get_classifications(email_ids: list[str], provider_id: str | None = None) -> dict[str, dict]:
    """Obtiene clasificaciones guardadas para una lista de IDs.

    Args:
        email_ids: Lista de IDs de correos a consultar.
        provider_id: Si se especifica, filtra solo clasificaciones de ese proveedor.

    Returns:
        Diccionario {email_id: clasificación} con los resultados encontrados.
    """
    if not email_ids:
        return {}
    conn = _get_conn()
    try:
        placeholders = ",".join("?" for _ in email_ids)
        if provider_id is not None:
            query = f"SELECT email_id, classification_json FROM classifications WHERE email_id IN ({placeholders}) AND provider_id = ?"
            params = [*email_ids, provider_id]
        else:
            query = f"SELECT email_id, classification_json FROM classifications WHERE email_id IN ({placeholders})"
            params = email_ids
        rows = conn.execute(query, params).fetchall()
        return {row["email_id"]: json.loads(row["classification_json"]) for row in rows}
    finally:
        conn.close()
