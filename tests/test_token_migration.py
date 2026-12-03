"""Tests unitarios para la migración de token store a tokens_v2."""

import json
import sqlite3
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from app.crypto import decrypt

from app.cache import _get_conn, init_db, migrate_token_store


@pytest.fixture
def temp_db(tmp_path: Path):
    """Crea una base de datos temporal para tests."""
    db_path = tmp_path / "test_cache.db"
    with patch("app.cache.DB_PATH", db_path):
        yield db_path


class TestMigrateTokenStore:
    """Tests para migrate_token_store()."""

    def test_creates_tokens_v2_table(self, temp_db: Path) -> None:
        """Verifica que se crea la tabla tokens_v2 con el esquema correcto."""
        with patch("app.cache.DB_PATH", temp_db):
            migrate_token_store()

            conn = sqlite3.connect(str(temp_db))
            conn.row_factory = sqlite3.Row
            try:
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='tokens_v2'"
                )
                assert cursor.fetchone() is not None

                # Verificar columnas
                cursor = conn.execute("PRAGMA table_info(tokens_v2)")
                columns = {row["name"] for row in cursor.fetchall()}
                expected_columns = {
                    "provider_id", "access_token", "refresh_token", "token_uri",
                    "client_id", "client_secret", "scopes", "provider_name",
                    "connected", "last_verified", "updated_at",
                }
                assert expected_columns == columns
            finally:
                conn.close()

    def test_migrates_default_user_to_google(self, temp_db: Path) -> None:
        """Verifica que user_id='default' se migra como provider_id='google'."""
        with patch("app.cache.DB_PATH", temp_db):
            # Crear tabla tokens con datos existentes
            conn = sqlite3.connect(str(temp_db))
            conn.execute("""
                CREATE TABLE tokens (
                    user_id TEXT PRIMARY KEY,
                    token_data TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            token_data = {
                "token": "access_123",
                "refresh_token": "refresh_456",
                "token_uri": "https://oauth2.googleapis.com/token",
                "client_id": "client_id_789",
                "client_secret": "secret_abc",
                "scopes": ["https://mail.google.com/"],
            }
            now = time.time()
            conn.execute(
                "INSERT INTO tokens (user_id, token_data, updated_at) VALUES (?, ?, ?)",
                ("default", json.dumps(token_data), now),
            )
            conn.commit()
            conn.close()

            # Ejecutar migración
            migrate_token_store()

            # Verificar datos migrados
            conn = sqlite3.connect(str(temp_db))
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    "SELECT * FROM tokens_v2 WHERE provider_id = 'google'"
                ).fetchone()
                assert row is not None
                assert decrypt(row["access_token"]) == "access_123"
                assert decrypt(row["refresh_token"]) == "refresh_456"
                assert row["token_uri"] == "https://oauth2.googleapis.com/token"
                assert row["client_id"] == "client_id_789"
                assert decrypt(row["client_secret"]) == "secret_abc"
                assert json.loads(row["scopes"]) == ["https://mail.google.com/"]
                assert row["provider_name"] == "google"
                assert row["connected"] == 1
                assert row["updated_at"] == now
            finally:
                conn.close()

    def test_migrates_non_default_user_preserving_id(self, temp_db: Path) -> None:
        """Verifica que user_id no-default se preserva como provider_id."""
        with patch("app.cache.DB_PATH", temp_db):
            conn = sqlite3.connect(str(temp_db))
            conn.execute("""
                CREATE TABLE tokens (
                    user_id TEXT PRIMARY KEY,
                    token_data TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            token_data = {
                "token": "ms_access_token",
                "refresh_token": "ms_refresh_token",
                "token_uri": "https://login.microsoftonline.com/token",
                "client_id": "ms_client_id",
                "client_secret": "ms_secret",
                "scopes": ["Mail.Read"],
            }
            now = time.time()
            conn.execute(
                "INSERT INTO tokens (user_id, token_data, updated_at) VALUES (?, ?, ?)",
                ("microsoft", json.dumps(token_data), now),
            )
            conn.commit()
            conn.close()

            migrate_token_store()

            conn = sqlite3.connect(str(temp_db))
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    "SELECT * FROM tokens_v2 WHERE provider_id = 'microsoft'"
                ).fetchone()
                assert row is not None
                assert decrypt(row["access_token"]) == "ms_access_token"
                assert row["provider_name"] == "microsoft"
            finally:
                conn.close()

    def test_idempotent_migration(self, temp_db: Path) -> None:
        """Verifica que ejecutar la migración múltiples veces no duplica datos."""
        with patch("app.cache.DB_PATH", temp_db):
            conn = sqlite3.connect(str(temp_db))
            conn.execute("""
                CREATE TABLE tokens (
                    user_id TEXT PRIMARY KEY,
                    token_data TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            token_data = {"token": "test_token", "refresh_token": "refresh"}
            conn.execute(
                "INSERT INTO tokens (user_id, token_data, updated_at) VALUES (?, ?, ?)",
                ("default", json.dumps(token_data), time.time()),
            )
            conn.commit()
            conn.close()

            # Ejecutar migración dos veces
            migrate_token_store()
            migrate_token_store()

            conn = sqlite3.connect(str(temp_db))
            try:
                count = conn.execute("SELECT COUNT(*) FROM tokens_v2").fetchone()[0]
                assert count == 1
            finally:
                conn.close()

    def test_migration_without_tokens_table(self, temp_db: Path) -> None:
        """Verifica que la migración funciona cuando no existe la tabla tokens."""
        with patch("app.cache.DB_PATH", temp_db):
            # No crear tabla tokens, solo ejecutar migración
            migrate_token_store()

            conn = sqlite3.connect(str(temp_db))
            try:
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='tokens_v2'"
                )
                assert cursor.fetchone() is not None
                count = conn.execute("SELECT COUNT(*) FROM tokens_v2").fetchone()[0]
                assert count == 0
            finally:
                conn.close()

    def test_handles_token_without_scopes(self, temp_db: Path) -> None:
        """Verifica que tokens sin campo scopes se migran correctamente."""
        with patch("app.cache.DB_PATH", temp_db):
            conn = sqlite3.connect(str(temp_db))
            conn.execute("""
                CREATE TABLE tokens (
                    user_id TEXT PRIMARY KEY,
                    token_data TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            token_data = {
                "token": "access_no_scopes",
                "refresh_token": "refresh_no_scopes",
                "token_uri": "https://oauth2.googleapis.com/token",
                "client_id": "cid",
                "client_secret": "csecret",
            }
            conn.execute(
                "INSERT INTO tokens (user_id, token_data, updated_at) VALUES (?, ?, ?)",
                ("default", json.dumps(token_data), time.time()),
            )
            conn.commit()
            conn.close()

            migrate_token_store()

            conn = sqlite3.connect(str(temp_db))
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    "SELECT * FROM tokens_v2 WHERE provider_id = 'google'"
                ).fetchone()
                assert row is not None
                assert row["scopes"] is None
            finally:
                conn.close()


class TestInitDbCallsMigration:
    """Tests para verificar que init_db() llama a migrate_token_store()."""

    def test_init_db_creates_tokens_v2(self, temp_db: Path) -> None:
        """Verifica que init_db() crea la tabla tokens_v2."""
        with patch("app.cache.DB_PATH", temp_db):
            init_db()

            conn = sqlite3.connect(str(temp_db))
            try:
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='tokens_v2'"
                )
                assert cursor.fetchone() is not None
            finally:
                conn.close()

    def test_init_db_migrates_existing_tokens(self, temp_db: Path) -> None:
        """Verifica que init_db() migra tokens existentes a tokens_v2."""
        with patch("app.cache.DB_PATH", temp_db):
            # Crear tabla tokens manualmente primero
            conn = sqlite3.connect(str(temp_db))
            conn.execute("""
                CREATE TABLE tokens (
                    user_id TEXT PRIMARY KEY,
                    token_data TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            token_data = {"token": "init_test", "refresh_token": "init_refresh"}
            conn.execute(
                "INSERT INTO tokens (user_id, token_data, updated_at) VALUES (?, ?, ?)",
                ("default", json.dumps(token_data), time.time()),
            )
            conn.commit()
            conn.close()

            init_db()

            conn = sqlite3.connect(str(temp_db))
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    "SELECT * FROM tokens_v2 WHERE provider_id = 'google'"
                ).fetchone()
                assert row is not None
                assert decrypt(row["access_token"]) == "init_test"
            finally:
                conn.close()
